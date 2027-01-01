"""GraphQL schema utilities for exposing GeneralManager models via Graphene."""

from __future__ import annotations

import asyncio
from collections import Counter
from contextlib import asynccontextmanager
from copy import deepcopy
import dataclasses
import re
from datetime import date, datetime, time
from decimal import Decimal
from time import perf_counter
from types import UnionType
from typing import (
    Any,
    AsyncIterator,
    Callable,
    ClassVar,
    ForwardRef,
    Generator,
    Iterable,
    Mapping,
    Annotated,
    Literal,
    TYPE_CHECKING,
    SupportsIndex,
    SupportsInt,
    TypeAlias,
    TypeVar,
    Union,
    cast,
    get_args,
    get_origin,
)

import graphene
from asgiref.sync import async_to_sync
from channels.layers import BaseChannelLayer
from django.core.exceptions import ObjectDoesNotExist

from general_manager.api.graphql_descriptions import (
    UNIT_ARGUMENT_DESCRIPTION,
    attach_description,
    declared_field_description,
)
from general_manager.interface.requests import RequestNotFoundError
from general_manager.manager.input import CalculationParameter
from general_manager.manager.meta import AttributeEvaluationError
from django.db import DEFAULT_DB_ALIAS, models, transaction
from django.utils.module_loading import import_string

from general_manager.api.graphql_calculation_parameters import register_parameter_input
from general_manager.api.graphql_identifiers import (
    build_identification_arguments,
    property_identifier_type,
    is_non_null_primary_key_output,
)
from general_manager.bucket.base_bucket import Bucket
from general_manager.bucket._materialized_bucket import MaterializedBucket
from general_manager.bucket.group_bucket import GroupBucket
from general_manager.bucket.request_bucket import RequestBucket
from general_manager.bucket.indexing import freeze_bucket_index_value
from general_manager.cache.cache_tracker import DependencyTracker
from general_manager.cache.dependency_index import (
    Dependency,
)
from general_manager.cache.data_change_context import record_data_change_phase
from general_manager.cache.signals import post_data_change
from general_manager.conf import get_setting
from general_manager.interface.base_interface import InterfaceBase
from general_manager.logging import get_logger
from general_manager.manager.general_manager import GeneralManager
from general_manager.manager.group_manager import GroupManager
from general_manager.measurement.measurement import Measurement
from general_manager.permission.graphql_capabilities import (
    GraphQLPermissionCapability,
    clear_capability_context,
    get_capability_context,
    get_graphql_capabilities,
)
from general_manager.uploads.graphql_types import (
    StoredFile,
    StoredImage,
    create_stored_file_value,
)
from general_manager.utils.format_string import pascal_to_snake
from general_manager.utils.type_checks import safe_issubclass

from graphql import GraphQLError

# Imports from extracted submodules
# Note: several names are imported purely for re-export to preserve the public
# API of this module (code outside this package imports them from here).
from general_manager.api.graphql_errors import (
    BigIntScalar,  # noqa: F401  # re-exported
    SubscriptionEvent,
    InvalidMeasurementValueError,  # noqa: F401  # re-exported
    UnsupportedGraphQLFieldTypeError,  # noqa: F401  # re-exported
    InvalidGeneralManagerClassError,
    GrapheneBaseTypeClass,
    MissingChannelLayerError,  # noqa: F401  # re-exported
    MissingManagerIdentifierError,  # noqa: F401  # re-exported
    EXPECTED_MANAGER_ERRORS,  # noqa: F401  # re-exported
    SUSPICIOUS_MANAGER_ERRORS,  # noqa: F401  # re-exported
    HANDLED_MANAGER_ERRORS as HANDLED_MANAGER_ERRORS,
    ValidationFieldNameMapper,
    MeasurementType as MeasurementType,
    MeasurementScalar as MeasurementScalar,
    PageInfo,
    get_read_permission_filter,  # noqa: F401  # re-exported
    map_field_to_graphene_base_type as _map_field_to_graphene_base_type_fn,
    handle_graph_ql_error as _handle_graph_ql_error_fn,
)
from general_manager.api.graphql_mutations import (
    create_write_fields as _create_write_fields_fn,
    generate_create_mutation_class as _generate_create_mutation_class_fn,
    generate_update_mutation_class as _generate_update_mutation_class_fn,
    generate_delete_mutation_class as _generate_delete_mutation_class_fn,
)
from general_manager.api.graphql_output import (
    _value_field_is_identifier,
    create_output_field_resolver,
    map_graphql_output_annotation,
    resolve_output_type_hints,
)
from general_manager.api.graphql_resolvers import (
    parse_input as _parse_input_fn,
    apply_query_parameters as _apply_query_parameters_fn,
    apply_permission_filters as _apply_permission_filters_fn,
    apply_pagination as _apply_pagination_fn,
    apply_grouping as _apply_grouping_fn,
    check_read_permission as _check_read_permission_fn,
    check_read_permission_for_user as _check_read_permission_for_user_fn,
    can_read_instance_for_user as _can_read_instance_for_user_fn,
    authorize_singular_manager_output,
    is_non_null_primary_key_type,
    relation_id_alias_field,
    can_read_class_for_user as _can_read_class_for_user_fn,
    create_measurement_resolver as _create_measurement_resolver_fn,
    create_normal_resolver as _create_normal_resolver_fn,
    create_list_resolver as _create_list_resolver_fn,
    create_resolver as _create_resolver_fn,
    resolve_with_read_permission as _resolve_with_read_permission_fn,
    UnsupportedGroupedFieldError,
)
from general_manager.api.graphql_ordering import (
    OrderingTypes,
    clear_ordering_type_cache,
    create_ordering_types,
    sortable_field_paths,
)
from general_manager.api.graphql_groups import (
    create_group_resolver as _create_group_resolver_fn,
    eligible_group_key_fields as _eligible_group_key_fields_fn,
    group_sortable_field_paths as _group_sortable_field_paths_fn,
)
from general_manager.api.graphql_relations import resolve_general_manager_type
from general_manager.api.graphql_search import (
    register_search_query as _register_search_query_fn,
    create_search_union as _create_search_union_fn,
    create_search_result_type as _create_search_result_type_fn,
    parse_search_filters as _parse_search_filters_fn,
    merge_permission_filters as _merge_permission_filters_fn,
    matches_filters as _matches_filters_fn,
    passes_permission_filters as _passes_permission_filters_fn,
    get_filter_options as _get_filter_options_fn,
    create_filter_options as _create_filter_options_fn,
    normalize_filter_input as _normalize_filter_input_fn,
)
from general_manager.api.notification_batching import _queue_notification
from general_manager.api.graphql_type import (
    GraphQLType,
    get_registered_graphql_types,
)
from general_manager.api.graphql_subscriptions import (
    get_channel_layer_safe as _get_channel_layer_fn,
    group_name as _group_name_fn,
    class_group_name as _class_group_name_fn,
    refresh_group_name as _refresh_group_name_fn,
    dispatch_subscription_event as _dispatch_subscription_event_fn,
    channel_listener as _channel_listener_fn,
    channel_message_listener as _channel_message_listener_fn,
    prime_graphql_properties as _prime_graphql_properties_fn,
    dependencies_from_tracker as _dependencies_from_tracker_fn,
    subscription_property_names as _subscription_property_names_fn,
    resolve_subscription_dependencies as _resolve_subscription_dependencies_fn,
    instantiate_manager as _instantiate_manager_fn,
)
from general_manager.api.registry import GraphQLRegistry

if TYPE_CHECKING:
    from graphene import ResolveInfo as GraphQLResolveInfo
    from general_manager.permission.base_permission import PermissionConstraint

logger = get_logger("api.graphql")

IntCoercible: TypeAlias = str | bytes | bytearray | SupportsInt | SupportsIndex
SUBSCRIPTION_HYDRATION_ERRORS: tuple[type[Exception], ...] = (
    *HANDLED_MANAGER_ERRORS,
    ObjectDoesNotExist,
)


GeneralManagerT = TypeVar("GeneralManagerT", bound=GeneralManager)
GraphQLFieldMap = dict[str, object]
GraphQLFilterMapping = dict[str, object]
GraphQLFilterInput = Mapping[str, object] | str | None
GraphQLSearchFilterInput = (
    GraphQLFilterMapping | str | list[GraphQLFilterMapping] | None
)
GraphQLIdentification = dict[str, object]
GraphQLResolver = Callable[..., object]
GraphQLListGetter = Callable[[object, bool], Bucket[GeneralManager] | None]
GraphQLFilterNormalizer = Callable[
    [GraphQLFilterMapping],
    dict[str, GraphQLFilterMapping],
]
GraphQLMutationMap = dict[str, type[graphene.Mutation]]
_SUBSCRIPTION_CLEANUP_FAILURE_MESSAGE = "subscription cleanup failed"
_SUBSCRIPTION_ROLLBACK_FAILURE_MESSAGE = "subscription setup and rollback failed"
_SUBSCRIPTION_STREAM_CLEANUP_FAILURE_MESSAGE = "subscription stream and cleanup failed"


def _contains_graphql_output_type(
    annotation: object,
    output_classes: Mapping[str, type[GraphQLType]],
) -> bool:
    """Return whether an annotation contains a registered GraphQL output class."""
    if isinstance(annotation, ForwardRef):
        annotation = annotation.__forward_arg__
    if isinstance(annotation, str):
        name = annotation.strip()
        if len(name) >= 2 and name[0] == name[-1] and name[0] in {"'", '"'}:
            name = name[1:-1].strip()
        return name in output_classes
    origin = get_origin(annotation)
    if origin is Annotated:
        args = get_args(annotation)
        return bool(args) and _contains_graphql_output_type(args[0], output_classes)
    if origin is Literal:
        return False
    if safe_issubclass(annotation, GraphQLType):
        return True
    return any(
        _contains_graphql_output_type(argument, output_classes)
        for argument in get_args(annotation)
    )


def _contains_measurement(annotation: object) -> bool:
    """Return whether an annotation contains a Measurement output value."""
    if isinstance(annotation, ForwardRef):
        annotation = annotation.__forward_arg__
    if isinstance(annotation, str):
        return annotation.strip("'\"") == "Measurement"
    if safe_issubclass(annotation, Measurement):
        return True
    return any(_contains_measurement(argument) for argument in get_args(annotation))


class InvalidGraphQLMutationDefaultError(TypeError):
    """Raised when the global generated CRUD default is not boolean."""

    def __init__(self) -> None:
        super().__init__("GRAPHQL_MUTATIONS_ENABLED must be a bool.")


class InvalidGraphQLMutationConfigurationError(TypeError):
    """Raised when a manager's generated CRUD allowlist is invalid."""

    def __init__(self, manager_name: str) -> None:
        super().__init__(
            f"{manager_name}.__graphql_mutations__ must be a set or frozenset "
            "containing only 'create', 'update', and 'delete'."
        )


class GraphQLOutputTypeError(ValueError):
    """Raised when an output declaration cannot be registered safely."""

    @classmethod
    def duplicate_declaration(cls, name: str) -> GraphQLOutputTypeError:
        return cls(
            f"Duplicate GraphQL output declaration name '{name}' is not allowed."
        )

    @classmethod
    def already_registered(cls, generated_name: str) -> GraphQLOutputTypeError:
        return cls(f"GraphQL output type '{generated_name}' is already registered.")

    @classmethod
    def registry_collision(
        cls,
        generated_name: str,
        source_name: str,
        registered_name: str,
    ) -> GraphQLOutputTypeError:
        return cls(
            f"GraphQL output type '{generated_name}' collides with the "
            f"registered {source_name} '{registered_name}'."
        )

    @classmethod
    def schema_collision(
        cls,
        generated_name: str,
        registered_name: str,
    ) -> GraphQLOutputTypeError:
        return cls(
            f"GraphQL output type '{generated_name}' collides with the "
            f"existing schema type '{registered_name}'."
        )


async def _cleanup_subscription_resources(
    channel_layer: BaseChannelLayer,
    channel_name: str,
    joined_groups: Iterable[str],
    listener_task: asyncio.Task[None] | None = None,
) -> None:
    """Stop a listener and attempt to discard every successfully joined group."""
    cleanup_errors: list[BaseException] = []
    if listener_task is not None:
        listener_task.cancel()
        try:
            await listener_task
        except asyncio.CancelledError:
            pass
        except BaseException as exc:  # noqa: BLE001
            cleanup_errors.append(exc)

    for group in joined_groups:
        try:
            await channel_layer.group_discard(group, channel_name)
        except BaseException as exc:  # noqa: BLE001
            cleanup_errors.append(exc)

    if len(cleanup_errors) == 1:
        raise cleanup_errors[0]
    if cleanup_errors:
        raise BaseExceptionGroup(
            _SUBSCRIPTION_CLEANUP_FAILURE_MESSAGE,
            cleanup_errors,
        )


async def _join_subscription_groups(
    channel_layer: BaseChannelLayer,
    channel_name: str,
    group_names: Iterable[str],
) -> list[str]:
    """Join groups and roll back every successful join if a later join fails."""
    joined_groups: list[str] = []
    try:
        for group in group_names:
            await channel_layer.group_add(group, channel_name)
            joined_groups.append(group)
    except BaseException as setup_error:
        try:
            await _cleanup_subscription_resources(
                channel_layer,
                channel_name,
                joined_groups,
            )
        except BaseException as cleanup_error:  # noqa: BLE001
            raise BaseExceptionGroup(
                _SUBSCRIPTION_ROLLBACK_FAILURE_MESSAGE,
                [setup_error, cleanup_error],
            ) from None
        raise
    return joined_groups


