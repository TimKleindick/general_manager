"""Signals and decorators for tracking GeneralManager data changes."""

from __future__ import annotations

from contextlib import AbstractContextManager, nullcontext
from copy import deepcopy
from functools import wraps
from time import perf_counter
from typing import Callable, Iterable, ParamSpec, TypeVar, cast, overload

from django.db import DEFAULT_DB_ALIAS, connections, models, transaction
from django.dispatch import Signal
from django.db.models.signals import m2m_changed
from django.utils.connection import ConnectionDoesNotExist

from general_manager.cache.data_change_context import (
    DataChangeTransactionScope,
    authorize_data_change_operation,
    capture_data_change_outcome,
    own_data_change_transaction,
    record_data_change_phase,
    suspend_data_change_outcome,
)
from general_manager.as_of import reject_historical_mutation
from general_manager.logging import get_logger

_SIGNAL_ARGUMENTS = frozenset(
    {
        "sender",
        "signal",
        "instance",
        "action",
        "previous_instance",
        "identification",
        "old_relevant_values",
    }
)
_WRITE_METADATA = frozenset(
    {
        "creator_id",
        "history_comment",
        "ignore_permission",
        "change_context",
        "database_alias",
    }
)

post_data_change = Signal()

pre_data_change = Signal()

data_change_transaction_started = Signal()

data_change_transaction_finishing = Signal()

data_change_transaction_finished = Signal()

P = ParamSpec("P")
R = TypeVar("R")

logger = get_logger("cache.signals")

_ORM_M2M_RUN_CONTEXT_INVALIDATION_UID = "general_manager.cache.orm_m2m"


def clear_run_scoped_orm_and_bucket_caches() -> None:
    """Invalidate only active-run ORM and bucket snapshots after a mutation."""
    from general_manager.cache.run_context import current_calculation_run_context

    context = current_calculation_run_context()
    if context is not None:
        context.clear_orm_bucket_results()
        context.clear_bucket_indexes()
        context.clear_bucket_projections()
        context.clear_trusted_orm_managers()


def _receive_orm_m2m_run_context_invalidation(
    sender: type[models.Model],
    *,
    action: str,
    **_: object,
) -> None:
    """Clear active-run snapshots after one configured native M2M mutation."""
    del sender
    if action in {"post_add", "post_remove", "post_clear"}:
        clear_run_scoped_orm_and_bucket_caches()


def _orm_m2m_through_models(
    managers: Iterable[type[object]] | None = None,
) -> tuple[type[models.Model], ...]:
    """Return unique through models owned by initialized ORM managers."""
    from general_manager.interface.orm_interface import OrmInterfaceBase
    from general_manager.manager.general_manager import GeneralManager
    from general_manager.manager.meta import GeneralManagerMeta

    if managers is None:
        managers = GeneralManagerMeta.all_classes
    through_models: list[type[models.Model]] = []
    seen: set[type[models.Model]] = set()
    for manager in managers:
        if not isinstance(manager, type) or not issubclass(manager, GeneralManager):
            continue
        interface = getattr(manager, "Interface", None)
        if not isinstance(interface, type) or not issubclass(
            interface, OrmInterfaceBase
        ):
            continue
        model = getattr(interface, "_model", None)
        if not isinstance(model, type) or not issubclass(model, models.Model):
            continue
        for field in model._meta.many_to_many:
            through = getattr(getattr(field, "remote_field", None), "through", None)
            if (
                isinstance(through, type)
                and issubclass(through, models.Model)
                and through not in seen
            ):
                seen.add(through)
                through_models.append(through)
    return tuple(through_models)


def configure_orm_m2m_run_context_invalidation() -> tuple[type[models.Model], ...]:
    """Idempotently watch GM-owned M2M through models for local cache expiry."""
    through_models = _orm_m2m_through_models()
    for through_model in through_models:
        m2m_changed.connect(
            _receive_orm_m2m_run_context_invalidation,
            sender=through_model,
            weak=False,
            dispatch_uid=cast(
                str,
                (_ORM_M2M_RUN_CONTEXT_INVALIDATION_UID, through_model),
            ),
        )
    return through_models


def _caller_in_atomic_block(database_alias: str) -> bool:
    """Read public transaction state when the configured alias is available."""
    try:
        return bool(connections[database_alias].in_atomic_block)
    except ConnectionDoesNotExist:
        # Preserve lightweight callers that replace ``transaction.atomic`` in
        # isolation. A real atomic call will still reject an unknown alias.
        return False


@overload
def data_change(func: Callable[P, R]) -> Callable[P, R]: ...


@overload
def data_change(func: classmethod[object, P, R]) -> Callable[P, R]: ...