@asynccontextmanager
async def _subscription_cleanup_scope(
    channel_layer: BaseChannelLayer,
    channel_name: str,
    joined_groups: Iterable[str],
    listener_task: asyncio.Task[None],
) -> AsyncIterator[None]:
    """Clean subscription resources without masking an active stream failure."""
    try:
        yield
    except BaseException as stream_error:
        try:
            await _cleanup_subscription_resources(
                channel_layer,
                channel_name,
                joined_groups,
                listener_task,
            )
        except BaseException as cleanup_error:  # noqa: BLE001
            raise BaseExceptionGroup(
                _SUBSCRIPTION_STREAM_CLEANUP_FAILURE_MESSAGE,
                [stream_error, cleanup_error],
            ) from None
        raise
    else:
        await _cleanup_subscription_resources(
            channel_layer,
            channel_name,
            joined_groups,
            listener_task,
        )


class GraphQL:
    """Static helper that builds GraphQL types, queries, and mutations for managers."""

    _query_class: ClassVar[type[graphene.ObjectType] | None] = None
    _mutation_class: ClassVar[type[graphene.ObjectType] | None] = None
    _subscription_class: ClassVar[type[graphene.ObjectType] | None] = None
    _mutations: ClassVar[GraphQLMutationMap] = {}
    _query_fields: ClassVar[GraphQLFieldMap] = {}
    _subscription_fields: ClassVar[GraphQLFieldMap] = {}
    _page_type_registry: ClassVar[dict[str, type[graphene.ObjectType]]] = {}
    _group_type_registry: ClassVar[dict[str, type[graphene.ObjectType]]] = {}
    _group_page_type_registry: ClassVar[dict[str, type[graphene.ObjectType]]] = {}
    _subscription_payload_registry: ClassVar[dict[str, type[graphene.ObjectType]]] = {}
    graphql_type_registry: ClassVar[dict[str, type[graphene.ObjectType]]] = {}
    graphql_output_type_registry: ClassVar[dict[str, type[graphene.ObjectType]]] = {}
    _value_input_type_cache: ClassVar[
        dict[type[GraphQLType], type[graphene.InputObjectType]]
    ] = {}
    graphql_filter_type_registry: ClassVar[
        dict[str, type[graphene.InputObjectType]]
    ] = {}
    graphql_capability_type_registry: ClassVar[
        dict[str, type[graphene.ObjectType]]
    ] = {}
    manager_registry: ClassVar[dict[str, type[GeneralManager]]] = {}
    _search_union: ClassVar[type[graphene.Union] | None] = None
    _search_result_type: ClassVar[type[graphene.ObjectType] | None] = None
    _schema: ClassVar[graphene.Schema | None] = None

    @staticmethod
    def _get_channel_layer(strict: bool = False) -> BaseChannelLayer | None:
        """
        Compatibility wrapper for ``graphql_subscriptions.get_channel_layer_safe(strict)``.

        Returns the configured Channels layer or ``None``; raises
        ``MissingChannelLayerError`` when ``strict`` is true and no layer exists.
        """
        return _get_channel_layer_fn(strict)

    @classmethod
    def get_schema(cls) -> graphene.Schema | None:
        """
        Get the currently configured Graphene schema for the GraphQL registry.

        Returns:
            The active `graphene.Schema` instance, or `None` if no schema has been created.
        """
        return cls._schema

    @classmethod
    def reset_registry(cls) -> None:
        """
        Reset all class-level registries to their initial empty state.

        Useful in tests to isolate schema construction between test cases.
        """
        cls._query_class = None
        cls._mutation_class = None
        cls._subscription_class = None
        cls._mutations = {}
        cls._query_fields = {}
        cls._subscription_fields = {}
        cls._page_type_registry = {}
        cls._group_type_registry = {}
        cls._group_page_type_registry = {}
        cls._subscription_payload_registry = {}
        cls.graphql_type_registry = {}
        cls.graphql_output_type_registry = {}
        cls._value_input_type_cache = {}
        cls.graphql_filter_type_registry = {}
        cls.graphql_capability_type_registry = {}
        cls.manager_registry = {}
        cls._search_union = None
        cls._search_result_type = None
        cls._schema = None
        clear_ordering_type_cache()
        from general_manager.chat.schema_index import clear_schema_index_cache

        clear_schema_index_cache()

    @classmethod
    def register_file_upload_mutation(cls) -> None:
        """Register the generic begin-upload mutation when the feature is enabled."""

        from general_manager.uploads.graphql import register_file_upload_mutation

        register_file_upload_mutation(cls._mutations)

    @classmethod
    def get_registry_snapshot(cls) -> GraphQLRegistry:
        """
        Return a snapshot of the current registry state as a :class:`GraphQLRegistry` dataclass.

        Useful for inspecting registered types and mutations in tests without
        depending on the mutable class variables directly.
        """
        return GraphQLRegistry(
            query_class=cls._query_class,
            mutation_class=cls._mutation_class,
            subscription_class=cls._subscription_class,
            schema=cls._schema,
            mutations=dict(cls._mutations),
            query_fields=dict(cls._query_fields),
            subscription_fields=dict(cls._subscription_fields),
            page_type_registry=dict(cls._page_type_registry),
            group_type_registry=dict(cls._group_type_registry),
            group_page_type_registry=dict(cls._group_page_type_registry),
            subscription_payload_registry=dict(cls._subscription_payload_registry),
            graphql_type_registry=dict(cls.graphql_type_registry),
            graphql_output_type_registry=dict(cls.graphql_output_type_registry),
            graphql_filter_type_registry=dict(cls.graphql_filter_type_registry),
            graphql_capability_type_registry=dict(cls.graphql_capability_type_registry),
            manager_registry=dict(cls.manager_registry),
            search_union=cls._search_union,
            search_result_type=cls._search_result_type,
        )

    @classmethod
    def create_graphql_output_type(
        cls,
        output_class: type[GraphQLType],
    ) -> type[graphene.ObjectType]:
        """Generate and register a Graphene type for an output declaration.

        Output declarations are value objects only: generating one never adds
        query, mutation, or subscription fields and never registers a manager.
        The declaration registry is process-wide, while generated types belong
        to the current GraphQL registry lifecycle and are therefore reset by
        :meth:`reset_registry`.
        """
        declarations = get_registered_graphql_types()
        declaration_names = [declaration.__name__ for declaration in declarations]
        duplicate_names = sorted(
            name for name, count in Counter(declaration_names).items() if count > 1
        )
        if duplicate_names:
            duplicate_name = duplicate_names[0]
            raise GraphQLOutputTypeError.duplicate_declaration(duplicate_name)

        output_classes = dict(zip(declaration_names, declarations, strict=True))
        output_name = output_class.__name__
        generated_name = f"{output_name}Type"
        existing = cls.graphql_output_type_registry.get(output_name)
        if existing is not None:
            source = getattr(existing, "__graphql_output_declaration__", None)
            if source is output_class:
                return existing
            raise GraphQLOutputTypeError.already_registered(generated_name)

        cls._validate_graphql_output_type_name(
            output_name=output_name,
            generated_name=generated_name,
        )

        hints = resolve_output_type_hints(
            output_class,
            manager_registry=cls.manager_registry,
            output_class_registry=output_classes,
        )
        fields: dict[str, graphene.Field] = {}
        for declared_field in dataclasses.fields(output_class):
            is_identifier = _value_field_is_identifier(output_name, declared_field)
            mapped = map_graphql_output_annotation(
                hints[declared_field.name],
                owner_name=output_name,
                field_name=declared_field.name,
                manager_registry=cls.manager_registry,
                manager_type_registry=cls.graphql_type_registry,
                output_class_registry=output_classes,
                output_type_registry=cls.graphql_output_type_registry,
                measurement_type=MeasurementType,
                scalar_mapper=cls._map_field_to_graphene_base_type,
                is_identifier=is_identifier,
            )
            field = cast(graphene.Field, mapped.field)
            attach_description(
                field, declared_field_description(output_class, declared_field.name)
            )
            field.resolver = create_output_field_resolver(
                declared_field.name,
                mapped.resolver_type,
            )
            fields[declared_field.name] = field

        generated = type(
            generated_name,
            (graphene.ObjectType,),
            {
                "__graphql_output_declaration__": output_class,
                **(
                    {"__doc__": output_class.__doc__}
                    if output_class.__dict__.get("graphql_publish_docstring") is True
                    else {}
                ),
            },
        )
        # Graphene reserves class attributes such as ``Meta`` and interprets
        # ``resolve_<field>`` attributes as resolver methods.  Mounting fields
        # directly in the generated options keeps the GraphQL field namespace
        # independent from those class-level namespaces; each Field carries
        # its resolver explicitly.
        generated._meta.fields.update(fields)  # type: ignore[attr-defined]
        cls.graphql_output_type_registry[output_name] = generated
        return generated

    @classmethod
    def _validate_graphql_output_type_name(
        cls,
        *,
        output_name: str,
        generated_name: str,
    ) -> None:
        """Reject known GraphQL type-name collisions before registry mutation."""

        def _type_name(value: object) -> str | None:
            name = getattr(value, "_meta", None)
            if name is not None:
                name = getattr(name, "name", None)
            if isinstance(name, str):
                return name
            name = getattr(value, "name", None)
            return name if isinstance(name, str) else getattr(value, "__name__", None)

        for framework_type in (MeasurementType, PageInfo, StoredFile, StoredImage):
            framework_name = _type_name(framework_type)
            if framework_name == generated_name:
                raise GraphQLOutputTypeError.registry_collision(
                    generated_name,
                    "framework GraphQL type",
                    framework_name,
                )

        registry_sources: tuple[
            tuple[str, Mapping[str, object], frozenset[str], bool], ...
        ] = (
            ("manager", cls.manager_registry, frozenset((output_name,)), False),
            (
                "manager GraphQL type",
                cls.graphql_type_registry,
                frozenset((output_name,)),
                True,
            ),
            (
                "output GraphQL type",
                cls.graphql_output_type_registry,
                frozenset(),
                True,
            ),
            (
                "page GraphQL type",
                cls._page_type_registry,
                frozenset((generated_name,)),
                True,
            ),
            (
                "subscription payload GraphQL type",
                cls._subscription_payload_registry,
                frozenset(),
                True,
            ),
            (
                "capability GraphQL type",
                cls.graphql_capability_type_registry,
                frozenset((generated_name,)),
                True,
            ),
        )
        for source_name, registry, schema_keys, check_type_name in registry_sources:
            for registered_name, registered_type in registry.items():
                if registered_name in schema_keys or (
                    check_type_name and _type_name(registered_type) == generated_name
                ):
                    raise GraphQLOutputTypeError.registry_collision(
                        generated_name,
                        source_name,
                        registered_name,
                    )

        schema = cls._schema
        graphql_schema = getattr(schema, "graphql_schema", None)
        type_map = getattr(graphql_schema, "type_map", None)
        if isinstance(type_map, Mapping):
            for registered_name, registered_type in type_map.items():
                if (
                    registered_name == generated_name
                    or _type_name(registered_type) == generated_name
                ):
                    raise GraphQLOutputTypeError.schema_collision(
                        generated_name,
                        registered_name,
                    )

    @staticmethod
    def _group_name(
        manager_class: type[GeneralManager], identification: GraphQLIdentification
    ) -> str:
        """
        Compatibility wrapper for ``graphql_subscriptions.group_name(manager_class, identification)``.

        Returns the deterministic instance channel group name for the manager
        class and identification mapping.
        """
        return _group_name_fn(manager_class, identification)

    @staticmethod
    def _class_group_name(manager_class: type[GeneralManager]) -> str:
        """
        Compatibility wrapper for ``graphql_subscriptions.class_group_name(manager_class)``.

        Returns the deterministic class-wide channel group name.
        """
        return _class_group_name_fn(manager_class)

    @staticmethod
    def _refresh_group_name(manager_class: type[GeneralManager]) -> str:
        """
        Compatibility wrapper for ``graphql_subscriptions.refresh_group_name(manager_class)``.

        Returns the deterministic manager-wide refresh group name.
        """
        return _refresh_group_name_fn(manager_class)

    @staticmethod
    async def _channel_listener(
        channel_layer: BaseChannelLayer,
        channel_name: str,
        queue: asyncio.Queue[str],
    ) -> None:
        """
        Compatibility wrapper for ``graphql_subscriptions.channel_listener(channel_layer, channel_name, queue)``.

        Enqueues non-null action values from ``gm.subscription.event`` messages
        and exits silently when cancelled.
        """
        await _channel_listener_fn(channel_layer, channel_name, queue)

    @staticmethod
    async def _channel_message_listener(
        channel_layer: BaseChannelLayer,
        channel_name: str,
        queue: asyncio.Queue[GraphQLFieldMap],
    ) -> None:
        """
        Compatibility wrapper for ``graphql_subscriptions.channel_message_listener(channel_layer, channel_name, queue)``.

        Enqueues complete ``gm.subscription.event`` messages with a present
        action and exits silently when cancelled.
        """
        await _channel_message_listener_fn(channel_layer, channel_name, queue)

    @classmethod
    def create_graphql_mutation(cls, generalManagerClass: type[GeneralManager]) -> None:
        """
        Register GraphQL mutation classes for a GeneralManager and store them in the class mutation registry.

        If the manager class has no `Interface`, this method returns without
        registering anything. Otherwise, it generates create/update/delete
        mutation classes when the manager's Interface advertises support for the
        corresponding operation: either by overriding the `InterfaceBase` method
        or by listing the operation in `Interface.get_capabilities()`. The
        manager's `__graphql_mutations__` set or frozenset must also include that
        operation. When omitted, the global GRAPHQL_MUTATIONS_ENABLED setting
        defaults to True (all three operations); False hides all. Explicit
        inherited allowlists override that default. An empty set
        disables generated CRUD without changing Python writes, permissions,
        queries, or separately registered custom mutations. Invalid allowlists
        raise `TypeError` before mutation registration changes. Each
        successfully generated mutation is stored on the class-level registry
        (`_mutations`) under the names `create<ManagerName>`,
        `update<ManagerName>`, and `delete<ManagerName>`. If a mutation factory
        returns `None`, that mutation kind is skipped and later supported kinds
        are still considered.

        Parameters:
            generalManagerClass (type[GeneralManager]): The GeneralManager subclass whose Interface determines which mutations are created and registered.
        """

        interface_cls: InterfaceBase | None = getattr(
            generalManagerClass, "Interface", None
        )
        if not interface_cls:
            return None

        supported_mutations = {"create", "update", "delete"}
        global_default = get_setting("GRAPHQL_MUTATIONS_ENABLED", True)
        if not isinstance(global_default, bool):
            raise InvalidGraphQLMutationDefaultError()
        graphql_mutations = getattr(
            generalManagerClass,
            "__graphql_mutations__",
            supported_mutations if global_default else frozenset(),
        )
        if not isinstance(graphql_mutations, (set, frozenset)) or not (
            graphql_mutations <= supported_mutations
        ):
            raise InvalidGraphQLMutationConfigurationError(generalManagerClass.__name__)

        manager_name = generalManagerClass.__name__

        def resolve_written_record(
            payload: Mapping[str, object], info: GraphQLResolveInfo
        ) -> object:
            # Write authority and readability of the returned row are independent.
            return authorize_singular_manager_output(payload.get(manager_name), info)

        default_return_values = {
            "success": graphene.Boolean(),
            manager_name: graphene.Field(
                lambda: cls.graphql_type_registry[manager_name],
                resolver=(
                    resolve_written_record
                    if is_non_null_primary_key_type(
                        cls.graphql_type_registry.get(manager_name)
                    )
                    else None
                ),
            ),
        }
        capabilities = interface_cls.get_capabilities()

        def _supports(op_name: str, method_name: str) -> bool:
            """
            Determine whether the interface supports a given operation.

            Parameters:
                op_name (str): Logical name of the operation (e.g., "create", "update", "delete") to check against the interface's reported capabilities.
                method_name (str): Name of the InterfaceBase method to inspect on `interface_cls` to see if it has been overridden.

            Returns:
                bool: `True` if the method is overridden on the interface class or if `op_name` appears in the interface's capabilities, `False` otherwise.
            """
            method = getattr(interface_cls, method_name)
            base_method = getattr(InterfaceBase, method_name)
            method_overridden = base_method.__code__ != method.__code__
            return method_overridden or op_name in capabilities

        if "create" in graphql_mutations and _supports("create", "create"):
            create_name = f"create{generalManagerClass.__name__}"
            create_mutation = cls.generate_create_mutation_class(
                generalManagerClass, default_return_values
            )
            if create_mutation is not None:
                cls._mutations[create_name] = create_mutation
                logger.debug(
                    "registered graphql mutation",
                    context={
                        "manager": generalManagerClass.__name__,
                        "mutation": create_name,
                    },
                )

        if "update" in graphql_mutations and _supports("update", "update"):
            update_name = f"update{generalManagerClass.__name__}"
            update_mutation = cls.generate_update_mutation_class(
                generalManagerClass, default_return_values
            )
            if update_mutation is not None:
                cls._mutations[update_name] = update_mutation
                logger.debug(
                    "registered graphql mutation",
                    context={
                        "manager": generalManagerClass.__name__,
                        "mutation": update_name,
                    },
                )

        if "delete" in graphql_mutations and _supports("delete", "delete"):
            delete_name = f"delete{generalManagerClass.__name__}"
            delete_mutation = cls.generate_delete_mutation_class(
                generalManagerClass, default_return_values
            )
            if delete_mutation is not None:
                cls._mutations[delete_name] = delete_mutation
                logger.debug(
                    "registered graphql mutation",
                    context={
                        "manager": generalManagerClass.__name__,
                        "mutation": delete_name,
                    },
                )

    @classmethod
    def create_graphql_interface(
        cls, generalManagerClass: type[GeneralManager]
    ) -> None:
        """
        Create and register a Graphene ObjectType for a GeneralManager class and expose its queries and subscription.

        If the manager class has no `Interface`, this method returns without
        registering anything. Otherwise it builds a Graphene type by mapping the
        manager's Interface attributes and GraphQLProperties to Graphene fields
        and resolvers, registers the resulting type and manager in the GraphQL
        registries, adds corresponding list/detail query fields, adds
        subscription fields, and adds a `capabilities` field when the manager
        exposes GraphQL permission capabilities.

        Parameters:
            generalManagerClass (type[GeneralManager]): The manager class whose Interface and GraphQLProperties are used to generate Graphene fields and resolvers.
        """
        interface_cls: InterfaceBase | None = getattr(
            generalManagerClass, "Interface", None
        )
        if not interface_cls:
            return None

        logger.info(
            "building graphql interface",
            context={"manager": generalManagerClass.__name__},
        )

        graphene_type_name = f"{generalManagerClass.__name__}Type"
        fields: GraphQLFieldMap = {}
        has_non_null_primary_key = False

        # Only declared typed-list inputs opt into native list output semantics.
        input_fields = getattr(interface_cls, "input_fields", {})
        # Map Attribute Types to Graphene Fields
        for field_name, attribute_info in interface_cls.get_attribute_types().items():
            field_info: Mapping[str, object] = attribute_info
            input_field = input_fields.get(field_name)
            is_collection_input = getattr(input_field, "is_collection", False) is True
            if is_collection_input:
                field_info = {**field_info, "is_collection_input": True}
            field_type = field_info["type"]
            resolved_manager_type = resolve_general_manager_type(
                field_type,
                cls.manager_registry,
            )
            resolved_field_type = (
                field_type
                if is_collection_input
                else resolved_manager_type or field_type
            )
            field = cls._map_field_to_graphene_read(
                resolved_field_type, field_name, field_info
            )
            if isinstance(field, graphene.ID) and is_non_null_primary_key_output(
                generalManagerClass, field_name, field_info
            ):
                field = graphene.ID(required=True)
                has_non_null_primary_key = True
            fields[field_name] = field
            resolver_name = f"resolve_{field_name}"
            if field_info.get("orm_field_kind") in {"file", "image"}:

                def resolve_stored_file(
                    manager_instance: GeneralManager,
                    info: GraphQLResolveInfo,
                    *,
                    _field_name: str = field_name,
                    _manager_name: str = generalManagerClass.__name__,
                ) -> object:
                    if isinstance(manager_instance, GroupManager):
                        raise UnsupportedGroupedFieldError.file_fields()
                    return cls._resolve_with_read_permission(
                        manager_instance,
                        info,
                        _field_name,
                        lambda: create_stored_file_value(
                            manager_instance,
                            info,
                            field_name=_field_name,
                            manager_name=_manager_name,
                        ),
                    )

                fields[resolver_name] = resolve_stored_file
            elif is_collection_input:
                fields[resolver_name] = (
                    cls._create_measurement_resolver(field_name)
                    if safe_issubclass(get_args(field_type)[0], Measurement)
                    else _create_normal_resolver_fn(
                        field_name,
                        authorize_manager_collection=resolve_general_manager_type(
                            get_args(field_type)[0], cls.manager_registry
                        )
                        is not None,
                    )
                )
            else:
                fields[resolver_name] = cls._create_resolver(
                    field_name,
                    cast(type, resolved_field_type),
                )
            if (
                field_name.endswith("_list")
                and resolved_manager_type is not None
                and cls._is_bucket_collection_field(field_type, field_info)
            ):
                fields[resolver_name] = cls._create_relation_list_resolver(
                    field_name, resolved_manager_type
                )
                cls._add_relation_group_field(
                    fields,
                    field_name,
                    resolved_manager_type,
                )

        output_classes = {
            output_class.__name__: output_class
            for output_class in get_registered_graphql_types()
        }

        # handle GraphQLProperty attributes
        for (
            attr_name,
            attr_value,
        ) in generalManagerClass.Interface.get_graph_ql_properties().items():
            raw_hint = attr_value.graphql_type_hint

            if attr_value.is_identifier:
                native_type, is_collection = property_identifier_type(
                    raw_hint,
                    owner_name=generalManagerClass.__name__,
                    field_name=attr_name,
                )
                fields[attr_name] = (
                    graphene.List(graphene.ID) if is_collection else graphene.ID()
                )
                fields[f"resolve_{attr_name}"] = cls._create_resolver(
                    attr_name, native_type
                )
                continue

            property_relation_manager = resolve_general_manager_type(
                raw_hint,
                cls.manager_registry,
            )
            is_generated_relation = (
                getattr(attr_value, "_general_manager_generated_relation", False)
                is True
            )
            property_page_hint = raw_hint
            if get_origin(property_page_hint) in {Union, UnionType}:
                non_none_hints = [
                    hint
                    for hint in get_args(property_page_hint)
                    if hint is not type(None)
                ]
                if len(non_none_hints) == 1:
                    property_page_hint = non_none_hints[0]
            property_origin = get_origin(property_page_hint)
            if (
                attr_name.endswith("_list")
                and property_relation_manager is not None
                and safe_issubclass(property_origin, Bucket)
            ):
                fields[attr_name] = cls._map_field_to_graphene_read(
                    property_relation_manager,
                    attr_name,
                )
                fields[f"resolve_{attr_name}"] = cls._create_relation_list_resolver(
                    attr_name,
                    property_relation_manager,
                )
                cls._add_relation_group_field(
                    fields,
                    attr_name,
                    property_relation_manager,
                )
                continue

            if _contains_measurement(raw_hint):
                mapped = map_graphql_output_annotation(
                    raw_hint,
                    owner_name=generalManagerClass.__name__,
                    field_name=attr_name,
                    manager_registry=cls.manager_registry,
                    manager_type_registry=cls.graphql_type_registry,
                    output_class_registry=output_classes,
                    output_type_registry=cls.graphql_output_type_registry,
                    measurement_type=MeasurementType,
                    scalar_mapper=cls._map_field_to_graphene_base_type,
                )
                mapped_field = cast(graphene.Field, mapped.field)
                mapped_type = mapped_field.type
                if isinstance(mapped_type, graphene.NonNull):
                    mapped_type = mapped_type.of_type
                fields[attr_name] = graphene.Field(
                    mapped_type,
                    target_unit=graphene.String(description=UNIT_ARGUMENT_DESCRIPTION),
                )
                fields[f"resolve_{attr_name}"] = cls._create_resolver(
                    attr_name,
                    cast(type, mapped.resolver_type),
                )
                continue

            if _contains_graphql_output_type(raw_hint, output_classes):
                mapped = map_graphql_output_annotation(
                    raw_hint,
                    owner_name=generalManagerClass.__name__,
                    field_name=attr_name,
                    manager_registry=cls.manager_registry,
                    manager_type_registry=cls.graphql_type_registry,
                    output_class_registry=output_classes,
                    output_type_registry=cls.graphql_output_type_registry,
                    measurement_type=MeasurementType,
                    scalar_mapper=cls._map_field_to_graphene_base_type,
                )
                fields[attr_name] = mapped.field
                fields[f"resolve_{attr_name}"] = cls._create_resolver(
                    attr_name,
                    cast(type, mapped.resolver_type),
                )
                continue

            origin = get_origin(raw_hint)
            type_args = [t for t in get_args(raw_hint) if t is not type(None)]

            if origin in (Union, UnionType) and type_args:
                raw_hint = type_args[0]
                origin = get_origin(raw_hint)
                type_args = [t for t in get_args(raw_hint) if t is not type(None)]

            if origin in (list, tuple, set):
                element = type_args[0] if type_args else object
                manager_type = resolve_general_manager_type(
                    element,
                    cls.manager_registry,
                )
                if manager_type is not None:
                    graphene_field = graphene.List(
                        lambda elem=manager_type: GraphQL.graphql_type_registry[
                            elem.__name__
                        ]
                    )
                else:
                    base_type = GraphQL._map_field_to_graphene_base_type(
                        element if isinstance(element, type) else str
                    )
                    graphene_field = graphene.List(base_type)
                resolved_type = manager_type or (
                    element if isinstance(element, type) else str
                )
            else:
                resolved_type = (
                    cast(type[object], type_args[0])
                    if type_args
                    else cast(type[object], raw_hint)
                )
                resolved_type = (
                    resolve_general_manager_type(
                        resolved_type,
                        cls.manager_registry,
                    )
                    or resolved_type
                )
                if property_relation_manager is not None and not is_generated_relation:
                    graphene_field = graphene.Field(
                        lambda manager=property_relation_manager: cls.graphql_type_registry[
                            manager.__name__
                        ]
                    )
                else:
                    graphene_field = cls._map_field_to_graphene_read(
                        resolved_type, attr_name
                    )

            fields[attr_name] = graphene_field
            # Native property values follow their annotations. Generated reverse
            # relations retain their paginated resolver despite a manager hint.
            fields[f"resolve_{attr_name}"] = (
                _create_normal_resolver_fn(
                    attr_name,
                    authorize_manager_collection=origin in (list, tuple, set),
                )
                if property_relation_manager is not None and not is_generated_relation
                else cls._create_resolver(attr_name, resolved_type)
            )

        properties = interface_cls.get_graph_ql_properties()
        for field_name, field in fields.items():
            description = declared_field_description(generalManagerClass, field_name)
            if not description:
                source = properties.get(field_name) or input_fields.get(field_name)
                description = getattr(source, "schema_description", None)
                if isinstance(source, CalculationParameter):
                    description = (
                        description or "The parameter value used for this calculation."
                    )
                else:
                    description = description or getattr(source, "description", None)
            if isinstance(description, str):
                attach_description(field, description)

        capability_declarations = get_graphql_capabilities(generalManagerClass)
        if capability_declarations:
            capability_type = cls._get_or_create_capability_type(
                generalManagerClass,
                capability_declarations,
            )
            fields["capabilities"] = graphene.Field(
                capability_type,
                required=True,
                description="Capabilities available for this record to the current requester.",
            )

            def resolve_capabilities(
                manager_instance: GeneralManager,
                info: GraphQLResolveInfo,
            ) -> dict[str, GeneralManager]:
                del info
                if isinstance(manager_instance, GroupManager):
                    raise UnsupportedGroupedFieldError.capabilities()
                return {"instance": manager_instance}

            fields["resolve_capabilities"] = resolve_capabilities

        if generalManagerClass.__dict__.get("graphql_publish_docstring") is True:
            fields["__doc__"] = generalManagerClass.__doc__
        graphene_type = type(graphene_type_name, (graphene.ObjectType,), fields)
        if has_non_null_primary_key:
            cast(Any, graphene_type)._gm_has_non_null_primary_key = True
        cls.graphql_type_registry[generalManagerClass.__name__] = graphene_type
        cls.manager_registry[generalManagerClass.__name__] = generalManagerClass
        cls._add_queries_to_schema(graphene_type, generalManagerClass)
        cls._add_subscription_field(graphene_type, generalManagerClass)
        exposed_fields = sorted(
            name for name in fields.keys() if not name.startswith(("resolve_", "__"))
        )
        logger.debug(
            "registered graphql interface",
            context={
                "manager": generalManagerClass.__name__,
                "fields": exposed_fields,
            },
        )

    @classmethod
    def _get_or_create_capability_type(
        cls,
        generalManagerClass: type[GeneralManager],
        declarations: tuple[GraphQLPermissionCapability, ...],
    ) -> type[graphene.ObjectType]:
        """Build or return the generated GraphQL capabilities type for a manager."""
        type_name = f"{generalManagerClass.__name__}Capabilities"
        if type_name in cls.graphql_capability_type_registry:
            return cls.graphql_capability_type_registry[type_name]

        fields: GraphQLFieldMap = {}
        for declaration in declarations:
            fields[declaration.name] = graphene.Boolean(
                required=True,
                description=declaration.description,
            )

            def resolver(
                parent: dict[str, GeneralManager],
                info: GraphQLResolveInfo,
                *,
                capability: GraphQLPermissionCapability = declaration,
            ) -> bool:
                return get_capability_context(info).evaluate(
                    capability,
                    parent["instance"],
                )

            fields[f"resolve_{declaration.name}"] = resolver

        capability_type = type(type_name, (graphene.ObjectType,), fields)
        cls.graphql_capability_type_registry[type_name] = capability_type
        return capability_type

    @classmethod
    def register_current_user_capabilities(cls) -> None:
        """
        Register the optional provider-backed ``me`` GraphQL field.

        The field is added only when `GRAPHQL_GLOBAL_CAPABILITIES_PROVIDER`
        resolves to a provider class. Provider `graphql_fields` entries may be
        concrete Graphene fields or Python types that map through the base
        GraphQL scalar mapper. For each field, a provider method named
        `resolve_<field>` is called when present; otherwise the attribute is read
        from the current request user. Provider `graphql_capabilities` entries
        that are not `GraphQLPermissionCapability` instances are ignored.
        """
        provider = cls._get_current_user_capability_provider()
        if provider is None:
            return

        me_fields: GraphQLFieldMap = {}
        configured_fields = getattr(provider, "graphql_fields", {}) or {}
        for field_name, field_type in configured_fields.items():
            if isinstance(field_type, graphene.Field):
                me_fields[field_name] = field_type
            else:
                me_fields[field_name] = cls._map_field_to_graphene_base_type(
                    cast(type, field_type)
                )()

            def field_resolver(
                user: object,
                info: GraphQLResolveInfo,
                *,
                provider_instance: object = provider,
                configured_name: str = field_name,
            ) -> object:
                resolver = getattr(
                    provider_instance,
                    f"resolve_{configured_name}",
                    None,
                )
                if callable(resolver):
                    return resolver(user, info)
                return getattr(user, configured_name)

            me_fields[f"resolve_{field_name}"] = field_resolver

        declarations = tuple(
            declaration
            for declaration in (getattr(provider, "graphql_capabilities", ()) or ())
            if isinstance(declaration, GraphQLPermissionCapability)
        )
        if declarations:
            capability_type = cls._get_or_create_current_user_capability_type(
                declarations
            )
            me_fields["capabilities"] = graphene.Field(capability_type, required=True)

            def resolve_capabilities(
                user: object, info: GraphQLResolveInfo
            ) -> GraphQLFieldMap:
                del info
                return {"instance": user}

            me_fields["resolve_capabilities"] = resolve_capabilities

        me_type = type("Me", (graphene.ObjectType,), me_fields)
        cls._query_fields["me"] = graphene.Field(me_type)

        def resolve_me(_root: object, info: GraphQLResolveInfo) -> object:
            return getattr(info.context, "user", None)

        cls._query_fields["resolve_me"] = resolve_me

    @classmethod
    def _get_or_create_current_user_capability_type(
        cls,
        declarations: tuple[GraphQLPermissionCapability, ...],
    ) -> type[graphene.ObjectType]:
        type_name = "MeCapabilities"
        if type_name in cls.graphql_capability_type_registry:
            return cls.graphql_capability_type_registry[type_name]

        fields: GraphQLFieldMap = {}
        for declaration in declarations:
            fields[declaration.name] = graphene.Boolean(
                required=True,
                description=declaration.description,
            )

            def resolver(
                parent: GraphQLFieldMap,
                info: GraphQLResolveInfo,
                *,
                capability: GraphQLPermissionCapability = declaration,
            ) -> bool:
                return get_capability_context(info).evaluate(
                    capability,
                    parent["instance"],
                )

            fields[f"resolve_{declaration.name}"] = resolver

        capability_type = type(type_name, (graphene.ObjectType,), fields)
        cls.graphql_capability_type_registry[type_name] = capability_type
        return capability_type

    @staticmethod
    def _get_current_user_capability_provider() -> object | None:
        provider_path = get_setting("GRAPHQL_GLOBAL_CAPABILITIES_PROVIDER")
        if not provider_path:
            return None
        provider_factory = cast(Callable[[], object], import_string(str(provider_path)))
        return provider_factory()

    @staticmethod
    def _ordering_types(
        generalManagerClass: type[GeneralManager],
        *,
        scope: str,
    ) -> OrderingTypes | None:
        """Build typed ordering inputs for one generated GraphQL scope."""
        return create_ordering_types(
            generalManagerClass,
            scope=scope,
            field_paths=sortable_field_paths(
                generalManagerClass,
                GraphQL.manager_registry,
            ),
        )

    @classmethod
    def register_search_query(cls) -> None:
        """Register the global search field. See ``graphql_search.register_search_query``."""
        cls._search_union, cls._search_result_type = _register_search_query_fn(
            cls._query_fields,
            cls.manager_registry,
            cls.graphql_type_registry,
            cls._search_union,
            cls._search_result_type,
        )

    @classmethod
    def _create_search_union(
        cls, type_map: dict[str, type[GeneralManager]]
    ) -> type[graphene.Union] | None:
        """Build the search union type. See ``graphql_search.create_search_union``."""
        if cls._search_union is not None:
            return cls._search_union
        result = _create_search_union_fn(type_map, cls.graphql_type_registry)
        if result is not None:
            cls._search_union = result
        return result

    @classmethod
    def _create_search_result_type(
        cls, union_type: type[graphene.Union]
    ) -> type[graphene.ObjectType]:
        """Build the search result type. See ``graphql_search.create_search_result_type``."""
        if cls._search_result_type is not None:
            return cls._search_result_type
        result = _create_search_result_type_fn(union_type)
        cls._search_result_type = result
        return result

    @classmethod
    def _parse_search_filters(
        cls,
        filters: GraphQLSearchFilterInput,
    ) -> GraphQLFilterMapping:
        """Normalise search filters. See ``graphql_search.parse_search_filters``."""
        return _parse_search_filters_fn(filters)

    @staticmethod
    def _merge_permission_filters(
        filters: GraphQLFilterMapping | None,
        permission_filters: list["PermissionConstraint"],
    ) -> list[GraphQLFilterMapping] | GraphQLFilterMapping | None:
        """Merge permission filters. See ``graphql_search.merge_permission_filters``."""
        return _merge_permission_filters_fn(filters, permission_filters)

    @staticmethod
    def _matches_filters(
        instance: GeneralManager,
        filters: GraphQLFilterMapping,
        *,
        empty_is_match: bool = True,
    ) -> bool:
        """Check filter conditions on *instance*. See ``graphql_search.matches_filters``."""
        return _matches_filters_fn(instance, filters, empty_is_match=empty_is_match)

    @classmethod
    def _passes_permission_filters(
        cls, instance: GeneralManager, info: GraphQLResolveInfo
    ) -> bool:
        """Check read permission for *instance*. See ``graphql_search.passes_permission_filters``."""
        return _passes_permission_filters_fn(instance, info)

    @staticmethod
    def _get_filter_options(
        attribute_type: type, attribute_name: str
    ) -> Generator[
        tuple[
            str,
            type[graphene.ObjectType]
            | graphene.Scalar
            | MeasurementScalar
            | graphene.List
            | None,
        ],
        None,
        None,
    ]:
        """Yield filter variants for *attribute_type*. See ``graphql_search.get_filter_options``."""
        return _get_filter_options_fn(
            attribute_type,
            attribute_name,
            GraphQL._map_field_to_graphene_filter_input,
        )

    @staticmethod
    def _create_filter_options(
        field_type: type[GeneralManager],
    ) -> type[graphene.InputObjectType] | None:
        """Build filter InputObjectType for *field_type*. See ``graphql_search.create_filter_options``."""
        raw_relation_depth = get_setting("GRAPHQL_FILTER_RELATION_DEPTH", 1)
        relation_depth = int(cast(IntCoercible, raw_relation_depth) or 0)
        return _create_filter_options_fn(
            field_type,
            GraphQL.graphql_filter_type_registry,
            GraphQL._map_field_to_graphene_filter_input,
            relation_depth=relation_depth,
        )

    @staticmethod
    def _map_field_to_graphene_filter_input(
        field_type: type,
        field_name: str,
        field_info: Mapping[str, object] | None = None,
    ) -> object:
        """Map file metadata to legacy string filters and delegate other fields."""
        orm_field_kind = field_info.get("orm_field_kind") if field_info else None
        if orm_field_kind in {"file", "image"}:
            return graphene.String()
        return GraphQL._map_field_to_graphene_read(
            field_type,
            field_name,
            field_info,
        )

    @staticmethod
    def _map_field_to_graphene_read(
        field_type: object,
        field_name: str,
        field_info: Mapping[str, object] | None = None,
    ) -> object:
        """
        Map a field type and name to the appropriate Graphene field for reads.

        `Measurement` types map to the `MeasurementType` object wrapper with a
        `target_unit` argument. `GeneralManager` relations map to a single
        Graphene field, while relation fields whose name ends with `_list` map to
        a paginated list field with typed `order_by`, `page`, and `page_size`,
        plus generated relation filter/exclude inputs when available. Explicit
        sibling ``*_groups`` fields provide grouped results. Other types map through the scalar base
        mapper and may use `field_info["graphql_scalar"]` for supported scalar
        overrides such as `"bigint"`. Scalar attributes marked ``is_identifier``
        map to ``ID`` without altering their Python metadata type.

        Parameters:
            field_type (type): Python type declared on the interface.
            field_name (str): Attribute name being exposed.
            field_info (Mapping[str, object] | None): Optional attribute metadata
                from ``Interface.get_attribute_types()`` used to influence the
                GraphQL mapping, for example by selecting a custom scalar via
                keys such as ``graphql_scalar``. When omitted, the default
                scalar inference for ``field_type`` is used.

        Returns:
            object: Graphene field or type configured for the attribute.
        """
        if field_info and field_info.get("is_collection_input") is True:
            element = get_args(field_type)[0]
            manager_element = resolve_general_manager_type(
                element, GraphQL.manager_registry
            )
            if manager_element is not None:
                return graphene.List(
                    graphene.NonNull(
                        lambda: GraphQL.graphql_type_registry[manager_element.__name__]
                    )
                )
            scalar = (
                MeasurementType
                if safe_issubclass(element, Measurement)
                else GraphQL._map_field_to_graphene_base_type(element)
            )
            return graphene.List(graphene.NonNull(scalar))

        manager_type = resolve_general_manager_type(
            field_type,
            GraphQL.manager_registry,
        )
        if manager_type is not None:
            field_type = manager_type

        if safe_issubclass(field_type, Measurement):
            return graphene.Field(
                MeasurementType,
                target_unit=graphene.String(description=UNIT_ARGUMENT_DESCRIPTION),
            )
        elif safe_issubclass(field_type, GeneralManager):
            if field_name.endswith("_list"):
                attributes = GraphQL._list_arguments(
                    field_type, include_inactive=False, scope="Relation"
                )
                # Share the root page for this item type, rather than aliasing
                # a reference manager XType with the root page of manager X.
                page_type = GraphQL._get_or_create_page_type(
                    field_type.__name__ + "TypePage",
                    lambda: GraphQL.graphql_type_registry[field_type.__name__],
                )
                return graphene.Field(page_type, **attributes)

            return graphene.Field(
                lambda: GraphQL.graphql_type_registry[field_type.__name__]
            )
        else:
            orm_field_kind = field_info.get("orm_field_kind") if field_info else None
            if orm_field_kind == "file":
                return graphene.Field(StoredFile)
            if orm_field_kind == "image":
                return graphene.Field(StoredImage)
            if field_info and field_info.get("is_identifier"):
                return graphene.ID()
            scalar_type = cast(type, field_type)
            return GraphQL._map_field_to_graphene_base_type(
                scalar_type,
                field_info,
            )()

    @staticmethod
    def _map_field_to_graphene_base_type(
        field_type: type,
        field_info: Mapping[str, object] | None = None,
    ) -> GrapheneBaseTypeClass:
        """Thin wrapper - see :func:`general_manager.api.graphql_errors.map_field_to_graphene_base_type`."""
        graphql_scalar = (
            cast(str | None, field_info.get("graphql_scalar")) if field_info else None
        )
        return _map_field_to_graphene_base_type_fn(field_type, graphql_scalar)

    @staticmethod
    def _parse_input(input_val: GraphQLFilterInput) -> GraphQLFilterMapping:
        """Normalise a filter/exclude input into a plain dict. See ``graphql_resolvers.parse_input``."""
        return _parse_input_fn(input_val)

    @staticmethod
    def _normalize_filter_input(
        field_type: type[GeneralManager],
        filter_input: GraphQLFilterMapping,
    ) -> dict[str, GraphQLFilterMapping]:
        """Flatten nested relation filters. See ``graphql_search.normalize_filter_input``."""
        return _normalize_filter_input_fn(field_type, filter_input)

    @staticmethod
    def _apply_query_parameters(
        queryset: Bucket[GeneralManager],
        filter_input: GraphQLFilterInput,
        exclude_input: GraphQLFilterInput,
        order_by: object,
        filter_normalizer: GraphQLFilterNormalizer | None = None,
    ) -> Bucket[GeneralManager]:
        """Apply filter/exclude/sort to *queryset*. See ``graphql_resolvers.apply_query_parameters``."""
        return _apply_query_parameters_fn(
            queryset,
            filter_input,
            exclude_input,
            order_by,
            filter_normalizer=filter_normalizer,
        )

    @staticmethod
    def _apply_permission_filters(
        queryset: Bucket[GeneralManagerT],
        general_manager_class: type[GeneralManagerT],
        info: GraphQLResolveInfo,
    ) -> Bucket[GeneralManagerT]:
        """Apply permission filters to *queryset*. See ``graphql_resolvers.apply_permission_filters``."""
        return _apply_permission_filters_fn(queryset, general_manager_class, info)

    @staticmethod
    def _check_read_permission(
        instance: GeneralManager, info: GraphQLResolveInfo, field_name: str
    ) -> bool:
        """Check read permission for *field_name*. See ``graphql_resolvers.check_read_permission``."""
        return _check_read_permission_fn(instance, info, field_name)

    @staticmethod
    def _resolve_with_read_permission(
        instance: GeneralManager,
        info: GraphQLResolveInfo,
        field_name: str,
        value_factory: Callable[[], object],
        *,
        group_value_factory: Callable[[GroupManager[GeneralManager]], object]
        | None = None,
    ) -> object:
        return _resolve_with_read_permission_fn(
            instance,
            info,
            field_name,
            value_factory,
            group_value_factory=group_value_factory,
        )

    @staticmethod
    def _create_list_resolver(
        base_getter: GraphQLListGetter,
        fallback_manager_class: type[GeneralManager],
    ) -> GraphQLResolver:
        """Build a list-field resolver. See ``graphql_resolvers.create_list_resolver``."""
        return _create_list_resolver_fn(
            base_getter,
            fallback_manager_class,
            _normalize_filter_input_fn,
        )

    @staticmethod
    def _relation_list_base_getter(
        field_name: str,
        relation_manager_type: type[GeneralManager],
    ) -> GraphQLListGetter:
        """Build a relation source getter without any global fallback."""

        def getter(
            instance: object,
            _include_inactive: bool,
        ) -> Bucket[GeneralManager]:
            if isinstance(instance, GroupManager):
                return GraphQL._grouped_relation_bucket(
                    instance,
                    field_name,
                    relation_manager_type,
                )
            value = getattr(instance, field_name)
            return GraphQL._as_relation_bucket(value, relation_manager_type)

        return getter

    @staticmethod
    def _is_bucket_collection_field(
        annotation: object,
        field_info: Mapping[str, object] | None = None,
    ) -> bool:
        """Recognise bucket collections without turning plain typed lists into pages."""
        if field_info and field_info.get("relation_kind") == "collection":
            return True
        while get_origin(annotation) in {Union, UnionType}:
            members = [
                member for member in get_args(annotation) if member is not type(None)
            ]
            if len(members) != 1:
                return False
            annotation = members[0]
        return safe_issubclass(get_origin(annotation), Bucket)

    @classmethod
    def _create_relation_list_resolver(
        cls,
        field_name: str,
        relation_manager_type: type[GeneralManager],
    ) -> GraphQLResolver:
        """Create an ordinary relation page resolver scoped to its parent."""
        resolver = _create_list_resolver_fn(
            cls._relation_list_base_getter(field_name, relation_manager_type),
            relation_manager_type,
            _normalize_filter_input_fn,
        )

        def relation_resolver(
            manager_instance: GeneralManager,
            info: GraphQLResolveInfo,
            **kwargs: object,
        ) -> object:
            # Guard the owning relation before its bucket getter runs; the
            # nested list resolver still applies per-related-row permissions.
            return cls._resolve_with_read_permission(
                manager_instance,
                info,
                field_name,
                lambda: resolver(manager_instance, info, **kwargs),
                group_value_factory=lambda group: resolver(group, info, **kwargs),
            )

        return relation_resolver

    @staticmethod
    def _as_relation_bucket(
        value: object,
        relation_manager_type: type[GeneralManager],
    ) -> Bucket[GeneralManager]:
        """Return a fixed relation source instead of falling back to all rows."""
        ensure = getattr(value, "_ensure_as_of_compatible", None)
        if callable(ensure):
            ensure()
        if isinstance(value, Bucket):
            return cast(Bucket[GeneralManager], value)
        if isinstance(value, relation_manager_type):
            return MaterializedBucket(relation_manager_type, (value,))
        return MaterializedBucket(relation_manager_type, ())

    @staticmethod
    def _grouped_relation_bucket(
        group: GroupManager[GeneralManager],
        field_name: str,
        relation_manager_type: type[GeneralManager],
    ) -> Bucket[GeneralManager]:
        """Collect distinct original relation records from a grouped parent."""
        ensure_group = getattr(group, "_ensure_as_of_compatible", None)
        if callable(ensure_group):
            ensure_group()
        values: list[GeneralManager] = []
        seen: set[object] = set()
        for member in group.members:
            ensure_member = getattr(member, "_ensure_as_of_compatible", None)
            if callable(ensure_member):
                ensure_member()
            value = getattr(member, field_name)
            ensure_value = getattr(value, "_ensure_as_of_compatible", None)
            if callable(ensure_value):
                ensure_value()
            if isinstance(value, RequestBucket) and not value.response_is_complete:
                message = (
                    "Request source cannot aggregate a grouped relation from an "
                    "incomplete response."
                )
                raise GraphQLError(message)
            candidates: Iterable[object]
            if isinstance(value, Bucket):
                candidates = value
            elif value is None:
                candidates = ()
            else:
                candidates = (value,)
            for candidate in candidates:
                if not isinstance(candidate, relation_manager_type):
                    continue
                identity = (
                    candidate.__class__,
                    freeze_bucket_index_value(candidate.identification),
                )
                if identity not in seen:
                    seen.add(identity)
                    values.append(candidate)
        return MaterializedBucket(relation_manager_type, values)

    @classmethod
    def _add_relation_group_field(
        cls,
        fields: GraphQLFieldMap,
        field_name: str,
        relation_manager_type: type[GeneralManager],
        *,
        source_field_name: str | None = None,
        lazy_page: bool = False,
    ) -> None:
        """Add the dedicated group page beside an ordinary bucket collection."""
        if not _eligible_group_key_fields_fn(relation_manager_type):
            return
        group_field_name = f"{field_name.removesuffix('_list')}_groups"
        if group_field_name in fields:
            message = (
                f"Relation group field '{group_field_name}' collides with an "
                "existing GraphQL field."
            )
            raise ValueError(message)
        page_type: object
        if lazy_page:

            def group_page_factory() -> type[graphene.ObjectType]:
                return cls._get_or_create_group_page_type(relation_manager_type)

            page_type = group_page_factory
        else:
            page_type = cls._get_or_create_group_page_type(relation_manager_type)
        fields[group_field_name] = graphene.Field(
            page_type,
            **cls._group_list_arguments(relation_manager_type, scope="RelationGroups"),
        )
        resolver = _create_group_resolver_fn(
            cls._relation_list_base_getter(
                source_field_name or field_name, relation_manager_type
            ),
            relation_manager_type,
            filter_normalizer=_normalize_filter_input_fn,
        )

        def group_resolver(
            manager_instance: GeneralManager,
            info: GraphQLResolveInfo,
            **kwargs: object,
        ) -> object:
            return cls._resolve_with_read_permission(
                manager_instance,
                info,
                source_field_name or field_name,
                lambda: resolver(manager_instance, info, **kwargs),
                group_value_factory=lambda group: resolver(group, info, **kwargs),
            )

        fields[f"resolve_{group_field_name}"] = group_resolver

    @staticmethod
    def _apply_pagination(
        queryset: Bucket[GeneralManager] | GroupBucket[GeneralManager],
        page: int | None,
        page_size: int | None,
    ) -> Bucket[GeneralManager] | GroupBucket[GeneralManager]:
        """Paginate *queryset*. See ``graphql_resolvers.apply_pagination``."""
        return _apply_pagination_fn(queryset, page, page_size)

    @staticmethod
    def _apply_grouping(
        queryset: Bucket[GeneralManager], group_by: list[str] | None
    ) -> Bucket[GeneralManager] | GroupBucket[GeneralManager]:
        """Group *queryset*. See ``graphql_resolvers.apply_grouping``."""
        return _apply_grouping_fn(queryset, group_by)

    @staticmethod
    def _create_measurement_resolver(field_name: str) -> GraphQLResolver:
        """Build a Measurement-field resolver. See ``graphql_resolvers.create_measurement_resolver``."""
        return _create_measurement_resolver_fn(field_name)

    @staticmethod
    def _create_normal_resolver(field_name: str) -> GraphQLResolver:
        """Build a scalar-field resolver. See ``graphql_resolvers.create_normal_resolver``."""
        return _create_normal_resolver_fn(field_name)

    @classmethod
    def _create_resolver(cls, field_name: str, field_type: type) -> GraphQLResolver:
        """Dispatch to the appropriate resolver factory. See ``graphql_resolvers.create_resolver``."""
        return _create_resolver_fn(field_name, field_type, _normalize_filter_input_fn)

    @classmethod
    def _get_or_create_page_type(
        cls,
        page_type_name: str,
        item_type: type[graphene.ObjectType] | Callable[[], type[graphene.ObjectType]],
    ) -> type[graphene.ObjectType]:
        """
        Provide or retrieve a GraphQL ObjectType that represents a paginated page for the given item type.

        Creates and caches a GraphQL ObjectType with two fields:
        - `items`: a required list of the provided item type.
        - `pageInfo`: a required PageInfo object containing pagination metadata.

        Parameters:
            page_type_name (str): The name to use for the generated GraphQL ObjectType.
            item_type (type[graphene.ObjectType] | Callable[[], type[graphene.ObjectType]]):
                The Graphene ObjectType used for items, or a zero-argument callable that returns it (to support forward references).

        Returns:
            type[graphene.ObjectType]: A Graphene ObjectType with `items` and `pageInfo` fields.
        """
        if page_type_name not in cls._page_type_registry:
            cls._page_type_registry[page_type_name] = type(
                page_type_name,
                (graphene.ObjectType,),
                {
                    "items": graphene.List(
                        item_type,
                        required=True,
                        description="Records on the current page.",
                    ),
                    "pageInfo": graphene.Field(
                        PageInfo,
                        required=True,
                        description="Pagination information for these records.",
                    ),
                },
            )
        return cls._page_type_registry[page_type_name]

    @classmethod
    def _get_or_create_group_page_type(
        cls, general_manager_class: type[GeneralManager]
    ) -> type[graphene.ObjectType]:
        """Return the page wrapper whose items are the flat grouped type."""
        name = general_manager_class.__name__
        cached = cls._group_page_type_registry.get(name)
        if cached is not None:
            return cached
        page_type = type(
            f"{name}GroupPage",
            (graphene.ObjectType,),
            {
                "items": graphene.List(
                    lambda: cls._get_or_create_group_type(general_manager_class),
                    required=True,
                    description="Groups on the current page.",
                ),
                "pageInfo": graphene.Field(
                    PageInfo,
                    required=True,
                    description="Pagination information for these groups.",
                ),
            },
        )
        cast(Any, page_type)._general_manager_group_owner = general_manager_class
        cls._group_page_type_registry[name] = page_type
        return page_type

    @classmethod
    def _get_or_create_group_type(
        cls, general_manager_class: type[GeneralManager]
    ) -> type[graphene.ObjectType]:
        """Create the recursive flat aggregate output for one manager class."""
        name = general_manager_class.__name__
        cached = cls._group_type_registry.get(name)
        if cached is not None:
            return cached

        fields: GraphQLFieldMap = {}
        reserved_relation_names = set(
            general_manager_class.Interface.get_attribute_types()
        ) | set(general_manager_class.Interface.get_graph_ql_properties())
        for (
            field_name,
            field_info,
        ) in general_manager_class.Interface.get_attribute_types().items():
            if field_name in fields:
                message = (
                    f"Grouped output field '{field_name}' collides with a "
                    "generated relation field."
                )
                raise ValueError(message)
            field_type = field_info["type"]
            if field_info.get("orm_field_kind") in {"file", "image"}:
                fields[field_name] = cls._map_field_to_graphene_read(
                    field_type, field_name, field_info
                )

                def resolve_group_file(
                    _group: GroupManager[GeneralManager], _info: GraphQLResolveInfo
                ) -> object:
                    raise UnsupportedGroupedFieldError.file_fields()

                fields[f"resolve_{field_name}"] = resolve_group_file
                continue
            related = resolve_general_manager_type(field_type, cls.manager_registry)
            if related is not None and cls._is_bucket_collection_field(
                field_type, field_info
            ):
                fields[field_name] = cls._map_field_to_graphene_read(
                    related, field_name, field_info
                )
                fields[f"resolve_{field_name}"] = cls._create_relation_list_resolver(
                    field_name, related
                )
                cls._add_relation_group_field(fields, field_name, related)
                continue
            if related is not None:
                cls._add_grouped_singular_relation_fields(
                    fields,
                    field_name,
                    related,
                    reserved_relation_names=reserved_relation_names,
                )
                continue
            fields[field_name] = cls._map_field_to_graphene_read(
                related or field_type, field_name, field_info
            )
            fields[f"resolve_{field_name}"] = cls._create_resolver(
                field_name, related or field_type
            )

        # GraphQLProperty values use the same projection resolver as interface
        # attributes. Plain typed lists remain plain GraphQL lists, so they do
        # not acquire list controls or a grouping sibling.
        output_classes = {
            output_class.__name__: output_class
            for output_class in get_registered_graphql_types()
        }
        for (
            field_name,
            property_value,
        ) in general_manager_class.Interface.get_graph_ql_properties().items():
            if field_name in fields:
                continue
            raw_hint = property_value.graphql_type_hint
            ordinary_field = cls.graphql_type_registry[
                general_manager_class.__name__
            ]._meta.fields.get(field_name)
            relation = resolve_general_manager_type(raw_hint, cls.manager_registry)
            if relation is None:
                raw_annotations = getattr(
                    getattr(property_value, "_raw_fget", None), "__annotations__", {}
                )
                relation = resolve_general_manager_type(
                    raw_annotations.get("return"), cls.manager_registry
                )
            raw_origin = get_origin(raw_hint)
            if (
                field_name.endswith("_list")
                and relation is not None
                and cls._is_bucket_collection_field(raw_hint)
            ):
                fields[field_name] = deepcopy(ordinary_field)
                fields[f"resolve_{field_name}"] = cls._create_relation_list_resolver(
                    field_name, relation
                )
                cls._add_relation_group_field(fields, field_name, relation)
                continue
            if relation is not None:
                cls._add_grouped_singular_relation_fields(
                    fields,
                    field_name,
                    relation,
                    reserved_relation_names=reserved_relation_names,
                )
                continue
            if _contains_measurement(raw_hint):
                mapped = map_graphql_output_annotation(
                    raw_hint,
                    owner_name=general_manager_class.__name__,
                    field_name=field_name,
                    manager_registry=cls.manager_registry,
                    manager_type_registry=cls.graphql_type_registry,
                    output_class_registry=output_classes,
                    output_type_registry=cls.graphql_output_type_registry,
                    measurement_type=MeasurementType,
                    scalar_mapper=cls._map_field_to_graphene_base_type,
                )
                mapped_field = cast(graphene.Field, mapped.field)
                mapped_type = mapped_field.type
                if isinstance(mapped_type, graphene.NonNull):
                    mapped_type = mapped_type.of_type
                fields[field_name] = (
                    deepcopy(ordinary_field)
                    if ordinary_field is not None
                    else graphene.Field(mapped_type, target_unit=graphene.String())
                )
                fields[f"resolve_{field_name}"] = cls._create_resolver(
                    field_name, cast(type, mapped.resolver_type)
                )
                continue
            if _contains_graphql_output_type(raw_hint, output_classes):
                mapped = map_graphql_output_annotation(
                    raw_hint,
                    owner_name=general_manager_class.__name__,
                    field_name=field_name,
                    manager_registry=cls.manager_registry,
                    manager_type_registry=cls.graphql_type_registry,
                    output_class_registry=output_classes,
                    output_type_registry=cls.graphql_output_type_registry,
                    measurement_type=MeasurementType,
                    scalar_mapper=cls._map_field_to_graphene_base_type,
                )
                fields[field_name] = (
                    deepcopy(ordinary_field)
                    if ordinary_field is not None
                    else mapped.field
                )
                fields[f"resolve_{field_name}"] = cls._create_resolver(
                    field_name, cast(type, mapped.resolver_type)
                )
                continue
            if raw_origin in {list, tuple, set}:
                arguments = get_args(raw_hint)
                element = arguments[0] if arguments else str
                element_manager = resolve_general_manager_type(
                    element, cls.manager_registry
                )
                if element_manager is not None:
                    fields[field_name] = (
                        deepcopy(ordinary_field)
                        if ordinary_field is not None
                        else graphene.List(
                            lambda item=element_manager: cls.graphql_type_registry[
                                item.__name__
                            ]
                        )
                    )
                else:
                    fields[field_name] = (
                        deepcopy(ordinary_field)
                        if ordinary_field is not None
                        else graphene.List(
                            cls._map_field_to_graphene_base_type(cast(type, element))
                        )
                    )
                fields[f"resolve_{field_name}"] = cls._create_normal_resolver(
                    field_name
                )
                continue
            fields[field_name] = (
                deepcopy(ordinary_field)
                if ordinary_field is not None
                else cls._map_field_to_graphene_read(raw_hint, field_name)
            )
            fields[f"resolve_{field_name}"] = cls._create_resolver(
                field_name, cast(type, raw_hint)
            )

        ordinary_fields = cls.graphql_type_registry[name]._meta.fields
        attrs = general_manager_class.Interface.get_attribute_types()
        props = general_manager_class.Interface.get_graph_ql_properties()
        from general_manager.manager.group_manager import group_sum_value_type

        for field_name, field in fields.items():
            if field_name.startswith("resolve_"):
                continue
            if (
                field_name.endswith("_groups")
                and field_name not in attrs
                and field_name not in props
            ):
                summary = (
                    "Grouped results from related records represented by this group."
                )
            elif (
                field_name.endswith("_list")
                and field_name not in attrs
                and field_name not in props
            ):
                summary = "Page of related records represented by this group."
            else:
                attribute = attrs.get(field_name)
                prop = props.get(field_name)
                annotation = (
                    attribute.get("type")
                    if attribute is not None
                    else getattr(prop, "graphql_type_hint", None)
                )
                value_type = group_sum_value_type(annotation)
                if attribute and attribute.get("orm_field_kind") in {"file", "image"}:
                    summary = (
                        "Selecting file content or metadata on a group is unsupported."
                    )
                elif field_name == "id":
                    summary = "The record ID when used as a group key; otherwise null."
                elif (
                    relation_id_alias_field(general_manager_class, field_name)
                    is not None
                ):
                    summary = (
                        "The grouping key when selected, otherwise the common non-null "
                        "related ID or null if absent or inconsistent."
                    )
                elif safe_issubclass(value_type, (GeneralManager, Bucket)):
                    summary = "Related records represented by the group, with identical records combined."
                elif safe_issubclass(value_type, bool):
                    summary = "The key value when grouped by this field; otherwise true if any member has a true value."
                elif safe_issubclass(value_type, (int, float, Decimal, Measurement)):
                    summary = "The key value when grouped by this field; otherwise the sum of non-null values."
                elif safe_issubclass(value_type, (date, datetime, time)):
                    summary = "The key value when grouped by this field; otherwise the latest non-null value."
                elif safe_issubclass(value_type, str):
                    summary = "The key value when grouped by this field; otherwise distinct non-null values joined by commas."
                elif safe_issubclass(value_type, list):
                    summary = "List values concatenated across members of the group."
                elif safe_issubclass(value_type, dict):
                    summary = "Entries from group members merged, with later values replacing earlier values for the same key."
                else:
                    summary = "The grouping key when selected; no group aggregate is defined for this value type."
            description = getattr(ordinary_fields.get(field_name), "description", None)
            attach_description(
                field,
                f"{description.rstrip()} {summary}"
                if isinstance(description, str)
                else summary,
            )

        group_type = type(f"{name}GroupType", (graphene.ObjectType,), fields)
        cast(Any, group_type)._general_manager_group_owner = general_manager_class
        cls._group_type_registry[name] = group_type
        return group_type

    @classmethod
    def _add_grouped_singular_relation_fields(
        cls,
        fields: GraphQLFieldMap,
        field_name: str,
        relation_manager_type: type[GeneralManager],
        *,
        reserved_relation_names: set[str],
    ) -> None:
        """Represent a grouped direct relation as scoped list and groups pages."""
        list_name = f"{field_name}_list"
        group_field_name = f"{list_name.removesuffix('_list')}_groups"
        if (
            list_name in fields
            or list_name in reserved_relation_names
            or group_field_name in fields
            or group_field_name in reserved_relation_names
        ):
            list_name = f"{field_name}_relation_list"
            group_field_name = f"{field_name}_relation_groups"
        if (
            list_name in fields
            or list_name in reserved_relation_names
            or group_field_name in fields
            or group_field_name in reserved_relation_names
        ):
            message = (
                f"Grouped relation field '{field_name}' collides with generated "
                "list fields."
            )
            raise ValueError(message)
        fields[list_name] = cls._map_field_to_graphene_read(
            relation_manager_type, list_name
        )
        fields[f"resolve_{list_name}"] = cls._create_relation_list_resolver(
            field_name, relation_manager_type
        )
        cls._add_relation_group_field(
            fields,
            list_name,
            relation_manager_type,
            source_field_name=field_name,
            lazy_page=True,
        )

    @staticmethod
    def _calculation_parameter_arguments(
        manager_class: type[GeneralManager],
    ) -> GraphQLFieldMap:
        """Expose typed list-time arguments separately from result filters."""
        interface = getattr(manager_class, "Interface", None)
        parameters = getattr(interface, "parameter_fields", {})
        if not parameters:
            return {}
        parameter_input = type(
            f"{manager_class.__name__}Parameters",
            (graphene.InputObjectType,),
            {
                name: graphene.InputField(
                    GraphQL._map_field_to_graphene_base_type(field.type),
                    required=field.required,
                    description=field.description,
                )
                for name, field in parameters.items()
            },
        )
        register_parameter_input(parameter_input, manager_class, parameters)
        return {
            "parameters": graphene.Argument(
                parameter_input,
                required=any(p.required for p in parameters.values()),
                description="Values supplied to each selected calculation, not record filters.",
            )
        }

    @classmethod
    def _list_arguments(
        cls,
        general_manager_class: type[GeneralManager],
        *,
        include_inactive: bool,
        scope: str,
        include_ordering: bool = True,
    ) -> GraphQLFieldMap:
        """Build pagination, filtering, and ordering controls for a list field."""
        arguments: GraphQLFieldMap = {
            "page": graphene.Int(description="Page number to return, starting at 1."),
            "page_size": graphene.Int(
                description="Maximum number of records on this page."
            ),
        }
        arguments.update(cls._calculation_parameter_arguments(general_manager_class))
        filter_options = cls._create_filter_options(general_manager_class)
        if filter_options:
            arguments["filter"] = graphene.Argument(
                filter_options, description="Keep records that match these predicates."
            )
            arguments["exclude"] = graphene.Argument(
                filter_options, description="Omit records that match these predicates."
            )
        if include_ordering:
            ordering_types = cls._ordering_types(general_manager_class, scope=scope)
            if ordering_types:
                arguments["order_by"] = graphene.Argument(
                    graphene.List(graphene.NonNull(ordering_types.input_type)),
                    description="Sort records in the order of the supplied sort keys.",
                )
        if include_inactive:
            arguments["include_inactive"] = graphene.Boolean(
                description="Include inactive records when permitted."
            )
        return arguments

    @classmethod
    def _group_list_arguments(
        cls,
        general_manager_class: type[GeneralManager],
        *,
        include_inactive: bool = False,
        scope: str,
    ) -> GraphQLFieldMap:
        """Build controls for a dedicated group page and aggregate ordering."""
        arguments = cls._list_arguments(
            general_manager_class,
            include_inactive=include_inactive,
            scope=scope,
            include_ordering=False,
        )
        ordering_types = cls._group_ordering_types(general_manager_class, scope=scope)
        if ordering_types is None:
            arguments.pop("order_by", None)
        else:
            arguments["order_by"] = graphene.Argument(
                graphene.List(graphene.NonNull(ordering_types.input_type)),
                description="Sort groups by the supplied group or aggregate fields.",
            )
        arguments["group_by"] = graphene.Argument(
            graphene.List(graphene.NonNull(graphene.String)),
            required=True,
            description="Field paths used as grouping keys.",
        )
        return arguments

    @staticmethod
    def _group_ordering_types(
        general_manager_class: type[GeneralManager], *, scope: str
    ) -> OrderingTypes | None:
        return create_ordering_types(
            general_manager_class,
            scope=scope,
            field_paths=_group_sortable_field_paths_fn(
                general_manager_class, GraphQL.manager_registry
            ),
        )

    @classmethod
    def _build_identification_arguments(
        cls, generalManagerClass: type[GeneralManager]
    ) -> GraphQLFieldMap:
        """
        Build the GraphQL arguments required to uniquely identify an instance of the given manager class.

        ORM constructor identifiers and explicit scalar identity metadata use
        ``ID``. Manager references use ``<name>_id`` with ``ID`` or structured
        composite input types. Named business inputs retain their native scalars;
        nullability mirrors ``input_field.required``.

        Parameters:
            generalManagerClass: GeneralManager subclass whose Interface.input_fields are used to derive identification arguments.

        Returns:
            dict[str, object]: Mapping of argument name to a Graphene Argument suitable for identifying a single manager instance.
        """
        return build_identification_arguments(generalManagerClass)

    @classmethod
    def _add_queries_to_schema(
        cls,
        graphene_type: type[graphene.ObjectType],
        generalManagerClass: type[GeneralManager],
    ) -> None:
        """
        Registers list and detail GraphQL query fields for the given manager type into the class query registry.

        Parameters:
            graphene_type (type): The Graphene ObjectType that represents the manager's GraphQL type.
            generalManagerClass (type[GeneralManager]): The GeneralManager subclass to expose via queries.

        Raises:
            TypeError: If `generalManagerClass` is not a subclass of GeneralManager.
        """
        if not issubclass(generalManagerClass, GeneralManager):
            raise InvalidGeneralManagerClassError(generalManagerClass)

        if not hasattr(cls, "_query_fields"):
            cls._query_fields = {}

        # resolver and field for the list query
        manager_field_name = pascal_to_snake(generalManagerClass.__name__)
        list_field_name = f"{manager_field_name}_list"
        from general_manager.interface.capabilities.orm.support import (
            is_soft_delete_enabled,
        )
        from general_manager.interface.orm_interface import OrmInterfaceBase

        interface_cls = cast(
            type[OrmInterfaceBase[models.Model]],
            generalManagerClass.Interface,
        )
        supports_include_inactive = is_soft_delete_enabled(interface_cls)
        attributes = cls._list_arguments(
            generalManagerClass,
            include_inactive=supports_include_inactive,
            scope="",
        )

        page_type = cls._get_or_create_page_type(
            graphene_type.__name__ + "Page", graphene_type
        )
        list_field = graphene.Field(
            page_type,
            description=f"Page of {generalManagerClass.__name__} records matching the query and accessible to the requester.",
            **attributes,
        )

        def _all_items(
            _: object, include_inactive: bool
        ) -> Bucket[GeneralManager] | None:
            return (
                generalManagerClass.filter(include_inactive=True)
                if include_inactive
                else generalManagerClass.all()
            )

        from general_manager.api.graphql_resolvers import create_root_list_resolver

        list_resolver = create_root_list_resolver(
            generalManagerClass, resolver_factory=cls._create_list_resolver
        )
        cls._query_fields[list_field_name] = list_field
        cls._query_fields[f"resolve_{list_field_name}"] = list_resolver

        if _eligible_group_key_fields_fn(generalManagerClass):
            group_field_name = f"{manager_field_name}_groups"
            cls._query_fields[group_field_name] = graphene.Field(
                cls._get_or_create_group_page_type(generalManagerClass),
                description=f"Page of matching {generalManagerClass.__name__} records grouped by the selected keys.",
                **cls._group_list_arguments(
                    generalManagerClass,
                    include_inactive=supports_include_inactive,
                    scope="Groups",
                ),
            )
            cls._query_fields[f"resolve_{group_field_name}"] = (
                _create_group_resolver_fn(
                    _all_items,
                    generalManagerClass,
                    filter_normalizer=_normalize_filter_input_fn,
                )
            )

        # resolver and field for the single item query
        item_field_name = manager_field_name
        identification_fields = cls._build_identification_arguments(generalManagerClass)
        item_field = graphene.Field(
            graphene_type,
            description=f"One {generalManagerClass.__name__} record by its identifiers, or null when unavailable to the requester.",
            **identification_fields,
        )

        def resolver(
            self: GeneralManager, info: GraphQLResolveInfo, **identification: object
        ) -> GeneralManager | None:
            """
            Instantiate and authorize a manager before exposing its existence.

            Parameters:
                identification (dict): Mapping of identification argument names to values passed to the manager constructor.

            Returns:
                GeneralManager | None: The readable manager, or None for missing
                or unreadable targets.
            """
            try:
                instance = generalManagerClass(**identification)
            except (ObjectDoesNotExist, RequestNotFoundError):
                # Missing and unreadable targets share the same public response.
                return None
            try:
                readable = _can_read_instance_for_user_fn(instance, info.context.user)
            except RequestNotFoundError:
                return None
            except AttributeEvaluationError as error:
                # Request-backed fields hydrate lazily during the row gate.
                if isinstance(error.__cause__, RequestNotFoundError):
                    return None
                raise
            return instance if readable else None

        cls._query_fields[item_field_name] = item_field
        cls._query_fields[f"resolve_{item_field_name}"] = resolver

    @staticmethod
    def _normalize_graphql_name(name: str) -> str:
        """
        Convert a GraphQL selection name (potentially camelCase) to the corresponding Python attribute name.

        Parameters:
            name (str): GraphQL field name from a selection set.

        Returns:
            str: The snake_case representation matching the GraphQLProperty definition.
        """
        if "_" in name:
            return name
        snake = re.sub("(.)([A-Z][a-z]+)", r"\1_\2", name)
        snake = re.sub("([a-z0-9])([A-Z])", r"\1_\2", snake)
        return snake.lower()

    @staticmethod
    def _prime_graphql_properties(
        instance: GeneralManager, property_names: Iterable[str] | None = None
    ) -> None:
        """
        Compatibility wrapper for ``graphql_subscriptions.prime_graphql_properties(instance, property_names)``.

        Reads selected GraphQL properties on ``instance`` to trigger dependency
        tracking; unknown requested names are ignored and property exceptions
        propagate.
        """
        _prime_graphql_properties_fn(instance, property_names)

    @classmethod
    def _dependencies_from_tracker(
        cls, dependency_records: Iterable[Dependency]
    ) -> list[tuple[type[GeneralManager], GraphQLIdentification]]:
        """
        Compatibility wrapper for ``graphql_subscriptions.dependencies_from_tracker(dependency_records, manager_registry)``.

        Uses ``GraphQL.manager_registry`` and returns accepted
        ``(manager_class, identification)`` pairs from identification dependency
        records.
        """
        return _dependencies_from_tracker_fn(dependency_records, cls.manager_registry)

    @classmethod
    def _subscription_property_names(
        cls,
        info: GraphQLResolveInfo,
        manager_class: type[GeneralManager],
    ) -> set[str]:
        """
        Compatibility wrapper for ``graphql_subscriptions.subscription_property_names(info, manager_class, normalize_graphql_name)``.

        Uses ``GraphQL._normalize_graphql_name`` and returns selected
        GraphQLProperty names under the subscription payload's ``item`` field.
        """
        return _subscription_property_names_fn(
            info, manager_class, cls._normalize_graphql_name
        )

    @classmethod
    def _resolve_subscription_dependencies(
        cls,
        manager_class: type[GeneralManager],
        instance: GeneralManager,
        dependency_records: Iterable[Dependency] | None = None,
    ) -> list[tuple[type[GeneralManager], GraphQLIdentification]]:
        """
        Compatibility wrapper for ``graphql_subscriptions.resolve_subscription_dependencies(manager_class, instance, manager_registry, dependency_records)``.

        Uses ``GraphQL.manager_registry`` and returns deduplicated dependency
        channel targets for a subscription instance.
        """
        return _resolve_subscription_dependencies_fn(
            manager_class, instance, cls.manager_registry, dependency_records
        )

    @staticmethod
    def _instantiate_manager(
        manager_class: type[GeneralManager],
        identification: GraphQLIdentification,
        *,
        collect_dependencies: bool = False,
        property_names: Iterable[str] | None = None,
    ) -> tuple[GeneralManager, set[Dependency]]:
        """
        Compatibility wrapper for ``graphql_subscriptions.instantiate_manager(manager_class, identification, collect_dependencies, property_names)``.

        Constructs the manager and optionally captures dependency tracker
        records while priming selected GraphQL properties.
        """
        return _instantiate_manager_fn(
            manager_class,
            identification,
            collect_dependencies=collect_dependencies,
            property_names=property_names,
        )

    @classmethod
    def _instantiate_readable_manager(
        cls,
        manager_class: type[GeneralManager],
        identification: GraphQLIdentification,
        user: object,
        action: str,
    ) -> GeneralManager | None:
        try:
            item, _ = cls._instantiate_manager(manager_class, identification)
        except SUBSCRIPTION_HYDRATION_ERRORS:
            return None
        try:
            readable = _can_read_instance_for_user_fn(item, user)
        except Exception as exc:  # noqa: BLE001, RUF100
            logger.error(  # noqa: TRY400
                "class subscription permission check failed",
                context={"manager": manager_class.__name__, "action": action},
                exc_info=exc,
            )
            raise
        return item if readable else None

    @classmethod
    def _prepare_detail_subscription(
        cls,
        manager_class: type[GeneralManager],
        identification: GraphQLIdentification,
        user: object,
        *,
        property_names: Iterable[str] = (),
    ) -> tuple[GeneralManager, set[Dependency]] | None:
        """Hydrate and authorize before priming selected readable properties.

        Call in a worker thread: construction, native permissions and property
        reads may all access the ORM. Only hydration errors are suppressed;
        permission-backend and property failures must fail the stream closed.
        """
        with DependencyTracker() as dependencies:
            try:
                instance, _ = cls._instantiate_manager(manager_class, identification)
            except SUBSCRIPTION_HYDRATION_ERRORS:
                return None
            if not _can_read_instance_for_user_fn(instance, user):
                return None
            readable_properties = [
                name
                for name in property_names
                if _check_read_permission_for_user_fn(instance, user, name)
            ]
            cls._prime_graphql_properties(instance, readable_properties)
        return instance, dependencies

    @classmethod
    def _add_subscription_field(
        cls,
        graphene_type: type[graphene.ObjectType],
        generalManagerClass: type[GeneralManager],
    ) -> None:
        """
        Register a GraphQL subscription field that publishes change events for the given manager type.

        Creates (or reuses) a SubscriptionEvent payload GraphQL type and adds three entries to the class subscription registry:
        - a field exposing the subscription with identification arguments,
        - an async subscribe function that yields an initial "snapshot" event and subsequent change events for the identified instance and its dependencies,
        - and a resolve function that returns the delivered payload.

        Parameters:
            graphene_type (type[graphene.ObjectType]): GraphQL ObjectType representing the manager's item type used as the payload `item` field.
            generalManagerClass (type[GeneralManager]): The GeneralManager subclass whose changes the subscription will publish.

        Notes:
        - The subscribe function requires an available channel layer and subscribes the caller to channel groups derived from the instance identification and its resolved dependencies.
        - Detail events contain an authorized current instance and an action; unavailable or unreadable targets terminate the detail stream.
        - On termination the subscription cleans up listener tasks and unsubscribes from channel groups.
        """
        manager_field_name = pascal_to_snake(generalManagerClass.__name__)
        field_name = f"on_{manager_field_name}_change"
        class_field_name = f"on_{manager_field_name}_class_change"
        if (
            field_name in cls._subscription_fields
            and class_field_name in cls._subscription_fields
        ):
            return

        payload_type = cls._subscription_payload_registry.get(
            generalManagerClass.__name__
        )
        if payload_type is None:
            payload_type = type(
                f"{generalManagerClass.__name__}SubscriptionEvent",
                (graphene.ObjectType,),
                {
                    "item": graphene.Field(graphene_type),
                    "action": graphene.String(required=True),
                },
            )
            cls._subscription_payload_registry[generalManagerClass.__name__] = (
                payload_type
            )

        identification_args = cls._build_identification_arguments(generalManagerClass)
        subscription_field = graphene.Field(payload_type, **identification_args)
        class_subscription_field = graphene.Field(payload_type)

        async def subscribe(
            _root: object,
            info: GraphQLResolveInfo,
            **identification: object,
        ) -> AsyncIterator[SubscriptionEvent]:
            """
            Stream subscription events for a specific manager instance identified by the provided arguments.

            Authorize the request user before property priming and registration.
            Recheck access before each event; unavailable or unreadable targets
            end the iterator without forwarding the queued action. Closing the
            iterator removes its listeners and channel memberships.
            """
            identification_copy = deepcopy(identification)
            property_names = cls._subscription_property_names(info, generalManagerClass)
            subscription_user = info.context.user
            try:
                prepared = await asyncio.to_thread(
                    cls._prepare_detail_subscription,
                    generalManagerClass,
                    identification_copy,
                    subscription_user,
                    property_names=property_names,
                )
            except Exception as exc:  # pragma: no cover - bubbled to GraphQL
                raise GraphQLError(str(exc)) from exc

            if prepared is None:
                message = "Subscription target is unavailable or not readable."
                raise GraphQLError(message)
            instance, dependency_records = prepared

            try:
                channel_layer = cast(
                    BaseChannelLayer, cls._get_channel_layer(strict=True)
                )
            except RuntimeError as exc:
                raise GraphQLError(str(exc)) from exc

            group_names = {
                cls._group_name(
                    generalManagerClass,
                    instance.identification,
                ),
                cls._refresh_group_name(generalManagerClass),
            }
            dependencies = cls._resolve_subscription_dependencies(
                generalManagerClass,
                instance,
                dependency_records,
            )
            for dependency_class, dependency_identification in dependencies:
                group_names.add(
                    cls._group_name(dependency_class, dependency_identification)
                )
                group_names.add(cls._refresh_group_name(dependency_class))

            async def event_stream() -> AsyncIterator[SubscriptionEvent]:
                """Deliver authorized events and clean up on every exit path."""
                # The iterator may be consumed long after subscribe() returns.
                prepared = await asyncio.to_thread(
                    cls._prepare_detail_subscription,
                    generalManagerClass,
                    identification_copy,
                    subscription_user,
                )
                if prepared is None:
                    return
                channel_name = cast(str, await channel_layer.new_channel())
                queue: asyncio.Queue[str] = asyncio.Queue[str]()
                joined_groups = await _join_subscription_groups(
                    channel_layer,
                    channel_name,
                    group_names,
                )
                listener_task = asyncio.create_task(
                    cls._channel_listener(channel_layer, channel_name, queue)
                )
                async with _subscription_cleanup_scope(
                    channel_layer,
                    channel_name,
                    joined_groups,
                    listener_task,
                ):
                    # Group registration awaits I/O; access can change meanwhile.
                    prepared = await asyncio.to_thread(
                        cls._prepare_detail_subscription,
                        generalManagerClass,
                        identification_copy,
                        subscription_user,
                    )
                    if prepared is None:
                        return
                    item, _ = prepared
                    clear_capability_context(info)
                    yield SubscriptionEvent(item=item, action="snapshot")
                    while True:
                        action = await queue.get()
                        prepared = await asyncio.to_thread(
                            cls._prepare_detail_subscription,
                            generalManagerClass,
                            identification_copy,
                            subscription_user,
                        )
                        if prepared is None:
                            return
                        item, _ = prepared
                        clear_capability_context(info)
                        yield SubscriptionEvent(item=item, action=action)

            return event_stream()

        def resolve(
            payload: SubscriptionEvent,
            info: GraphQLResolveInfo,
            **_: object,
        ) -> SubscriptionEvent:
            """
            Passes a subscription payload through unchanged.

            Parameters:
                payload (SubscriptionEvent): The subscription event payload to deliver to the client.
                info (GraphQLResolveInfo): GraphQL resolver info (unused).

            Returns:
                SubscriptionEvent: The same payload instance provided as input.
            """
            return payload

        async def subscribe_class(
            _root: object,
            info: GraphQLResolveInfo,
            **_: object,
        ) -> AsyncIterator[SubscriptionEvent]:
            """
            Stream future authorized change events for any instance of a manager class.

            Unlike single-entity subscriptions, class-wide subscriptions do not
            yield an initial snapshot. Aggregate refresh events without an
            identification carry no item; identified row events, including
            row-level refresh actions, are hydrated and checked against the
            request user's object-level read permission before they are yielded.
            """
            try:
                channel_layer = cast(
                    BaseChannelLayer, cls._get_channel_layer(strict=True)
                )
            except RuntimeError as exc:
                raise GraphQLError(str(exc)) from exc
            group_names = {
                cls._class_group_name(generalManagerClass),
                cls._refresh_group_name(generalManagerClass),
            }
            subscription_user = info.context.user

            async def event_stream() -> AsyncIterator[SubscriptionEvent]:
                channel_name = cast(str, await channel_layer.new_channel())
                queue: asyncio.Queue[GraphQLFieldMap] = asyncio.Queue()
                joined_groups = await _join_subscription_groups(
                    channel_layer,
                    channel_name,
                    group_names,
                )
                listener_task = asyncio.create_task(
                    cls._channel_message_listener(channel_layer, channel_name, queue)
                )
                async with _subscription_cleanup_scope(
                    channel_layer,
                    channel_name,
                    joined_groups,
                    listener_task,
                ):
                    while True:
                        message = await queue.get()
                        if message.get("manager") != generalManagerClass.__name__:
                            continue
                        action = message.get("action")
                        if not isinstance(action, str):
                            continue
                        identification = message.get("identification")
                        if action == "refresh" and identification is None:
                            if not await asyncio.to_thread(
                                _can_read_class_for_user_fn,
                                generalManagerClass,
                                subscription_user,
                            ):
                                continue
                            clear_capability_context(info)
                            yield SubscriptionEvent(item=None, action=action)
                            continue
                        if not isinstance(identification, dict):
                            continue
                        identification_copy = deepcopy(identification)
                        item = await asyncio.to_thread(
                            cls._instantiate_readable_manager,
                            generalManagerClass,
                            identification_copy,
                            subscription_user,
                            action,
                        )
                        if item is None:
                            continue
                        clear_capability_context(info)
                        yield SubscriptionEvent(item=item, action=action)

            return event_stream()

        if field_name not in cls._subscription_fields:
            cls._subscription_fields[field_name] = subscription_field
            cls._subscription_fields[f"subscribe_{field_name}"] = subscribe
            cls._subscription_fields[f"resolve_{field_name}"] = resolve
        if class_field_name not in cls._subscription_fields:
            cls._subscription_fields[class_field_name] = class_subscription_field
            cls._subscription_fields[f"subscribe_{class_field_name}"] = subscribe_class
            cls._subscription_fields[f"resolve_{class_field_name}"] = resolve

    @classmethod
    def create_write_fields(
        cls,
        interface_cls: type[InterfaceBase],
        *,
        require_fields: bool = True,
    ) -> GraphQLFieldMap:
        """Thin wrapper - see :func:`general_manager.api.graphql_mutations.create_write_fields`."""
        return cast(
            GraphQLFieldMap,
            _create_write_fields_fn(interface_cls, require_fields=require_fields),
        )

    @classmethod
    def generate_create_mutation_class(
        cls,
        generalManagerClass: type[GeneralManager],
        default_return_values: GraphQLFieldMap,
    ) -> type[graphene.Mutation] | None:
        """Thin wrapper - see :func:`general_manager.api.graphql_mutations.generate_create_mutation_class`."""
        return _generate_create_mutation_class_fn(
            generalManagerClass, default_return_values
        )

    @classmethod
    def generate_update_mutation_class(
        cls,
        generalManagerClass: type[GeneralManager],
        default_return_values: GraphQLFieldMap,
    ) -> type[graphene.Mutation] | None:
        """Thin wrapper - see :func:`general_manager.api.graphql_mutations.generate_update_mutation_class`."""
        return _generate_update_mutation_class_fn(
            generalManagerClass, default_return_values
        )

    @classmethod
    def generate_delete_mutation_class(
        cls,
        generalManagerClass: type[GeneralManager],
        default_return_values: GraphQLFieldMap,
    ) -> type[graphene.Mutation] | None:
        """Thin wrapper - see :func:`general_manager.api.graphql_mutations.generate_delete_mutation_class`."""
        return _generate_delete_mutation_class_fn(
            generalManagerClass, default_return_values
        )

    @staticmethod
    def _handle_graph_ql_error(
        error: Exception,
        *,
        field_name_mapper: ValidationFieldNameMapper | None = None,
    ) -> GraphQLError:
        """Thin wrapper - see :func:`general_manager.api.graphql_errors.handle_graph_ql_error`."""
        return _handle_graph_ql_error_fn(error, field_name_mapper=field_name_mapper)

    @classmethod
    def _handle_data_change(
        cls,
        sender: type[GeneralManager] | GeneralManager,
        instance: GeneralManager | None,
        action: str,
        previous_instance: GeneralManager | None = None,
        identification: GraphQLIdentification | None = None,
        database_alias: str = DEFAULT_DB_ALIAS,
        **_: object,
    ) -> None:
        """
        Schedule publication of a subscription event after the data change commits.

        If the provided instance is a registered GeneralManager, schedule the
        row-level publication after the transaction for the originating database
        alias commits. Identification comes from the provided `identification`
        mapping when supplied, otherwise from the changed instance, and is
        deep-copied before scheduling. If the instance is `None` or the manager
        type is not registered, the function returns without scheduling.

        Parameters:
            sender (type[GeneralManager] | GeneralManager): The signal sender; either a GeneralManager subclass or an instance.
            instance (GeneralManager | None): The GeneralManager instance that changed.
            action (str): A string describing the change action (e.g., "created", "updated", "deleted").
        """
        started = perf_counter()
        try:
            event_instance = instance if instance is not None else previous_instance
            if event_instance is None or not isinstance(event_instance, GeneralManager):
                return

            if isinstance(sender, type) and issubclass(sender, GeneralManager):
                manager_class: type[GeneralManager] = sender
            else:
                manager_class = event_instance.__class__

            if manager_class.__name__ not in cls.manager_registry:
                logger.debug(
                    "skipping subscription event for unregistered manager",
                    context={
                        "manager": manager_class.__name__,
                        "action": action,
                    },
                )
                return

            event_identification = deepcopy(
                identification
                if identification is not None
                else event_instance.identification
            )
            from general_manager.manager.bulk_create import current_create_many_batch

            batch = current_create_many_batch(database_alias)

            def callback() -> None:
                cls._publish_data_change(
                    manager_class,
                    action,
                    event_identification,
                )

            if batch is not None and batch.manager_class is manager_class:
                batch.notification_callbacks.append(callback)
                return
            transaction.on_commit(
                callback,
                using=database_alias,
            )
        finally:
            record_data_change_phase(
                "subscription", perf_counter() - started, database_alias
            )

    @classmethod
    def _publish_data_change(
        cls,
        manager_class: type[GeneralManager],
        action: str,
        identification: GraphQLIdentification,
    ) -> None:
        """Publish a committed subscription event to its row and class groups."""
        channel_layer = cls._get_channel_layer()
        if channel_layer is None:
            logger.warning(
                "channel layer unavailable for subscription event",
                context={
                    "manager": manager_class.__name__,
                    "action": action,
                },
            )
            return

        group_name = cls._group_name(manager_class, identification)
        class_group_name = cls._class_group_name(manager_class)
        message: dict[str, object] = {
            "type": "gm.subscription.event",
            "action": action,
            "manager": manager_class.__name__,
            "identification": identification,
        }
        refresh_group_name = cls._refresh_group_name(manager_class)
        if _queue_notification(
            key=("graphql", refresh_group_name),
            group_send=channel_layer.group_send,
            group=refresh_group_name,
            message={
                "type": "gm.subscription.event",
                "action": "refresh",
                "manager": manager_class.__name__,
            },
        ):
            return

        target_groups = (group_name, class_group_name)
        try:
            dispatched = async_to_sync(_dispatch_subscription_event_fn)(
                channel_layer,
                target_groups,
                message,
            )
        except MemoryError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "failed to dispatch subscription event",
                context={
                    "manager": manager_class.__name__,
                    "action": action,
                    "target_groups": list(target_groups),
                    "message": message,
                },
                exc_info=exc,
            )
            return
        if dispatched > 0:
            logger.debug(
                "dispatched subscription event",
                context={
                    "manager": manager_class.__name__,
                    "action": action,
                    "target_groups": list(target_groups),
                    "successful_group_count": dispatched,
                },
            )


post_data_change.connect(GraphQL._handle_data_change, weak=False)