def data_change(
    func: Callable[P, R] | classmethod[object, P, R],
) -> Callable[P, R]:
    """
    Wrap a data-modifying function with pre- and post-change signal dispatching.

    The wrapper preserves the wrapped callable's metadata with `functools.wraps`.
    It opens a dependency-cache publish barrier before the mutation,
    clears run-scoped ORM bucket/index caches, emits `pre_data_change`, invokes
    the wrapped callable, then emits `post_data_change` with the changed
    instance, previous instance, action name, identification, and copied
    `_old_values` payload. Proven unchanged built-in ORM updates skip only the
    post-change signal; pre-change preparation and transaction cleanup still run.
    Both signals receive a per-call `change_context` and
    the manager interface's database alias. ORM-backed signal dispatch and the
    mutation share one transaction. GraphQL warm-up requeue keys collected
    during signal handling are drained only after the outermost active
    data-change barrier has closed; failed mutations drain pending keys but do
    not enqueue rewarm work.

    ORM-backed outermost mutations also emit transaction lifecycle signals.
    A ``committed`` finished outcome means this GeneralManager atomic block or
    savepoint completed. When ``caller_in_atomic_block`` is true, consumers
    requiring the caller's durable commit must register work with
    ``transaction.on_commit()``.

    Parameters:
        func: Function that performs a data mutation. Methods named `create`
            are treated as class-level creates; every other name is treated as
            an instance mutation. Raw `classmethod` descriptor objects are
            accepted for compatibility; normal class methods should still prefer
            `@classmethod` outside `@data_change`.

    Returns:
        Wrapped function that returns the wrapped callable's result.

    Raises:
        BaseException: Exceptions from the wrapped callable and signal
            receivers propagate. Cleanup errors propagate when the wrapped
            callable succeeded; if the wrapped callable already failed, cleanup
            errors are logged and the original exception is re-raised. GraphQL
            warm-up enqueue errors are logged and suppressed.
    """
    decorator_source = (
        cast(Callable[P, R], func.__func__) if isinstance(func, classmethod) else func
    )

    @wraps(decorator_source)
    @suspend_data_change_outcome()
    def perform_change(*args: P.args, **kwargs: P.kwargs) -> R:
        """
        Emit pre_data_change and post_data_change signals around the wrapped function call.

        Emits a pre_data_change signal before invoking the wrapped function and a post_data_change signal afterwards. Signals are sent with `sender`, `instance`, and `action`; the post-change signal also includes `old_relevant_values`. After signaling, the wrapper removes the `_old_values` attribute from the pre-change instance if it exists.

        Parameters:
            *args: Positional arguments forwarded to the wrapped function.
            **kwargs: Keyword arguments forwarded to the wrapped function.

        Returns:
            R: The result returned by the wrapped function.
        """
        reject_historical_mutation(args[0] if args else None)

        from general_manager.cache.dependency_index import (
            begin_dependency_data_change,
            drain_invalidated_cache_keys_for_graphql_rewarm,
            end_dependency_data_change,
            is_dependency_data_change_active,
        )
        from general_manager.cache.transaction_barrier import (
            collect_transaction_rewarm_keys,
            flush_transaction_rewarm_keys,
            hold_dependency_transaction_barrier,
        )
        from general_manager.interface.orm_interface import OrmInterfaceBase
        from general_manager.manager.bulk_create import (
            CreateManyUnsupportedError,
            current_create_many_batch,
            enclosing_create_many_batch,
            validate_create_many_history,
        )

        action = decorator_source.__name__
        if action == "create":
            sender = args[0]
            instance_before = None
        else:
            instance_before = args[0]
            sender = instance_before.__class__

        interface = getattr(sender, "Interface", None)
        is_orm_backed = isinstance(interface, type) and issubclass(
            interface, OrmInterfaceBase
        )
        database_alias = DEFAULT_DB_ALIAS
        if is_orm_backed:
            database_alias = getattr(interface, "database", None) or DEFAULT_DB_ALIAS
        batch_envelope = enclosing_create_many_batch()
        if batch_envelope is not None and (
            not is_orm_backed or database_alias != batch_envelope.database_alias
        ):
            raise CreateManyUnsupportedError.routing()
        if batch_envelope is not None:
            validate_create_many_history(getattr(interface, "_model", None))
        change_context: dict[str, object] = {}
        signal_kwargs = {
            key: value for key, value in kwargs.items() if key not in _SIGNAL_ARGUMENTS
        }
        signal_kwargs["change_context"] = change_context
        signal_kwargs["database_alias"] = database_alias

        primary_exc: BaseException | None = None
        completed = False
        transaction_scope: DataChangeTransactionScope | None = None
        transaction_outcome = "rolled_back"
        begin_dependency_data_change()
        try:
            if is_orm_backed:
                hold_dependency_transaction_barrier(database_alias)
            clear_run_scoped_orm_and_bucket_caches()
            transaction_context: AbstractContextManager[None]
            if not is_orm_backed:
                transaction_context = nullcontext()
            elif current_create_many_batch(database_alias) is None:
                transaction_context = transaction.atomic(using=database_alias)
            else:
                transaction_context = transaction.atomic(
                    using=database_alias,
                    savepoint=False,
                )
            caller_in_atomic_block = (
                _caller_in_atomic_block(database_alias) if is_orm_backed else False
            )
            ownership_context = (
                own_data_change_transaction(
                    database_alias,
                    caller_in_atomic_block=caller_in_atomic_block,
                )
                if is_orm_backed
                else nullcontext()
            )
            with transaction_context, ownership_context as entered_scope:
                if is_orm_backed:
                    assert isinstance(entered_scope, DataChangeTransactionScope)
                    transaction_scope = entered_scope
                lifecycle_action = (
                    action if action in {"create", "update", "delete"} else "other"
                )
                lifecycle_kwargs = (
                    {
                        "transaction_context": transaction_scope.transaction,
                        "database_alias": database_alias,
                        "caller_in_atomic_block": (
                            transaction_scope.transaction.caller_in_atomic_block
                        ),
                        "action": lifecycle_action,
                    }
                    if transaction_scope is not None
                    else {}
                )
                if transaction_scope is not None and transaction_scope.is_outermost:
                    data_change_transaction_started.send(
                        sender=sender,
                        **lifecycle_kwargs,
                    )
                pre_data_change.send(
                    sender=sender,
                    instance=instance_before,
                    action=action,
                    **signal_kwargs,
                )
                old_relevant_values = getattr(instance_before, "_old_values", {})
                pre_identification = deepcopy(
                    getattr(instance_before, "identification", None)
                )
                operation_context = (
                    authorize_data_change_operation(database_alias)
                    if is_orm_backed
                    else nullcontext()
                )
                with (
                    operation_context,
                    capture_data_change_outcome(
                        getattr(instance_before, "_interface", None)
                    ) as outcome,
                ):
                    mutation_started = (
                        perf_counter() if transaction_scope is not None else None
                    )
                    try:
                        if isinstance(func, classmethod):
                            inner = cast(Callable[P, R], func.__func__)
                            result = inner(*args, **kwargs)
                        else:
                            result = func(*args, **kwargs)
                    finally:
                        if mutation_started is not None:
                            record_data_change_phase(
                                "database",
                                perf_counter() - mutation_started,
                                database_alias,
                            )

                clear_run_scoped_orm_and_bucket_caches()

                instance = result
                identification = getattr(instance, "identification", None)
                if identification is None:
                    identification = pre_identification

                if not outcome.unchanged:
                    if outcome.prepared_values is not None:
                        # Rebuild the payload so removed fields stay out. Keep
                        # metadata from the original call and signal wrapper.
                        signal_kwargs = {
                            **{
                                k: v
                                for k, v in signal_kwargs.items()
                                if k in _WRITE_METADATA
                            },
                            **{
                                k: v
                                for k, v in outcome.prepared_values.items()
                                if k not in _SIGNAL_ARGUMENTS
                                and k not in _WRITE_METADATA
                            },
                        }
                    post_data_change.send(
                        sender=sender,
                        instance=instance,
                        previous_instance=instance_before,
                        identification=identification,
                        action=action,
                        old_relevant_values=old_relevant_values,
                        **signal_kwargs,
                    )
                if instance_before is not None:
                    try:
                        delattr(instance_before, "_old_values")
                    except AttributeError:
                        pass
                if transaction_scope is not None and transaction_scope.is_outermost:
                    data_change_transaction_finishing.send(
                        sender=sender,
                        **lifecycle_kwargs,
                    )
                if is_orm_backed:
                    collect_transaction_rewarm_keys(database_alias, completed=True)
            if transaction_scope is not None and transaction_scope.is_outermost:
                transaction_outcome = "committed"
            completed = True
        except BaseException as error:
            primary_exc = error
            raise
        else:
            return result
        finally:
            cache_keys: tuple[str, ...] = ()
            try:
                try:
                    if transaction_scope is not None and transaction_scope.is_outermost:
                        try:
                            lifecycle_kwargs["outcome"] = transaction_outcome
                            data_change_transaction_finished.send(
                                sender=sender,
                                **lifecycle_kwargs,
                            )
                        except Exception:
                            if primary_exc is not None:
                                logger.exception(
                                    "Data-change transaction finished receiver failed "
                                    "while handling another exception."
                                )
                            else:
                                raise
                finally:
                    end_dependency_data_change()
            except Exception:
                if primary_exc is not None:
                    logger.exception(
                        "Dependency data-change cleanup failed while handling "
                        "another exception."
                    )
                else:
                    raise
            finally:
                try:
                    collected = is_orm_backed and collect_transaction_rewarm_keys(
                        database_alias, completed=completed
                    )
                    if not is_dependency_data_change_active():
                        if not collected:
                            cache_keys = (
                                drain_invalidated_cache_keys_for_graphql_rewarm()
                            )
                        flush_transaction_rewarm_keys()
                except Exception:
                    if primary_exc is not None:
                        logger.exception(
                            "Dependency data-change cleanup failed while handling "
                            "another exception."
                        )
                    else:
                        raise
            if completed and cache_keys:
                try:
                    from general_manager.api.graphql_warmup import (
                        enqueue_graphql_recipe_warmup,
                    )

                    enqueue_graphql_recipe_warmup(cache_keys)
                except Exception:
                    logger.exception("GraphQL warm-up requeue failed.")

    @wraps(decorator_source)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        from general_manager.cache.dependency_index import dependency_rewarm_scope
        from general_manager.manager.bulk_create import create_many_signal_scope

        with create_many_signal_scope(), dependency_rewarm_scope():
            return perform_change(*args, **kwargs)

    return wrapper
