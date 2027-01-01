"""
Resolver-construction helpers extracted from ``api/graphql.py``.

These standalone functions build Graphene resolver callables and apply
query modifiers (filtering, grouping, sorting, pagination). They hold no reference to the
``GraphQL`` class and can therefore be imported freely inside the package's
internal GraphQL implementation without circular imports. This module is not a
stable public import path.
"""

from __future__ import annotations

import asyncio
from copy import copy
import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from types import FunctionType, MethodType, UnionType
from typing import (
    Awaitable,
    Annotated,
    Generic,
    TYPE_CHECKING,
    TypeVar,
    TypedDict,
    Union,
    cast,
    get_args,
    get_origin,
)
from weakref import WeakKeyDictionary

from graphql import GraphQLError, OperationType
from graphql.language.ast import FieldNode, FragmentSpreadNode, InlineFragmentNode

from general_manager.logging import get_logger
from general_manager.conf import get_setting
from general_manager.bucket.base_bucket import Bucket
from general_manager.bucket._materialized_bucket import MaterializedBucket
from general_manager.bucket.group_bucket import GroupBucket
from general_manager.bucket._ordering import sort_items
from general_manager.bucket.request_bucket import RequestBucket
from general_manager.manager.general_manager import (
    GeneralManager,
    _COMMON_MANAGER_ALL,
    _COMMON_MANAGER_FILTER,
    _COMMON_MANAGER_EXECUTABLES,
)
from general_manager.manager.group_manager import GroupManager
from general_manager.manager.input import (
    DateRangeDomain,
    Input,
    InputDomain,
    _COMMON_DATE_RANGE_DOMAIN_EXECUTABLES,
    _COMMON_INPUT_EXECUTABLES,
)
from general_manager.measurement.measurement import Measurement
from general_manager.api.property import GraphQLProperty
from general_manager.api.graphql_type import GraphQLType
from general_manager.api.graphql_errors import get_read_permission_filter
from general_manager.api.graphql_relations import (
    get_graphql_manager_registry,
    resolve_general_manager_type,
)
from general_manager.api.graphql_prefetch import (
    collect_selected_graphql_property_names,
    plan_dependency_cache_prefetches,
    prefetch_dependency_cache_hits,
)
from general_manager.permission.graphql_capabilities import (
    get_capability_context,
    get_graphql_capabilities,
)
from general_manager.api.graphql_ordering import (
    GraphQLOrderingInputError,
    order_by_to_sort_terms,
)
from general_manager.utils.filter_parser import UnknownInputFieldError
from general_manager.utils.type_checks import safe_issubclass
from general_manager.utils.executable_contract import (
    executable_matches,
    executable_signature,
)

if TYPE_CHECKING:
    from graphene import ResolveInfo as GraphQLResolveInfo
    from general_manager.interface.base_interface import InterfaceBase
    from general_manager.api.graphql_errors import (
        GraphQLResolveInfo as ReadPermissionInfo,
    )
    from general_manager.permission.base_permission import (
        BasePermission,
        ReadPermissionPlan,
    )

GeneralManagerT = TypeVar("GeneralManagerT", bound=GeneralManager)
ResolverValueT = TypeVar("ResolverValueT")
GraphQLFilterInput = Mapping[str, object] | str | None
GraphQLFilterMapping = dict[str, object]
NormalizedFilterPlan = dict[str, GraphQLFilterMapping]
FilterNormalizer = Callable[[GraphQLFilterMapping], NormalizedFilterPlan]
ManagerFilterNormalizer = Callable[
    [type[GeneralManager], GraphQLFilterMapping],
    NormalizedFilterPlan,
]
GroupingValidator = Callable[
    [Bucket[GeneralManager], list[str] | None, object, "GraphQLResolveInfo"], None
]
GroupedSorter = Callable[
    [GroupBucket[GeneralManager], object], GroupBucket[GeneralManager]
]
BaseListGetter = Callable[[object, bool], Bucket[GeneralManager] | None]
Resolver = Callable[..., object]
logger = get_logger("api.graphql")
_NO_GROUPED_RELATION_ID_ALIAS = object()


class GroupedFieldPermissionError(GraphQLError):
    """Raised before a grouped projection reads a protected member field."""

    def __init__(self, field_name: str) -> None:
        super().__init__(f"Permission denied to read grouped field '{field_name}'.")


class CalculationParameterSourceError(GraphQLError):
    """Parameters cannot turn a materialized collection back into a domain."""

    def __init__(self) -> None:
        super().__init__("Parameters require a lazy calculation relation.")


class UnsupportedGroupedFieldError(GraphQLError):
    """Raised when an entity-only GraphQL field is selected on a group."""

    def __init__(self, field_name: str) -> None:
        super().__init__(f"{field_name} is not available for grouped results.")

    @classmethod
    def file_fields(cls) -> "UnsupportedGroupedFieldError":
        return cls("File fields")

    @classmethod
    def capabilities(cls) -> "UnsupportedGroupedFieldError":
        return cls("Capabilities")

    @classmethod
    def field(cls, field_name: str) -> "UnsupportedGroupedFieldError":
        return cls(field_name)


_FIELD_RESOLVER_BINDINGS: WeakKeyDictionary[FunctionType, tuple[str, str, object]] = (
    WeakKeyDictionary()
)
_LIST_RESOLVER_BINDINGS: WeakKeyDictionary[
    FunctionType,
    tuple[
        BaseListGetter,
        type[GeneralManager],
        ManagerFilterNormalizer | None,
        GroupingValidator | None,
        object,
    ],
] = WeakKeyDictionary()
_ROOT_POPULATION_OWNERS: WeakKeyDictionary[
    FunctionType,
    tuple[type[GeneralManager], object, object, object, object, object, object],
] = WeakKeyDictionary()


def _ensure_as_of_compatible(value: object) -> None:
    """Validate manager or bucket snapshot compatibility when supported."""
    ensure = getattr(value, "_ensure_as_of_compatible", None)
    if callable(ensure):
        ensure()


class PageInfoPayload(TypedDict):
    total_count: int | None
    page_size: int | None
    current_page: int
    total_pages: int | None


class ListResolverPayload(TypedDict):
    items: object
    pageInfo: PageInfoPayload


class UnsupportedExcludeNoneRelationFilterError(ValueError):
    """Raised when `none` relation filters are used in GraphQL exclude input."""

    def __init__(self) -> None:
        super().__init__(
            "`none` relation filters are not supported inside `exclude` inputs."
        )


@dataclass(frozen=True, slots=True)
class QueryParameterPlan:
    """Normalized filter and exclusion operations for a list query."""

    filters: GraphQLFilterMapping
    excludes: GraphQLFilterMapping
    normalized_excludes: GraphQLFilterMapping


@dataclass(slots=True)
class ReadAuthorizationResult(Generic[GeneralManagerT]):
    """Aggregate outcome from GraphQL read prefiltering and row authorization.

    Counts remain ``None`` when authorization can return a bucket lazily without
    inspecting or counting it. They are populated when a row-level gate actually
    scans candidates; deny-all plans use known zero counts.
    """

    queryset: Bucket[GeneralManagerT]
    candidate_count: int | None
    authorized_count: int | None
    denied_count: int | None
    backend_shape: str
    requires_instance_check: bool
    instance_check_reasons: tuple[str, ...]


@dataclass(slots=True)
class ReadAuthorizationPreparation(Generic[GeneralManagerT]):
    """Permission prefilters retained until the final row gate is applied."""

    queryset: Bucket[GeneralManagerT]
    permission_plan: ReadPermissionPlan
    backend_shape: str
    instance_check_reasons: tuple[str, ...]


# ---------------------------------------------------------------------------
# Input normalisation
# ---------------------------------------------------------------------------


def parse_input(input_val: GraphQLFilterInput) -> GraphQLFilterMapping:
    """
    Normalise a filter or exclude input into a plain dictionary.

    Accepts a mapping, a JSON-encoded object string, or ``None``. Returns a
    plain dict for mapping inputs and object strings. Returns an empty dict for
    ``None``, unparseable JSON strings, or decoded non-object JSON.
    """
    if input_val is None:
        return {}
    if isinstance(input_val, str):
        try:
            decoded = json.loads(input_val)
        except (json.JSONDecodeError, ValueError):
            return {}
        if isinstance(decoded, dict):
            return cast(GraphQLFilterMapping, decoded)
        return {}
    return dict(input_val)


def contains_none_relation_filter(input_val: object) -> bool:
    """Return True when a nested relation filter contains a ``none`` operator."""
    if isinstance(input_val, dict):
        if "none" in input_val:
            return True
        return any(contains_none_relation_filter(value) for value in input_val.values())
    if isinstance(input_val, list):
        return any(contains_none_relation_filter(value) for value in input_val)
    return False


# ---------------------------------------------------------------------------
# Queryset modifiers
# ---------------------------------------------------------------------------


def build_query_parameter_plan(
    filter_input: GraphQLFilterInput,
    exclude_input: GraphQLFilterInput,
    filter_normalizer: FilterNormalizer | None = None,
) -> QueryParameterPlan:
    """Parse and normalize filter and exclusion inputs once."""
    filters = parse_input(filter_input)
    excludes = parse_input(exclude_input)
    normalized_excludes: GraphQLFilterMapping = {}

    if filters and filter_normalizer is not None:
        normalized = filter_normalizer(filters)
        filters = normalized["filter"]
        normalized_excludes = normalized["exclude"]

    if excludes and filter_normalizer is not None:
        if contains_none_relation_filter(excludes):
            raise UnsupportedExcludeNoneRelationFilterError
        normalized = filter_normalizer(excludes)
        excludes = normalized["filter"]
        normalized_excludes = {**normalized_excludes, **normalized["exclude"]}

    return QueryParameterPlan(
        filters=filters,
        excludes=excludes,
        normalized_excludes=normalized_excludes,
    )


def _is_proven_daily_date_range_input(input_field: Input[type[object]]) -> bool:
    """Return whether a static daily date range preserves raw constructor values."""

    domain = input_field.possible_values
    if (
        type(domain) is not DateRangeDomain
        or input_field.type is not date
        or input_field.normalizer is not None
        or input_field.validator is not None
        or input_field.min_value is not None
        or input_field.max_value is not None
        or input_field.depends_on
    ):
        return False
    date_domain = domain
    (
        common_normalize,
        common_iter,
        common_normalize_if_representable,
        common_next_if_representable,
        common_advance,
        common_contains,
        common_dunder_contains,
    ) = (function for function, _signature in _COMMON_DATE_RANGE_DOMAIN_EXECUTABLES)
    return (
        type(date_domain.frequency) is str
        and date_domain.frequency == "day"
        and type(date_domain.start) is date
        and type(date_domain.end) is date
        and type(date_domain.step) is int
        and date_domain.step > 0
        and getattr(date_domain.normalize, "__func__", None) is common_normalize
        and getattr(date_domain.normalize, "__self__", None) is date_domain
        and type(date_domain).__iter__ is common_iter
        and getattr(date_domain._normalize_if_representable, "__func__", None)
        is common_normalize_if_representable
        and getattr(date_domain._normalize_if_representable, "__self__", None)
        is date_domain
        and getattr(date_domain._next_if_representable, "__func__", None)
        is common_next_if_representable
        and getattr(date_domain._next_if_representable, "__self__", None) is date_domain
        and getattr(date_domain._advance, "__func__", None) is common_advance
        and getattr(date_domain._advance, "__self__", None) is date_domain
        and getattr(date_domain.contains, "__func__", None) is common_contains
        and getattr(date_domain.contains, "__self__", None) is date_domain
        and type(date_domain).__contains__ is common_dunder_contains
        and all(
            executable_matches(function, signature)
            for function, signature in _COMMON_DATE_RANGE_DOMAIN_EXECUTABLES
        )
    )


def partition_calculation_query_plan(
    manager_class: type[GeneralManager],
    plan: QueryParameterPlan,
) -> tuple[QueryParameterPlan, QueryParameterPlan]:
    """Split proven constructor constraints from predicates requiring values.

    Native scalar inputs and confirmed manager identity equalities restrict the
    requested constructor domain. Related business fields and computed values
    remain result predicates. Each exclusion mapping is an atomic NOT(AND)
    group and can move early only when every member is a constructor constraint.
    This inspects metadata and getter provenance without evaluating a domain.
    """
    from general_manager.api.graphql_value_contract import _manager_source
    from general_manager.utils.filter_parser import _SUPPORTED_LOOKUPS

    input_fields = manager_class.Interface.input_fields
    computed_names = set(manager_class.Interface.get_graph_ql_properties())
    known_names = set(input_fields) | computed_names

    def is_constructor_constraint(lookup: str) -> bool:
        """Require an input's native getter before allowing early restriction."""
        root, *suffix = lookup.split("__")
        if root not in known_names and root.endswith("_id"):
            alias = root.removesuffix("_id")
            field = input_fields.get(alias)
            if field is not None and safe_issubclass(field.type, GeneralManager):
                root, suffix = alias, ["id", *suffix]
        if root not in known_names:
            raise UnknownInputFieldError(root)
        field = input_fields.get(root)
        if field is None or root in computed_names or field.is_collection:
            return False
        # Constructor-domain pruning must not run user callbacks. The
        # normalizer (including an InputDomain normalizer) owns scalar
        # canonicalization during construction, so those predicates are
        # evaluated later against the authorized manager instance.
        if type(field) is not Input:
            return False
        input_field = field
        common_cast, common_normalize = (
            function for function, _signature in _COMMON_INPUT_EXECUTABLES
        )
        if (
            input_field.normalizer is not None
            or (
                isinstance(input_field.possible_values, InputDomain)
                and not _is_proven_daily_date_range_input(input_field)
            )
            or getattr(input_field.cast, "__func__", None) is not common_cast
            or getattr(input_field.cast, "__self__", None) is not input_field
            or getattr(input_field.normalize, "__func__", None) is not common_normalize
            or getattr(input_field.normalize, "__self__", None) is not input_field
            or not all(
                executable_matches(function, signature)
                for function, signature in _COMMON_INPUT_EXECUTABLES
            )
            or not _manager_source(manager_class, root)
        ):
            return False
        if safe_issubclass(input_field.type, GeneralManager):
            related = cast(type[GeneralManager], input_field.type)
            return (
                "id" in related.Interface.input_fields
                and _manager_source(related, "id")
                and suffix in ([], ["id"], ["id", "exact"], ["id", "in"])
            )
        return not suffix or (len(suffix) == 1 and suffix[0] in _SUPPORTED_LOOKUPS)

    def partition_mapping(
        mapping: GraphQLFilterMapping,
        *,
        atomic: bool = False,
    ) -> tuple[GraphQLFilterMapping, GraphQLFilterMapping]:
        """Move only proven constraints, preserving each exclusion conjunction."""
        safe = {lookup: is_constructor_constraint(lookup) for lookup in mapping}
        if atomic and not all(safe.values()):
            return {}, dict(mapping)
        return (
            {lookup: value for lookup, value in mapping.items() if safe[lookup]},
            {lookup: value for lookup, value in mapping.items() if not safe[lookup]},
        )

    input_filters, deferred_filters = partition_mapping(plan.filters)
    input_excludes, deferred_excludes = partition_mapping(plan.excludes, atomic=True)
    input_normalized_excludes, deferred_normalized_excludes = partition_mapping(
        plan.normalized_excludes, atomic=True
    )
    return (
        QueryParameterPlan(input_filters, input_excludes, input_normalized_excludes),
        QueryParameterPlan(
            deferred_filters, deferred_excludes, deferred_normalized_excludes
        ),
    )


def apply_sorting(
    queryset: Bucket[GeneralManager] | GroupBucket[GeneralManager],
    order_by: object,
) -> Bucket[GeneralManager] | GroupBucket[GeneralManager]:
    """Sort by typed GraphQL order inputs, leaving empty input unchanged."""
    try:
        terms = order_by_to_sort_terms(order_by)
    except GraphQLOrderingInputError as exc:
        raise GraphQLError(str(exc)) from exc
    if not terms:
        return queryset
    return queryset.sort(*(term.signed_field for term in terms))


def apply_grouped_projection_sorting(
    queryset: GroupBucket[GeneralManager],
    order_by: object,
    *,
    info: GraphQLResolveInfo | None = None,
) -> GroupBucket[GeneralManager]:
    """Sort groups by the same flat values exposed by their GraphQL type."""
    try:
        terms = order_by_to_sort_terms(order_by)
    except GraphQLOrderingInputError as exc:
        raise GraphQLError(str(exc)) from exc
    if not terms:
        return queryset

    def relation_identity(
        group: GroupManager[GeneralManager], relation_field: str
    ) -> object:
        alias = grouped_relation_id_alias_value(group, f"{relation_field}_id")
        if alias is not _NO_GROUPED_RELATION_ID_ALIAS:
            return alias
        selected = group._group_by_value.get(relation_field)
        if isinstance(selected, GeneralManager):
            return selected.identification.get("id")
        values = [
            getattr(member, relation_field)
            for member in group.members
            if getattr(member, relation_field) is not None
        ]
        if not values or not all(isinstance(value, GeneralManager) for value in values):
            return None
        first = cast(GeneralManager, values[0])
        if all(
            value.__class__ is first.__class__
            and value.identification == first.identification
            for value in cast(list[GeneralManager], values)
        ):
            return first.identification.get("id")
        return None

    def value_for(group: GroupManager[GeneralManager], field_path: str) -> object:
        root, *rest = field_path.split("__", 1)
        if info is not None:
            from general_manager.api.graphql_contributors import authorized_group

            group = authorized_group(group, info, root)
        if rest == ["id"]:
            return relation_identity(group, root)
        if rest:
            # Group ordering types do not expose relation traversal. Retaining
            # this guard keeps a malformed internal call from reading it.
            raise GraphQLOrderingInputError.unavailable_field(field_path)
        relation_id = grouped_relation_id_alias_value(group, root)
        if relation_id is not _NO_GROUPED_RELATION_ID_ALIAS:
            return relation_id
        _validate_grouped_field_projection(group, root)
        return read_grouped_field_value(group, root)

    sorted_bucket = copy(queryset)
    sorted_bucket._data = sort_items(queryset, terms, value_for=value_for)
    return sorted_bucket


def apply_query_parameter_plan(
    queryset: Bucket[GeneralManager],
    plan: QueryParameterPlan,
    order_by: object,
) -> Bucket[GeneralManager]:
    """Apply a normalized query-parameter plan to *queryset*."""
    if plan.filters:
        queryset = queryset.filter(**plan.filters)
    if plan.excludes:
        queryset = queryset.exclude(**plan.excludes)
    if plan.normalized_excludes:
        queryset = queryset.exclude(**plan.normalized_excludes)

    return cast(
        Bucket[GeneralManager],
        apply_sorting(queryset, order_by),
    )


def apply_query_parameters(
    queryset: Bucket[GeneralManager],
    filter_input: GraphQLFilterInput,
    exclude_input: GraphQLFilterInput,
    order_by: object,
    *,
    filter_normalizer: FilterNormalizer | None = None,
) -> Bucket[GeneralManager]:
    """
    Apply filtering, exclusion, and sorting to *queryset*.

    Filter and exclude inputs may be mappings, JSON object strings, malformed
    strings, or ``None``. Malformed and non-object JSON become empty mappings.
    When a filter normalizer is supplied, its ``"filter"`` mapping is applied as
    a queryset filter and its ``"exclude"`` mapping is saved for a later
    queryset exclude. Explicit ``filter`` input is normalized and applied before
    explicit ``exclude`` input. Explicit ``exclude`` input is normalized next,
    then explicit excludes are applied before the accumulated normalized
    excludes. Normalizers must return both ``"filter"`` and ``"exclude"`` keys.
    Missing normalizer keys propagate the resulting ``KeyError``.
    Sorting normalizes Graphene enum values and strings into ordered sort-key
    tuples; an empty list performs no sort. Relation ``none`` filters inside
    GraphQL exclude input are rejected
    before normalization when any dictionary key at any depth, including the
    top level, is named ``"none"``, because that relation shape cannot be safely
    inverted. Bucket filter, exclude, and sort errors propagate unchanged.

    Parameters:
        filter_input: Filters to apply, as a mapping or JSON string.
        exclude_input: Exclusions to apply, as a mapping or JSON string.
        order_by: Typed GraphQL ordering inputs with independent directions.

    Returns:
        The queryset after filters, exclusions, and sorting are applied.

    Raises:
        UnsupportedExcludeNoneRelationFilterError: If an exclude input contains a nested relation ``none`` filter.
    """
    plan = build_query_parameter_plan(
        filter_input,
        exclude_input,
        filter_normalizer,
    )
    return apply_query_parameter_plan(queryset, plan, order_by)


def apply_permission_filters(
    queryset: Bucket[GeneralManagerT],
    general_manager_class: type[GeneralManagerT],
    info: GraphQLResolveInfo,
) -> Bucket[GeneralManagerT]:
    """
    Apply permission-based filters to *queryset* for the current user.

    This is the list-resolver convenience wrapper around
    ``apply_read_authorization(..., source="list")``. It returns only the
    authorized queryset and discards the count/logging metadata.

    Parameters:
        queryset: Queryset to constrain.
        general_manager_class: Manager class providing permission rules.
        info: GraphQL resolver info containing the request user.

    Returns:
        Queryset constrained by read permissions.
    """
    result = apply_read_authorization(
        queryset,
        general_manager_class,
        info,
        source="list",
    )
    return result.queryset


def apply_read_authorization(
    queryset: Bucket[GeneralManagerT],
    general_manager_class: type[GeneralManagerT],
    info: ReadPermissionInfo,
    *,
    source: str,
) -> ReadAuthorizationResult[GeneralManagerT]:
    """
    Apply read prefilters plus the final row gate and emit aggregate observability.

    Permission constraints are evaluated as alternatives against the original
    queryset and unioned. If the permission plan requires instance checks, the
    final row gate runs and an aggregate log event is emitted only if the final
    authorization result still requires instance checks.
    Unrestricted plans that do not require instance checks return the original
    queryset without evaluating it to compute counts.
    """
    preparation = prepare_read_authorization(
        queryset,
        general_manager_class,
        info,
    )
    return finalize_read_authorization(
        preparation,
        general_manager_class,
        info,
        source=source,
    )


def finalize_read_authorization(
    preparation: ReadAuthorizationPreparation[GeneralManagerT],
    general_manager_class: type[GeneralManagerT],
    info: ReadPermissionInfo,
    *,
    source: str,
) -> ReadAuthorizationResult[GeneralManagerT]:
    """Run the row gate for an already-prefiltered authorization preparation."""
    permission_plan = preparation.permission_plan
    if permission_plan.decision == "deny_all":
        return ReadAuthorizationResult(
            queryset=preparation.queryset,
            candidate_count=0,
            authorized_count=0,
            denied_count=0,
            backend_shape=preparation.backend_shape,
            requires_instance_check=False,
            instance_check_reasons=(),
        )

    if permission_plan.decision == "allow_all":
        return ReadAuthorizationResult(
            queryset=preparation.queryset,
            candidate_count=None,
            authorized_count=None,
            denied_count=None,
            backend_shape=preparation.backend_shape,
            requires_instance_check=False,
            instance_check_reasons=(),
        )

    result = filter_queryset_by_read_permission(
        preparation.queryset,
        general_manager_class,
        info,
        requires_instance_check=permission_plan.requires_instance_check,
        instance_check_reasons=preparation.instance_check_reasons,
        backend_shape=preparation.backend_shape,
    )
    if result.requires_instance_check:
        log_read_authorization_summary(
            general_manager_class=general_manager_class,
            source=source,
            result=result,
        )
    return result


def prepare_read_authorization(
    queryset: Bucket[GeneralManagerT],
    general_manager_class: type[GeneralManagerT],
    info: ReadPermissionInfo,
    *,
    permission_plan: ReadPermissionPlan | None = None,
    constraint_applier: Callable[
        [Bucket[GeneralManagerT], GraphQLFilterMapping, GraphQLFilterMapping],
        Bucket[GeneralManagerT],
    ]
    | None = None,
) -> ReadAuthorizationPreparation[GeneralManagerT]:
    """Apply only permission pushdowns, leaving any row gate for the caller.

    Request-backed resolvers use this seam to compile permission filters into
    their final upstream query before reading response provenance. Callers must
    subsequently pass the preparation through ``finalize_read_authorization``.
    A constraint applier retains native predicate semantics for exact snapshots;
    this helper still owns permission alternatives and the final row-gate plan.
    """
    permission_plan = permission_plan or get_read_permission_filter(
        general_manager_class, info
    )
    backend_shape = get_backend_shape(general_manager_class)
    instance_check_reasons = resolve_instance_check_reasons(
        permission_plan,
        backend_shape=backend_shape,
    )

    if permission_plan.decision == "deny_all":
        return ReadAuthorizationPreparation(
            queryset=queryset.none(),
            permission_plan=permission_plan,
            backend_shape=backend_shape,
            instance_check_reasons=(),
        )

    if permission_plan.decision == "allow_all":
        return ReadAuthorizationPreparation(
            queryset=queryset,
            permission_plan=permission_plan,
            backend_shape=backend_shape,
            instance_check_reasons=(),
        )

    filtered_queryset: Bucket[GeneralManagerT] | None = queryset
    if (
        not permission_plan.requires_instance_check
        and len(permission_plan.filters) == 1
        and not permission_plan.filters[0].get("filter")
        and not permission_plan.filters[0].get("exclude")
    ):
        return ReadAuthorizationPreparation(
            queryset=queryset,
            permission_plan=permission_plan,
            backend_shape=backend_shape,
            instance_check_reasons=instance_check_reasons,
        )

    if permission_plan.filters:
        filtered_queryset = None
        for permission_filter in permission_plan.filters:
            filter_dict = permission_filter.get("filter", {})
            exclude_dict = permission_filter.get("exclude", {})
            if not filter_dict and not exclude_dict:
                qs_perm = queryset
            elif constraint_applier is not None:
                qs_perm = constraint_applier(queryset, filter_dict, exclude_dict)
            else:
                qs_perm = queryset.filter(**filter_dict).exclude(**exclude_dict)
            filtered_queryset = (
                qs_perm if filtered_queryset is None else filtered_queryset | qs_perm
            )
    assert filtered_queryset is not None

    return ReadAuthorizationPreparation(
        queryset=filtered_queryset,
        permission_plan=permission_plan,
        backend_shape=backend_shape,
        instance_check_reasons=instance_check_reasons,
    )


def filter_queryset_by_read_permission(
    queryset: Bucket[GeneralManagerT],
    general_manager_class: type[GeneralManagerT],
    info: ReadPermissionInfo,
    *,
    requires_instance_check: bool = True,
    instance_check_reasons: tuple[str, ...] = (),
    backend_shape: str = "unknown",
) -> ReadAuthorizationResult[GeneralManagerT]:
    """
    Apply final row-level read authorization to a bucket.

    When an instance gate is not required, or the manager has no Permission
    class, the original queryset is returned without eagerly computing counts.
    Otherwise each candidate is checked with ``can_read_instance()`` and the
    originating bucket reconstructs the exact authorized instance subset using
    its backend-native representation.
    """
    if not requires_instance_check:
        return ReadAuthorizationResult(
            queryset=queryset,
            candidate_count=None,
            authorized_count=None,
            denied_count=None,
            backend_shape=backend_shape,
            requires_instance_check=False,
            instance_check_reasons=instance_check_reasons,
        )

    PermissionClass: type[BasePermission] | None = getattr(
        general_manager_class, "Permission", None
    )
    if PermissionClass is None:
        return ReadAuthorizationResult(
            queryset=queryset,
            candidate_count=None,
            authorized_count=None,
            denied_count=None,
            backend_shape=backend_shape,
            requires_instance_check=False,
            instance_check_reasons=instance_check_reasons,
        )

    authorized_instances: list[GeneralManagerT] = []
    candidate_count = 0
    for instance in queryset:
        candidate_count += 1
        if PermissionClass(instance, info.context.user).can_read_instance():
            authorized_instances.append(instance)

    authorized_queryset = queryset.with_instances(authorized_instances)
    authorized_count = len(authorized_instances)
    return ReadAuthorizationResult(
        queryset=authorized_queryset,
        candidate_count=candidate_count,
        authorized_count=authorized_count,
        denied_count=max(candidate_count - authorized_count, 0),
        backend_shape=backend_shape,
        requires_instance_check=True,
        instance_check_reasons=instance_check_reasons,
    )


def get_backend_shape(general_manager_class: type[GeneralManager]) -> str:
    """
    Classify the manager's interface into a stable backend-shape label.

    Labels are ``database`` for DatabaseInterface, ``read_only`` for
    ReadOnlyInterface, ``existing_model`` for ExistingModelInterface, ``request``
    for RequestInterface, ``calculation`` for CalculationInterface, ``custom``
    for any other interface class, and ``unknown`` when the manager has no
    class-shaped Interface.
    """
    from general_manager.interface import (
        CalculationInterface,
        DatabaseInterface,
        ExistingModelInterface,
        ReadOnlyInterface,
        RequestInterface,
    )

    interface = getattr(general_manager_class, "Interface", None)
    if not isinstance(interface, type):
        return "unknown"
    if issubclass(interface, DatabaseInterface):
        return "database"
    if issubclass(interface, ReadOnlyInterface):
        return "read_only"
    if issubclass(interface, ExistingModelInterface):
        return "existing_model"
    if issubclass(interface, RequestInterface):
        return "request"
    if issubclass(interface, CalculationInterface):
        return "calculation"
    return "custom"


def resolve_instance_check_reasons(
    permission_plan: ReadPermissionPlan,
    *,
    backend_shape: str,
) -> tuple[str, ...]:
    """
    Return stable reason labels for why the final instance gate was required.

    Plan reasons are deduplicated and sorted. When an instance check is required
    for a non-database backend and the plan gave no reason, ``no_prefilter_backend``
    is added.
    """
    reasons = set(permission_plan.instance_check_reasons)
    if (
        permission_plan.requires_instance_check
        and not reasons
        and backend_shape != "database"
    ):
        reasons.add("no_prefilter_backend")
    return tuple(sorted(reasons))


def log_read_authorization_summary(
    *,
    general_manager_class: type[GeneralManagerT],
    source: str,
    result: ReadAuthorizationResult[GeneralManagerT],
) -> None:
    """
    Emit one aggregate structured log event for a read-authorization pass.

    The log context contains ``source``, ``manager``, ``backend_shape``,
    candidate/authorized/denied counts, ``requires_instance_check``, and
    ``instance_check_reasons`` as a list.
    """
    logger.info(
        "graphql read authorization summary",
        context={
            "source": source,
            "manager": general_manager_class.__name__,
            "backend_shape": result.backend_shape,
            "candidate_count": result.candidate_count,
            "authorized_count": result.authorized_count,
            "denied_count": result.denied_count,
            "requires_instance_check": result.requires_instance_check,
            "instance_check_reasons": list(result.instance_check_reasons),
        },
    )


class InvalidPaginationValueError(ValueError):
    """Raised when pagination arguments cannot produce a valid page."""

    def __init__(self, field_name: str) -> None:
        super().__init__(f"{field_name} must be a positive integer")


class PaginationLimitExceededError(ValueError):
    """Raised when an explicit page exceeds the server maximum."""

    def __init__(self, maximum: int) -> None:
        super().__init__(f"pageSize must not exceed {maximum}")


class InvalidPaginationConfigurationError(ValueError):
    """Raised when configured pagination cannot provide finite valid pages."""

    def __init__(self, setting: str) -> None:
        super().__init__(
            f"{setting} must be a positive integer, with default <= maximum"
        )


def _pagination_sizes() -> tuple[int, int]:
    default = get_setting("GRAPHQL_DEFAULT_PAGE_SIZE", 10)
    maximum = get_setting("GRAPHQL_MAX_PAGE_SIZE", 100)
    for name, value in (
        ("GRAPHQL_DEFAULT_PAGE_SIZE", default),
        ("GRAPHQL_MAX_PAGE_SIZE", maximum),
    ):
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise InvalidPaginationConfigurationError(name)
    default = cast(int, default)
    maximum = cast(int, maximum)
    if default > maximum:
        raise InvalidPaginationConfigurationError("GRAPHQL_DEFAULT_PAGE_SIZE")
    return default, maximum


@dataclass(frozen=True, slots=True)
class EffectivePagination:
    """Normalized public pagination arguments and their observable defaults."""

    requested: bool
    page: int
    page_size: int | None


@dataclass(frozen=True, slots=True)
class RequestPaginationProvenance:
    """Upstream page metadata captured before local subset materialization."""

    page: int | None
    page_size: int | None
    total_count: int | None
    is_complete: bool

    @property
    def is_partial(self) -> bool:
        return not self.is_complete


def normalize_pagination(
    page: int | None,
    page_size: int | None,
) -> EffectivePagination:
    """Preserve omitted pagination while normalizing explicit page controls."""
    default, maximum = _pagination_sizes()
    for field_name, value in (("page", page), ("pageSize", page_size)):
        if value is not None and (
            not isinstance(value, int) or isinstance(value, bool) or value <= 0
        ):
            raise InvalidPaginationValueError(field_name)
    requested = page is not None or page_size is not None
    if not requested:
        return EffectivePagination(requested=False, page=1, page_size=None)
    if page_size is not None and page_size > maximum:
        raise PaginationLimitExceededError(maximum)
    return EffectivePagination(
        requested=True,
        page=1 if page is None else page,
        page_size=default if page_size is None else page_size,
    )


def _request_pagination_provenance(
    queryset: Bucket[GeneralManager] | GroupBucket[GeneralManager],
) -> RequestPaginationProvenance | None:
    """Materialize request response metadata before any local subset operation."""
    if not isinstance(queryset, RequestBucket):
        return None
    return RequestPaginationProvenance(
        page=queryset.upstream_page,
        page_size=queryset.upstream_page_size,
        total_count=queryset.total_count,
        is_complete=queryset.response_is_complete,
    )


def _is_remote_request_bucket(
    queryset: Bucket[GeneralManager] | GroupBucket[GeneralManager],
) -> bool:
    return isinstance(queryset, RequestBucket) and bool(
        getattr(queryset._interface_cls, "supports_upstream_query_controls", False)
    )


def _request_global_operation_error(operation: str) -> GraphQLError:
    return GraphQLError(
        f"Request source cannot apply global {operation} to an incomplete response "
        "without declared upstream support."
    )


_UNPAGINATED_REQUEST_RESULT = "unpaginated result"


def _requested_request_global_operation(
    pagination: EffectivePagination,
    group_by: list[str] | None,
    order_by: object,
) -> str | None:
    """Return the first global Request operation requested by the client."""
    if pagination.requested:
        return "pagination"
    if group_by is not None:
        return "grouping"
    try:
        return "ordering" if order_by_to_sort_terms(order_by) else None
    except GraphQLOrderingInputError as exc:
        raise GraphQLError(str(exc)) from exc


def _forward_remote_request_controls(
    queryset: Bucket[GeneralManager],
    pagination: EffectivePagination,
    order_by: object,
) -> tuple[Bucket[GeneralManager], bool]:
    """Forward supported RemoteManager page/order controls before materialization."""
    if not _is_remote_request_bucket(queryset):
        return queryset, False
    try:
        terms = order_by_to_sort_terms(order_by)
    except GraphQLOrderingInputError as exc:
        raise GraphQLError(str(exc)) from exc
    if not isinstance(queryset, RequestBucket) or queryset.request_plan is None:
        # Concrete snapshots must be paginated locally, never filtered by controls.
        return queryset, False
    controls: dict[str, object] = {}
    if pagination.requested:
        controls["page"] = pagination.page
        controls["page_size"] = pagination.page_size
    if terms:
        controls["ordering"] = [term.signed_field for term in terms]
    if not controls:
        return queryset, False
    return queryset.filter(**controls), bool(terms)


def apply_pagination(
    queryset: Bucket[GeneralManager] | GroupBucket[GeneralManager],
    page: int | None,
    page_size: int | None,
    *,
    normalized: EffectivePagination | None = None,
) -> Bucket[GeneralManager] | GroupBucket[GeneralManager]:
    """
    Return a paginated slice of *queryset*.

    Omitted controls return the complete queryset. Supplying either control
    enables pagination: the missing control uses page 1 or the configured
    finite default size (10). Explicit sizes above the configured maximum
    (100) are rejected.
    Zero, negative, boolean, and non-integer controls raise ``ValueError``
    before slicing.
    Already-empty grouped buckets are returned unchanged when pagination is
    requested, preserving their shape without invoking an invalid empty slice.
    The returned object keeps the same bucket/group-bucket shape as the slice
    operation exposes. Slice errors from the bucket implementation propagate
    unchanged.
    """
    effective = normalized or normalize_pagination(page, page_size)
    if effective.requested:
        if isinstance(queryset, GroupBucket) and len(queryset) == 0:
            return queryset
        offset = (effective.page - 1) * cast(int, effective.page_size)
        queryset = cast(
            Bucket[GeneralManager] | GroupBucket[GeneralManager],
            queryset[offset : offset + cast(int, effective.page_size)],
        )
    return queryset


def apply_grouping(
    queryset: Bucket[GeneralManager],
    group_by: list[str] | None,
) -> Bucket[GeneralManager] | GroupBucket[GeneralManager]:
    """
    Group *queryset* by the specified fields.

    ``group_by=None`` returns the original queryset unchanged.
    ``group_by=[""]`` calls ``queryset.group_by()`` so the bucket chooses its
    default grouping keys. Every other list, including an empty list, is
    expanded into ``queryset.group_by(*group_by)``. Validation errors from the
    bucket implementation propagate unchanged.
    """
    if group_by is not None:
        if group_by == [""]:
            return queryset.group_by()
        else:
            return queryset.group_by(*group_by)
    return queryset


# ---------------------------------------------------------------------------
# Permission check
# ---------------------------------------------------------------------------


def check_read_permission_for_user(
    instance: GeneralManager,
    user: object,
    field_name: str,
    *,
    before_check: Callable[[BasePermission], None] | None = None,
) -> bool:
    """
    Return ``True`` if *user* may read *field_name* on *instance*.

    When the manager defines a Permission class, this calls
    ``Permission(instance, user).check_permission("read", field_name)``.
    Managers without a Permission class default to allowing the field read.
    The internal ``before_check`` hook may account for the resolved policy,
    without constructing it twice or replacing its authorization decision.
    """
    PermissionClass: type[BasePermission] | None = getattr(instance, "Permission", None)
    if PermissionClass:
        permission = PermissionClass(instance, user)
        if before_check is not None:
            before_check(permission)
        return permission.check_permission("read", field_name)
    return True


def check_read_permission(
    instance: GeneralManager,
    info: GraphQLResolveInfo,
    field_name: str,
    *,
    before_check: Callable[[BasePermission], None] | None = None,
) -> bool:
    """
    Return ``True`` if the request user may read *field_name* on *instance*.

    When the manager defines a Permission class, this calls
    ``Permission(instance, user).check_permission("read", field_name)``.
    Managers without a Permission class default to allowing the field read.
    The internal ``before_check`` hook may account for the resolved policy,
    without constructing it twice or replacing its authorization decision.
    """
    if before_check is not None:
        return check_read_permission_for_user(
            instance, info.context.user, field_name, before_check=before_check
        )
    return check_read_permission_for_user(instance, info.context.user, field_name)


_QUERY_PUSHDOWN_CHECKS = tuple(
    (function, executable_signature(function))
    for function in (check_read_permission, check_read_permission_for_user)
)


def resolve_with_read_permission(
    instance: GeneralManager,
    info: GraphQLResolveInfo,
    field_name: str,
    value_factory: Callable[[], ResolverValueT],
    *,
    group_value_factory: Callable[[GroupManager[GeneralManager]], ResolverValueT]
    | None = None,
) -> ResolverValueT | None | Awaitable[ResolverValueT | None]:
    """Resolve a field after checking read permission.

    Subscription permission checks and value evaluation run together in a
    worker thread so lazy ORM reads are safe. Query and mutation resolution
    remains synchronous.
    """
    if isinstance(instance, GroupManager):
        if group_value_factory is not None:
            from general_manager.api.graphql_contributors import authorized_group

            return group_value_factory(authorized_group(instance, info, field_name))
        permission_fields = [field_name]
        relation_field = relation_id_alias_field(instance._manager_class, field_name)
        if relation_field is not None:
            permission_fields.append(relation_field)
        for member in instance.members:
            if any(
                not check_read_permission(member, info, name)
                for name in permission_fields
            ):
                raise GroupedFieldPermissionError(field_name)
        return value_factory()

    user = info.context.user
    operation = getattr(getattr(info, "operation", None), "operation", None)

    def resolve_value() -> ResolverValueT | None:
        if not check_read_permission_for_user(instance, user, field_name):
            return None
        return value_factory()

    if operation is not OperationType.SUBSCRIPTION:
        return resolve_value()

    async def resolve_subscription_value() -> ResolverValueT | None:
        return await asyncio.to_thread(resolve_value)

    return resolve_subscription_value()


def project_grouped_field_value(
    instance: GeneralManager | GroupManager[GeneralManager],
    field_name: str,
    value: object,
) -> object:
    """Adapt a GroupManager aggregate to the declared GraphQL field shape.

    GroupManager deliberately preserves its Python container behaviour for
    callers outside GraphQL.  A singular GraphQL relation cannot expose a
    bucket of disagreeing relations, however, and structured/unknown aggregate
    types have no safe scalar projection.  Keep those decisions at the GraphQL
    boundary where the declared output shape is available.
    """
    if not isinstance(instance, GroupManager):
        return value
    if field_name == "id":
        return value

    _validate_grouped_field_projection(instance, field_name)
    field_info, annotation = _grouped_field_declaration(instance, field_name)
    assert annotation is not None

    if _is_singular_grouped_relation(annotation, field_info, field_name):
        # GroupManager intentionally unions distinct managers for Python use.
        # A singular GraphQL field has no compatible representation for that
        # bucket, so a null accurately records disagreement.
        return None if isinstance(value, Bucket) else value
    return value


def grouped_relation_id_alias_value(
    instance: GeneralManager | GroupManager[GeneralManager],
    field_name: str,
) -> object:
    """Return a safe grouped singular-relation ID alias, when applicable."""
    if not isinstance(instance, GroupManager):
        return _NO_GROUPED_RELATION_ID_ALIAS
    if field_name in instance._group_by_value:
        return instance._group_by_value[field_name]
    relation_field = relation_id_alias_field(instance._manager_class, field_name)
    if relation_field is None:
        return _NO_GROUPED_RELATION_ID_ALIAS
    values = [
        getattr(member, field_name)
        for member in instance.members
        if getattr(member, field_name) is not None
    ]
    if not values:
        return None
    first_value = values[0]
    return first_value if all(value == first_value for value in values) else None


def _validate_grouped_field_projection(
    instance: GroupManager[GeneralManager],
    field_name: str,
) -> None:
    """Reject a declared grouped field before its member values are read."""
    if field_name == "id":
        return
    field_info, annotation = _grouped_field_declaration(instance, field_name)
    if annotation is None or not _is_supported_grouped_annotation(
        annotation, field_info, field_name
    ):
        raise UnsupportedGroupedFieldError.field(field_name)


def read_grouped_field_value(
    instance: GeneralManager | GroupManager[GeneralManager],
    field_name: str,
) -> object:
    """Read a field while bypassing GroupManager's public metadata methods."""
    if not isinstance(instance, GroupManager):
        return getattr(instance, field_name)
    if field_name in instance._group_by_value:
        return instance._group_by_value[field_name]
    if field_name not in instance._grouped_data:
        instance._grouped_data[field_name] = instance.combine_value(field_name)
    return instance._grouped_data[field_name]


def _grouped_field_declaration(
    instance: GroupManager[GeneralManager],
    field_name: str,
) -> tuple[Mapping[str, object] | None, object | None]:
    attributes = instance._manager_class.Interface.get_attribute_types()
    field_info = attributes.get(field_name)
    if field_info is not None:
        return field_info, field_info.get("type")
    property_value = instance._manager_class.Interface.get_graph_ql_properties().get(
        field_name
    )
    if isinstance(property_value, GraphQLProperty):
        return None, property_value.graphql_type_hint
    for manager_class in instance._manager_class.__mro__:
        property_value = vars(manager_class).get(field_name)
        if isinstance(property_value, GraphQLProperty):
            return None, property_value.graphql_type_hint
    return None, None


def relation_id_alias_field(
    manager_class: type[GeneralManager],
    field_name: str,
    *,
    native_source: bool = False,
) -> str | None:
    """Resolve ``relation_id`` aliases backed by a declared singular relation."""
    if not field_name.endswith("_id"):
        return None
    relation_field = field_name.removesuffix("_id")
    field_info = manager_class.Interface.get_attribute_types().get(relation_field)
    if field_info is None or field_info.get("relation_kind") != "direct":
        return None
    annotation = field_info.get("type")
    if resolve_general_manager_type(annotation, get_graphql_manager_registry()) is None:
        return None
    if native_source:
        from django.core.exceptions import FieldDoesNotExist
        from django.db import models
        from general_manager.interface.orm_interface import OrmInterfaceBase

        interface = manager_class.Interface
        if (
            field_name in interface.input_fields
            or field_name in interface.get_graph_ql_properties()
            or not safe_issubclass(interface, OrmInterfaceBase)
        ):
            return None
        # Exact scalar sources do not inherit another field's relation by
        # spelling. Keep genuine ORM aliases tied to their declared attname.
        orm_interface = cast(type[OrmInterfaceBase[models.Model]], interface)
        try:
            native_field = orm_interface._model._meta.get_field(relation_field)
        except FieldDoesNotExist:
            return None
        if getattr(native_field, "attname", None) != field_name:
            return None
    return relation_field


def relation_id_alias_target_fields(
    interface: type[InterfaceBase], relation_field: str
) -> tuple[str, ...]:
    """Return the target field names protected by a native ORM alias."""
    from django.core.exceptions import FieldDoesNotExist
    from django.db import models
    from general_manager.interface.orm_interface import OrmInterfaceBase

    if not safe_issubclass(interface, OrmInterfaceBase):
        return ()
    orm_interface = cast(type[OrmInterfaceBase[models.Model]], interface)
    try:
        foreign_key = orm_interface._model._meta.get_field(relation_field)
    except FieldDoesNotExist:
        return ()
    target_field = getattr(foreign_key, "target_field", None)
    if not isinstance(target_field, models.Field):
        return ()
    if target_field.primary_key and target_field.name != "id":
        return tuple(sorted((target_field.name, "id")))
    return (target_field.name,)


def _unwrap_optional_annotation(annotation: object) -> object:
    origin = get_origin(annotation)
    if origin is Annotated:
        annotation_args = get_args(annotation)
        return (
            _unwrap_optional_annotation(annotation_args[0])
            if annotation_args
            else annotation
        )
    if origin not in {UnionType, Union}:
        return annotation
    members = [member for member in get_args(annotation) if member is not type(None)]
    return members[0] if len(members) == 1 else annotation


def _is_collection_annotation(annotation: object) -> bool:
    origin = get_origin(_unwrap_optional_annotation(annotation))
    return origin in {list, tuple, set, dict} or (
        isinstance(origin, type) and issubclass(origin, Bucket)
    )


def _is_singular_grouped_relation(
    annotation: object,
    field_info: Mapping[str, object] | None,
    field_name: str,
) -> bool:
    if field_info and field_info.get("relation_kind") == "collection":
        return False
    if field_name.endswith("_list") or _is_collection_annotation(annotation):
        return False
    return (
        resolve_general_manager_type(annotation, get_graphql_manager_registry())
        is not None
    )


def _is_supported_grouped_annotation(
    annotation: object,
    field_info: Mapping[str, object] | None,
    field_name: str,
) -> bool:
    annotation = _unwrap_optional_annotation(annotation)
    if _is_singular_grouped_relation(annotation, field_info, field_name):
        return True
    if field_info and field_info.get("relation_kind") == "collection":
        return (
            resolve_general_manager_type(annotation, get_graphql_manager_registry())
            is not None
        )
    if _is_collection_annotation(annotation):
        origin = get_origin(annotation)
        # GroupManager normalises tuple/set annotations to their origin class;
        # it does not yet preserve their element aggregation shape.  Fail
        # before member values are read instead of returning a silent null.
        if origin in {tuple, set}:
            return False
        if (
            resolve_general_manager_type(annotation, get_graphql_manager_registry())
            is not None
        ):
            return True
        if origin is not list:
            return False
        values = get_args(annotation)
        if len(values) != 1:
            return False
        value_type = _unwrap_optional_annotation(values[0])
        if isinstance(value_type, type) and issubclass(value_type, GraphQLType):
            return True
        return isinstance(value_type, type) and issubclass(
            value_type,
            (bool, int, float, Decimal, Measurement, str, datetime, date, time),
        )
    return isinstance(annotation, type) and issubclass(
        annotation,
        (bool, int, float, Decimal, Measurement, str, datetime, date, time),
    )


def can_read_class_for_user(
    manager_class: type[GeneralManager],
    user: object,
) -> bool:
    """Authorize an identity-less notification through the class read gate.

    Construct fresh permissions for every event so revocations take effect.
    Callers in async code must offload this potentially database-backed check.
    """
    from django.contrib.auth import get_user_model

    user_model = get_user_model()
    if isinstance(user, user_model):
        if user.pk is None:
            return False
        user = (
            user_model._default_manager.using(user._state.db).filter(pk=user.pk).first()
        )
        if user is None or not getattr(user, "is_active", True):
            return False
    permission_class: type[BasePermission] | None = getattr(
        manager_class, "Permission", None
    )
    if permission_class is not None:
        return permission_class(manager_class, user).check_operation_permission("read")
    return True


def can_read_instance_for_user(
    instance: GeneralManager,
    user: object,
) -> bool:
    """
    Return whether *user* may see that *instance* exists.

    When the manager defines a Permission class, this calls
    ``Permission(instance, user).can_read_instance()``. Managers without a
    Permission class default to allowing the instance read.
    """
    PermissionClass: type[BasePermission] | None = getattr(instance, "Permission", None)
    if PermissionClass:
        return PermissionClass(instance, user).can_read_instance()
    return True


def is_non_null_primary_key_type(output_type: object) -> bool:
    """Recognize a generated record type with the required PK actually applied."""
    generated_type = getattr(output_type, "graphene_type", output_type)
    return getattr(generated_type, "_gm_has_non_null_primary_key", False) is True


def authorize_singular_manager_output(
    value: object, info: GraphQLResolveInfo
) -> object:
    """Omit an unreadable record before resolving its required PK field."""
    if (
        isinstance(value, GeneralManager)
        and is_non_null_primary_key_type(getattr(info, "return_type", None))
        and not can_read_instance_for_user(value, info.context.user)
    ):
        return None
    return value


def can_read_instance(
    instance: GeneralManager,
    info: GraphQLResolveInfo,
) -> bool:
    """Return whether the request user may see that *instance* exists."""
    return can_read_instance_for_user(instance, info.context.user)


_CONTRIBUTOR_ROW_CHECKS = tuple(
    (function, executable_signature(function))
    for function in (can_read_instance, can_read_instance_for_user)
)


# ---------------------------------------------------------------------------
# Resolver factories
# ---------------------------------------------------------------------------


def measurement_to_graphql_payload(
    value: object,
    target_unit: str | None = None,
) -> dict[str, object] | None:
    """Convert a measurement value to the payload consumed by ``MeasurementType``.

    This helper deliberately performs no manager permission or historical-context
    checks.  Those checks belong to the resolver that owns the value; output
    dataclasses are already materialized values and must not be treated as
    managers.  ``target_unit`` is applied before the magnitude/unit payload is
    built so manager and output resolvers share one conversion implementation.
    """
    if not isinstance(value, Measurement):
        return None
    if target_unit:
        value = value.to(target_unit)
    return {
        "value": value.quantity.magnitude,
        "unit": value.unit,
    }


def resolve_measurement_output(
    value: object,
    target_unit: str | None = None,
) -> object:
    """Recursively convert Measurement values for GraphQL object/list outputs."""
    if value is None or isinstance(value, Measurement):
        return measurement_to_graphql_payload(value, target_unit)
    if isinstance(value, list):
        return [resolve_measurement_output(item, target_unit) for item in value]
    if isinstance(value, tuple):
        return tuple(resolve_measurement_output(item, target_unit) for item in value)
    if isinstance(value, set):
        return [resolve_measurement_output(item, target_unit) for item in value]
    return measurement_to_graphql_payload(value, target_unit)


_COMMON_VALUE_PERMISSION = resolve_with_read_permission
_COMMON_VALUE_AS_OF = _ensure_as_of_compatible
_COMMON_MEASUREMENT_OUTPUT = resolve_measurement_output
_COMMON_MEASUREMENT_PAYLOAD = measurement_to_graphql_payload
_COMMON_VALUE_EXECUTABLES = tuple(
    (function, executable_signature(function))
    for function in (
        _COMMON_VALUE_PERMISSION,
        _COMMON_VALUE_AS_OF,
        _COMMON_MEASUREMENT_OUTPUT,
        _COMMON_MEASUREMENT_PAYLOAD,
    )
)


def field_value_source(resolver: object) -> tuple[str, str] | None:
    """Only the exact generated getter can attest its attribute/transform."""
    if not isinstance(resolver, FunctionType):
        return None
    binding = _FIELD_RESOLVER_BINDINGS.get(resolver)
    if (
        binding is None
        or not executable_matches(resolver, binding[2])
        or resolver.__closure__ is None
        or resolve_with_read_permission is not _COMMON_VALUE_PERMISSION
        or _ensure_as_of_compatible is not _COMMON_VALUE_AS_OF
        or not all(
            executable_matches(function, signature)
            for function, signature in _COMMON_VALUE_EXECUTABLES[:2]
        )
        or not all(
            executable_matches(function, signature)
            for function, signature in _COMMON_FIELD_FACTORIES
        )
        or (
            binding[1] == "measurement"
            and (
                resolve_measurement_output is not _COMMON_MEASUREMENT_OUTPUT
                or measurement_to_graphql_payload is not _COMMON_MEASUREMENT_PAYLOAD
                or not all(
                    executable_matches(function, signature)
                    for function, signature in _COMMON_VALUE_EXECUTABLES[2:]
                )
            )
        )
    ):
        return None

    captures = dict(
        zip(
            resolver.__code__.co_freevars,
            (cell.cell_contents for cell in resolver.__closure__),
            strict=True,
        )
    )
    if binding[1] == "identity":
        # Member-filtered collections do not attest an unchanged attribute value.
        if (
            captures.keys() != {"authorize_manager_collection", "field_name"}
            or captures["authorize_manager_collection"] is not False
            or captures["field_name"] != binding[0]
        ):
            return None
    elif binding[1] == "measurement":
        if captures != {"field_name": binding[0]}:
            return None
    else:
        return None
    return binding[:2]


def create_measurement_resolver(field_name: str) -> Resolver:
    """
    Return a resolver for a :class:`~general_manager.measurement.Measurement` field.

    The resolver checks read permission, then returns a ``{"value": …,
    "unit": …}`` dict (with optional unit conversion via ``target_unit``). It
    returns ``None`` when read permission is denied or the resolved attribute is
    not a Measurement instance.
    """

    def resolver(
        self: GeneralManager,
        info: GraphQLResolveInfo,
        target_unit: str | None = None,
    ) -> object:
        _ensure_as_of_compatible(self)

        def resolve_measurement(current: object = self) -> object:
            if isinstance(current, GroupManager):
                _validate_grouped_field_projection(current, field_name)
            return resolve_measurement_output(
                read_grouped_field_value(cast(GeneralManager, current), field_name),
                target_unit,
            )

        return resolve_with_read_permission(
            self,
            info,
            field_name,
            resolve_measurement,
            group_value_factory=resolve_measurement,
        )

    _FIELD_RESOLVER_BINDINGS[cast(FunctionType, resolver)] = (
        field_name,
        "measurement",
        executable_signature(resolver),
    )
    return resolver


def create_normal_resolver(
    field_name: str, *, authorize_manager_collection: bool = False
) -> Resolver:
    """
    Return a resolver for a scalar (non-list, non-Measurement) field.

    The generated resolver returns ``None`` when field read permission is denied;
    otherwise it returns ``getattr(self, field_name)``. Typed manager collections
    and singular records with a required PK omit unreadable manager objects.
    """

    def resolver(self: GeneralManager, info: GraphQLResolveInfo) -> object:
        _ensure_as_of_compatible(self)

        def resolve_normal(current: object = self) -> object:
            if isinstance(current, GroupManager):
                relation_id = grouped_relation_id_alias_value(current, field_name)
                if relation_id is not _NO_GROUPED_RELATION_ID_ALIAS:
                    return relation_id
                _validate_grouped_field_projection(current, field_name)
            elif isinstance(current, GeneralManager) and field_name.endswith("_id"):
                # An output-only reference must respect the same relation, target
                # row and target field as a filter, without dropping its owner.
                relation = relation_id_alias_field(
                    type(current), field_name, native_source=True
                )
                if relation is not None:
                    from general_manager.api.graphql_contributors import (
                        ContributorAuthorization,
                    )

                    authorization = ContributorAuthorization(info)
                    if not authorization.public_reference_id(
                        current, field_name, relation
                    ):
                        allowed, _ = authorization.path(current, field_name)
                        if not allowed or getattr(current, relation) is None:
                            return None
            value = project_grouped_field_value(
                cast(GeneralManager, current),
                field_name,
                read_grouped_field_value(cast(GeneralManager, current), field_name),
            )
            if authorize_manager_collection and value is not None:
                return [
                    member
                    for member in cast(list[GeneralManager], value)
                    if can_read_instance_for_user(member, info.context.user)
                ]
            return authorize_singular_manager_output(value, info)

        return resolve_with_read_permission(
            self,
            info,
            field_name,
            resolve_normal,
            group_value_factory=resolve_normal,
        )

    if authorize_manager_collection is False:
        _FIELD_RESOLVER_BINDINGS[cast(FunctionType, resolver)] = (
            field_name,
            "identity",
            executable_signature(resolver),
        )
    return resolver


_COMMON_FIELD_FACTORIES = tuple(
    (function, executable_signature(function))
    for function in (create_normal_resolver, create_measurement_resolver)
)


def create_list_resolver(
    base_getter: BaseListGetter,
    fallback_manager_class: type[GeneralManager],
    filter_normalizer: ManagerFilterNormalizer | None = None,
    grouping_validator: GroupingValidator | None = None,
    group_sorter: GroupedSorter | None = None,
) -> Resolver:
    """
    Build a resolver for list fields that applies filters, permissions, and pagination.

    The generated resolver accepts nullable ``filter``, ``exclude``,
    ``order_by``, ``page``, ``page_size``, and ``group_by`` values.
    ``include_inactive`` defaults to ``False``. The generated GraphQL schema
    uses camelCase names such as ``orderBy``, ``pageSize``, ``groupBy``, and
    ``includeInactive``. ``order_by`` accepts ordered typed objects; omitted or
    empty input leaves the existing order unchanged.

    The resolver obtains a base bucket from ``base_getter(self,
    include_inactive)``. Only ``None`` triggers fallback: ``Manager.all()`` when
    ``include_inactive`` is false and ``Manager.filter(include_inactive=True)``
    when it is true. Other falsey bucket-like values are used as returned. It
    then infers the manager class from
    ``base_queryset._manager_class`` when that is a GeneralManager subclass,
    otherwise using ``fallback_manager_class``. That manager class drives
    permission checks, filter normalization, dependency prefetching, and
    capability warmups. For non-calculation, non-request sources, the resolver applies
    permission prefilters and the permission row gate before all user-supplied
    query predicates. For calculation managers, safe constructor constraints
    first restrict the requested input combinations, which are frozen before
    permission filters and row checks. All query operands are then authorized
    over the row-visible scope before related-field and computed predicates
    are applied to those exact instances. Exclusions remain atomic groups and
    Input normalization is retained. User predicates cannot reintroduce rows
    outside the authorized subset. Request-backed sources are different:
    unless the permission plan denies all rows, user predicates are applied
    to ``base_queryset`` before that filtered source is authorized. The earlier
    query-field permission check uses a separate authorized subset and does
    not constrain ``base_queryset``. Supported remote ordering and pagination
    controls may be forwarded during request-source preparation. Grouping,
    local sorting, and local pagination follow source preparation. Sorting applies to records
    when grouping is omitted and to grouped manager objects when grouping is
    active. It computes ``total_count`` after grouping and sorting and before
    pagination. Non-grouped page items are
    materialized to a list; grouped results remain a
    ``GroupBucket`` and are returned as the Python-side ``items`` value. When
    grouping is active, pagination slices the group bucket before it is returned.
    Dependency-cache prefetch runs only for materialized item lists when the
    GraphQL selection includes dependency-cache-backed properties. Capability
    warmup runs only for materialized item lists when ``items.capabilities`` is
    selected and the manager declares GraphQL capabilities. Filtering, grouping,
    pagination, permission, prefetch, and capability errors propagate unchanged,
    except for unsupported ``none`` relation filters inside ``exclude`` input,
    which raise ``UnsupportedExcludeNoneRelationFilterError``.

    Parameters:
        base_getter: Callable returning the base queryset; receives the
            parent object and the ``include_inactive`` flag.
        fallback_manager_class: Manager used when *base_getter* returns
            ``None``.

    Returns:
        A Graphene-compatible resolver function returning ``{"items": ..., "pageInfo": ...}``.
        ``pageInfo`` contains ``total_count``, ``page_size``,
        ``current_page``, and ``total_pages`` using the Python-side field names;
        Graphene exposes them as camelCase in the GraphQL schema. ``current_page``
        is 1 when controls are omitted; in that mode ``page_size`` is ``None``
        and the complete result is returned. Supplying either control activates
        finite pagination and defaults the omitted control. ``total_pages`` is
        zero for an exact empty result and ``None`` when the source total is
        incomplete. Invalid pagination values raise
        ``InvalidPaginationValueError`` before slicing.
    """

    def resolver(
        self: GeneralManager,
        info: GraphQLResolveInfo,
        filter: GraphQLFilterInput = None,
        exclude: GraphQLFilterInput = None,
        order_by: object = None,
        page: int | None = None,
        page_size: int | None = None,
        group_by: list[str] | None = None,
        include_inactive: bool = False,
        parameters: Mapping[str, object] | None = None,
    ) -> ListResolverPayload:
        """Resolve one authorized list request before grouping, sorting, and paging."""
        effective_pagination = normalize_pagination(page, page_size)
        _ensure_as_of_compatible(self)
        base_queryset = base_getter(self, include_inactive)
        if base_queryset is None:
            if include_inactive:
                base_queryset = fallback_manager_class.filter(include_inactive=True)
            else:
                base_queryset = fallback_manager_class.all()
        _ensure_as_of_compatible(base_queryset)
        manager_class = getattr(base_queryset, "_manager_class", None)
        if not (
            isinstance(manager_class, type)
            and issubclass(manager_class, GeneralManager)
        ):
            manager_class = fallback_manager_class
        bound_filter_normalizer = None
        if filter_normalizer is not None:

            def bound_filter_normalizer(
                filters: GraphQLFilterMapping,
            ) -> NormalizedFilterPlan:
                return filter_normalizer(manager_class, filters)

        plan = build_query_parameter_plan(
            filter,
            exclude,
            filter_normalizer=bound_filter_normalizer,
        )
        try:
            ordering_terms = order_by_to_sort_terms(order_by)
        except GraphQLOrderingInputError as exc:
            raise GraphQLError(str(exc)) from exc
        ordering_paths = {term.field for term in ordering_terms}
        predicate_paths = (
            set(plan.filters) | set(plan.excludes) | set(plan.normalized_excludes)
        )
        operand_paths = set(predicate_paths)
        operand_paths.update(ordering_paths)
        from general_manager.interface import CalculationInterface

        interface = getattr(manager_class, "Interface", None)
        is_request_source = isinstance(base_queryset, RequestBucket)
        remote_ordering_forwarded = False
        excel_sorted = False
        request_provenance: RequestPaginationProvenance | None = None
        authorization_result: ReadAuthorizationResult[GeneralManager]
        complete_disjunction: ReadAuthorizationPreparation[GeneralManager] | None = None
        request_contributors: Bucket[GeneralManager] | None = None
        if is_request_source:
            request_permission_plan = get_read_permission_filter(manager_class, info)
            if (
                request_permission_plan.decision != "deny_all"
                and len(request_permission_plan.filters) > 1
            ):
                # Check completeness before RequestBucket union loses provenance.
                # No client predicates are evaluated on this local union.
                combined = MaterializedBucket(manager_class, [])
                for permission_filter in request_permission_plan.filters:
                    branch = base_queryset.filter(
                        **permission_filter.get("filter", {})
                    ).exclude(**permission_filter.get("exclude", {}))
                    if (
                        isinstance(branch, RequestBucket)
                        and not branch.response_is_complete
                    ):
                        operation = _requested_request_global_operation(
                            effective_pagination, group_by, order_by
                        )
                        raise _request_global_operation_error(
                            operation or _UNPAGINATED_REQUEST_RESULT
                        )
                    combined = combined | MaterializedBucket(manager_class, branch)
                shape = get_backend_shape(manager_class)
                complete_disjunction = ReadAuthorizationPreparation(
                    queryset=combined,
                    permission_plan=request_permission_plan,
                    backend_shape=shape,
                    instance_check_reasons=resolve_instance_check_reasons(
                        request_permission_plan, backend_shape=shape
                    ),
                )
        if operand_paths and is_request_source:
            # Retain the request backend's lookup/value validation without
            # executing negative or protected predicates on an upstream domain
            # that still contains unreadable witnesses.
            request_source = cast(RequestBucket[GeneralManager], base_queryset)
            if request_source.request_plan is None:
                if plan.filters:
                    request_source._validate_materialized_filters(plan.filters)
                if plan.excludes:
                    request_source._validate_materialized_excludes(plan.excludes)
                if plan.normalized_excludes:
                    request_source._validate_materialized_excludes(
                        plan.normalized_excludes
                    )
            else:
                # A lazy plan compiles lookups without evaluating manager values.
                apply_query_parameter_plan(base_queryset, plan, None)
            operand_preparation = complete_disjunction or prepare_read_authorization(
                base_queryset,
                manager_class,
                info,
                permission_plan=request_permission_plan,
            )
            # Inspect the permission-filtered source before a final instance
            # gate can materialize it and discard upstream provenance. Never
            # touch the original source when the plan denies all rows.
            if (
                operand_preparation.permission_plan.decision != "deny_all"
                and isinstance(operand_preparation.queryset, RequestBucket)
                and not operand_preparation.queryset.response_is_complete
            ):
                from general_manager.api.graphql_query_permissions import (
                    INCOMPLETE_ERROR,
                )

                raise GraphQLError(INCOMPLETE_ERROR)
            operand_result = finalize_read_authorization(
                operand_preparation, manager_class, info, source="query_fields"
            )
            operand_candidates = operand_result.queryset
            from general_manager.api.graphql_contributors import apply_list_contributors

            request_contributors = apply_list_contributors(
                operand_candidates,
                info,
                plan,
                () if group_by is not None else ordering_paths,
            )
            if group_by is not None and isinstance(request_contributors, RequestBucket):
                request_contributors = MaterializedBucket(
                    manager_class, request_contributors
                )
            authorization_result = operand_result
            request_provenance = RequestPaginationProvenance(
                None, None, len(request_contributors), True
            )
        if request_contributors is not None:
            qs = request_contributors
        elif isinstance(interface, type) and issubclass(
            interface, CalculationInterface
        ):
            from general_manager.bucket.calculation_bucket import CalculationBucket

            input_plan, deferred_plan = partition_calculation_query_plan(
                manager_class, plan
            )
            permission_plan = get_read_permission_filter(manager_class, info)
            if parameters and permission_plan.decision != "deny_all":
                if not isinstance(base_queryset, CalculationBucket):
                    raise CalculationParameterSourceError()
                base_queryset = base_queryset.with_parameters(**parameters)
            if permission_plan.decision != "deny_all" and (
                input_plan.filters
                or input_plan.excludes
                or input_plan.normalized_excludes
            ):
                if isinstance(base_queryset, CalculationBucket):
                    base_queryset = apply_query_parameter_plan(
                        base_queryset, input_plan, None
                    )
                else:
                    scoped = apply_query_parameter_plan(
                        CalculationBucket(manager_class), input_plan, None
                    )
                    assert isinstance(scoped, CalculationBucket)
                    base_queryset = scoped.filter_instances(base_queryset)
                # Freeze the requested constructor combinations before permission
                # filters can replace the same input keys during enumeration.
                base_queryset = base_queryset.with_instances(base_queryset)

            def apply_calculation_permission_constraints(
                candidates: Bucket[GeneralManager],
                filters: GraphQLFilterMapping,
                excludes: GraphQLFilterMapping,
            ) -> Bucket[GeneralManager]:
                """Apply native calculation predicates to the frozen candidates."""
                constraints = (
                    CalculationBucket(manager_class)
                    .filter(**filters)
                    .exclude(**excludes)
                )
                return constraints.filter_instances(candidates)

            preparation = prepare_read_authorization(
                base_queryset,
                manager_class,
                info,
                permission_plan=permission_plan,
                constraint_applier=(
                    apply_calculation_permission_constraints
                    if not isinstance(base_queryset, CalculationBucket)
                    else None
                ),
            )
            authorization_result = finalize_read_authorization(
                preparation, manager_class, info, source="list"
            )
            qs = authorization_result.queryset
            from general_manager.api.graphql_value_contract import _manager_source

            ordering_roots = {path.split("__", 1)[0] for path in ordering_paths}
            ordering_requires_frozen_instances = any(
                "__" in path for path in ordering_paths
            ) or any(
                root not in manager_class.Interface.input_fields
                or not _manager_source(manager_class, root)
                for root in ordering_roots
            )
            if ordering_requires_frozen_instances or (
                operand_paths
                and (
                    deferred_plan.filters
                    or deferred_plan.excludes
                    or deferred_plan.normalized_excludes
                )
            ):
                # Query-field callbacks can establish per-instance state used
                # by deferred predicates or computed/nested ordering. Keep
                # those authorized instances without materializing plain
                # constructor-input ordering such as daily date ranges.
                qs = qs.with_instances(qs)
            from general_manager.api.graphql_contributors import (
                _plural_path,
                apply_list_contributors,
                filter_contributors,
            )

            deferred: CalculationBucket[GeneralManager] | None = None
            if (
                deferred_plan.filters
                or deferred_plan.excludes
                or deferred_plan.normalized_excludes
            ) and permission_plan.decision != "deny_all":
                # Parse deferred predicates through their owning calculation
                # grammar; generic snapshots do not perform Input normalization.
                deferred_bucket = apply_query_parameter_plan(
                    CalculationBucket(manager_class), deferred_plan, None
                )
                assert isinstance(deferred_bucket, CalculationBucket)
                deferred = deferred_bucket
            if deferred is not None and any(
                _plural_path(manager_class, path) for path in operand_paths
            ):
                input_paths = (
                    set(input_plan.filters)
                    | set(input_plan.excludes)
                    | set(input_plan.normalized_excludes)
                )
                qs = filter_contributors(qs, info, input_paths, rows_authorized=True)
                qs = apply_list_contributors(
                    qs,
                    info,
                    deferred_plan,
                    () if group_by is not None else ordering_paths,
                    calculation_plan=deferred,
                )
            else:
                qs = filter_contributors(
                    qs,
                    info,
                    predicate_paths if group_by is not None else operand_paths,
                    rows_authorized=True,
                )
                if deferred is not None:
                    qs = deferred.filter_instances(qs)
        elif complete_disjunction is not None:
            authorization_result = finalize_read_authorization(
                complete_disjunction, manager_class, info, source="list"
            )
            qs = authorization_result.queryset
        elif is_request_source:
            permission_plan = get_read_permission_filter(manager_class, info)
            if permission_plan.decision == "deny_all":
                authorization_result = finalize_read_authorization(
                    prepare_read_authorization(
                        base_queryset,
                        manager_class,
                        info,
                        permission_plan=permission_plan,
                    ),
                    manager_class,
                    info,
                    source="list",
                )
                qs = authorization_result.queryset
            else:
                unsupported_operation = _requested_request_global_operation(
                    effective_pagination,
                    group_by,
                    order_by,
                )
                if (
                    len(permission_plan.filters) > 1
                    and unsupported_operation is not None
                ):
                    raise _request_global_operation_error(unsupported_operation)
                planned_source = apply_query_parameter_plan(base_queryset, plan, None)
                authorization_preparation = prepare_read_authorization(
                    planned_source,
                    manager_class,
                    info,
                    permission_plan=permission_plan,
                )
                planned_source = authorization_preparation.queryset
                if isinstance(planned_source, RequestBucket):
                    if group_by is None:
                        planned_source, remote_ordering_forwarded = (
                            _forward_remote_request_controls(
                                planned_source,
                                effective_pagination,
                                order_by,
                            )
                        )
                    authorization_preparation.queryset = planned_source
                    request_provenance = _request_pagination_provenance(planned_source)
                else:
                    request_provenance = RequestPaginationProvenance(
                        page=None,
                        page_size=None,
                        total_count=None,
                        is_complete=False,
                    )
                assert request_provenance is not None
                if request_provenance.is_partial:
                    if group_by is not None:
                        raise _request_global_operation_error("grouping")
                    if order_by is not None and not remote_ordering_forwarded:
                        try:
                            has_ordering = bool(order_by_to_sort_terms(order_by))
                        except GraphQLOrderingInputError as exc:
                            raise GraphQLError(str(exc)) from exc
                        if has_ordering:
                            raise _request_global_operation_error("ordering")
                    if not effective_pagination.requested:
                        # Returning a locally materialized response here would
                        # make a bounded upstream page appear to be a complete
                        # unpaginated result. Do not synthesize remote paging
                        # or fetch additional pages; require explicit matching
                        # coordinates instead.
                        raise _request_global_operation_error(
                            _UNPAGINATED_REQUEST_RESULT
                        )
                    if effective_pagination.requested and (
                        request_provenance.page != effective_pagination.page
                        or request_provenance.page_size
                        != effective_pagination.page_size
                    ):
                        raise _request_global_operation_error("pagination")
                authorization_result = finalize_read_authorization(
                    authorization_preparation,
                    manager_class,
                    info,
                    source="list",
                )
                qs = authorization_result.queryset
                if (
                    group_by is not None
                    and request_provenance.is_complete
                    and isinstance(qs, RequestBucket)
                ):
                    # GroupBucket derives each group through ``filter``. Seal
                    # the fully authorised complete response into a generic
                    # local bucket so those filters neither compile remote
                    # requests nor validate the remote lookup vocabulary.
                    qs = MaterializedBucket(manager_class, qs)
        else:
            from general_manager.api.graphql_contributors import (
                apply_list_contributors,
                prefilter_native_scalars,
            )

            base_queryset = prefilter_native_scalars(base_queryset, plan)
            authorization_result = apply_read_authorization(
                base_queryset,
                manager_class,
                info,
                source="list",
            )
            from general_manager.api._excel_list_operands import (
                apply_excel_list_operands,
            )

            excel_result = (
                apply_excel_list_operands(
                    authorization_result.queryset, info, plan, ordering_terms
                )
                if group_by is None and grouping_validator is None
                else None
            )
            if excel_result is not None:
                qs = excel_result
                excel_sorted = True
            else:
                qs = apply_list_contributors(
                    authorization_result.queryset,
                    info,
                    plan,
                    () if group_by is not None else ordering_paths,
                )
        if group_by is not None:
            from general_manager.api.graphql_contributors import (
                _has_zero_key_grouping_default,
                filter_contributors,
            )

            # Both empty forms invoke group_by() without keys.
            requested_grouping_paths = group_by or [""]
            grouping_paths = (
                ()
                if requested_grouping_paths == [""]
                and _has_zero_key_grouping_default(base_queryset)
                and _has_zero_key_grouping_default(qs)
                else requested_grouping_paths
            )
            qs = filter_contributors(qs, info, grouping_paths, rows_authorized=True)
        if grouping_validator is not None:
            grouping_validator(qs, group_by, order_by, info)
        qs_grouped = apply_grouping(qs, group_by)
        effective_ordering = (
            None if remote_ordering_forwarded or excel_sorted else order_by
        )
        qs_sorted: Bucket[GeneralManager] | GroupBucket[GeneralManager]
        if isinstance(qs_grouped, GroupBucket):
            if group_sorter is None or group_sorter is apply_grouped_projection_sorting:
                qs_sorted = apply_grouped_projection_sorting(
                    qs_grouped, effective_ordering, info=info
                )
            else:
                qs_sorted = group_sorter(qs_grouped, effective_ordering)
        else:
            qs_sorted = apply_sorting(qs_grouped, effective_ordering)

        native_items: list[GeneralManager] | None = None
        if not effective_pagination.requested and request_provenance is None:
            from general_manager.bucket.database_bucket import (
                DatabaseBucket,
                _has_native_list_terminals,
            )
            from general_manager.api.graphql_query_permissions import (
                _prepare_pushdown_structure,
            )

            if (
                type(qs_sorted) is DatabaseBucket
                and _has_native_list_terminals(qs_sorted)
                and _prepare_pushdown_structure(manager_class) is not None
            ):
                # Complete native lists need every item. The iterator retains
                # dependency tracking, without invoking a second length hint.
                native_items = list(iter(qs_sorted))

        if request_provenance is None or request_provenance.is_complete:
            from inspect import getattr_static

            from general_manager.bucket.database_bucket import DatabaseBucket

            total_count: int | None
            if native_items is not None:
                total_count = len(native_items)
            elif (
                effective_pagination.requested
                and isinstance(qs_sorted, DatabaseBucket)
                and getattr_static(type(qs_sorted), "__getattribute__", None)
                is object.__getattribute__
                and getattr_static(qs_sorted, "count", None) is DatabaseBucket.count
                and getattr_static(type(qs_sorted), "__len__", None)
                is DatabaseBucket.__len__
            ):
                # A page slice reads its own rows. Avoid loading the complete
                # filtered result just to count it, while honoring custom counts.
                total_count = qs_sorted._count_for_page()
            else:
                total_count = len(qs_sorted)
        elif authorization_result.requires_instance_check:
            total_count = None
        else:
            total_count = request_provenance.total_count

        metadata_pagination = effective_pagination

        upstream_page_matches = (
            request_provenance is not None
            and request_provenance.page == metadata_pagination.page
            and request_provenance.page_size == metadata_pagination.page_size
            and metadata_pagination.requested
            and group_by is None
        )
        qs_paginated = (
            qs_sorted[: cast(int, metadata_pagination.page_size)]
            if upstream_page_matches
            else apply_pagination(
                qs_sorted,
                page,
                page_size,
                normalized=metadata_pagination,
            )
        )
        items: object
        if native_items is not None:
            items = native_items
        elif hasattr(qs_paginated, "groups"):
            items = qs_paginated
        else:
            items = list(cast(Iterable[GeneralManager], qs_paginated))
        # Dependency-cache keys identify original entities, not synthetic groups.
        # Grouped field resolution reads the cached properties of each member.
        if isinstance(items, list) and not isinstance(qs_paginated, GroupBucket):
            selected_property_names = collect_selected_graphql_property_names(
                info,
                manager_class,
                root_field="items",
            )
            if selected_property_names:
                prefetch_plans = plan_dependency_cache_prefetches(
                    items,
                    manager_class,
                    selected_property_names,
                    can_read_field=lambda instance, property_name: (
                        check_read_permission(
                            instance,
                            info,
                            property_name,
                        )
                    ),
                )
                prefetch_dependency_cache_hits(prefetch_plans)
        if isinstance(items, list) and selection_includes_path(
            info, ("items", "capabilities")
        ):
            capability_declarations = get_graphql_capabilities(manager_class)
            if capability_declarations:
                get_capability_context(info).warm(
                    capability_declarations,
                    items,
                )

        page_info: PageInfoPayload = {
            "total_count": total_count,
            "page_size": metadata_pagination.page_size,
            "current_page": metadata_pagination.page,
            "total_pages": (
                None
                if total_count is None
                else 0
                if total_count == 0
                else (
                    (total_count + metadata_pagination.page_size - 1)
                    // metadata_pagination.page_size
                    if metadata_pagination.page_size is not None
                    else 1
                )
            ),
        }
        return {
            "items": items,
            "pageInfo": page_info,
        }

    _LIST_RESOLVER_BINDINGS[cast(FunctionType, resolver)] = (
        base_getter,
        fallback_manager_class,
        filter_normalizer,
        grouping_validator,
        executable_signature(resolver),
    )
    return resolver


_COMMON_LIST_FACTORY = create_list_resolver
_COMMON_LIST_FACTORY_SIGNATURE = executable_signature(create_list_resolver)


def create_root_list_resolver(
    manager_class: type[GeneralManager],
    *,
    resolver_factory: Callable[[BaseListGetter, type[GeneralManager]], Resolver]
    | None = None,
) -> Resolver:
    """Bind an entire manager root to the exact common predicate executor."""
    from general_manager.api.graphql_search import (
        normalize_filter_input,
        _COMMON_FILTER_NORMALIZER,
    )

    def all_items(_root: object, include_inactive: bool) -> Bucket[GeneralManager]:
        return (
            manager_class.filter(include_inactive=True)
            if include_inactive
            else manager_class.all()
        )

    resolver = (
        create_list_resolver(all_items, manager_class, normalize_filter_input)
        if resolver_factory is None
        else resolver_factory(all_items, manager_class)
    )
    proof = (
        _LIST_RESOLVER_BINDINGS.get(resolver)
        if isinstance(resolver, FunctionType)
        else None
    )
    if (
        proof is not None
        and executable_matches(resolver, proof[4])
        and create_list_resolver is _COMMON_LIST_FACTORY
        and executable_matches(create_list_resolver, _COMMON_LIST_FACTORY_SIGNATURE)
        and proof[0] is all_items
        and proof[1] is manager_class
        and proof[2] is _COMMON_FILTER_NORMALIZER
        and proof[3] is None
    ):
        interface = getattr(manager_class, "Interface", None)
        entrypoint = getattr(interface, "filter", None)
        if entrypoint is not None:
            _ROOT_POPULATION_OWNERS[cast(FunctionType, resolver)] = (
                manager_class,
                interface,
                entrypoint.__func__
                if isinstance(entrypoint, MethodType)
                else entrypoint,
                entrypoint.__self__ if isinstance(entrypoint, MethodType) else None,
                executable_signature(resolver),
                executable_signature(all_items),
                executable_signature(
                    entrypoint.__func__
                    if isinstance(entrypoint, MethodType)
                    else entrypoint
                ),
            )
    return resolver


_COMMON_ROOT_FACTORY = create_root_list_resolver
_COMMON_ROOT_FACTORY_SIGNATURE = executable_signature(create_root_list_resolver)


def root_population_owner(resolver: object) -> type[GeneralManager] | None:
    """Return authority only for the exact registered common root function."""
    if not isinstance(resolver, FunctionType):
        return None
    binding = _ROOT_POPULATION_OWNERS.get(resolver)
    if binding is None:
        return None
    from general_manager.api import graphql_search

    if not graphql_search.common_filter_execution_valid():
        return None
    manager, interface, function, receiver, resolver_key, getter_key, interface_key = (
        binding
    )
    proof = _LIST_RESOLVER_BINDINGS.get(resolver)
    if (
        proof is None
        or not executable_matches(resolver, proof[4])
        or not executable_matches(resolver, resolver_key)
        or not executable_matches(proof[0], getter_key)
        or not executable_matches(function, interface_key)
        or create_list_resolver is not _COMMON_LIST_FACTORY
        or not executable_matches(create_list_resolver, _COMMON_LIST_FACTORY_SIGNATURE)
        or create_root_list_resolver is not _COMMON_ROOT_FACTORY
        or not executable_matches(
            create_root_list_resolver, _COMMON_ROOT_FACTORY_SIGNATURE
        )
        or not all(
            executable_matches(common, signature)
            for common, signature in _COMMON_MANAGER_EXECUTABLES
        )
        or not isinstance(manager.all, MethodType)
        or manager.all.__func__ is not _COMMON_MANAGER_ALL
        or manager.all.__self__ is not manager
        or not isinstance(manager.filter, MethodType)
        or manager.filter.__func__ is not _COMMON_MANAGER_FILTER
        or manager.filter.__self__ is not manager
        or manager.Interface is not interface
    ):
        return None
    entrypoint = manager.Interface.filter
    current_function = (
        entrypoint.__func__ if isinstance(entrypoint, MethodType) else entrypoint
    )
    current_receiver = (
        entrypoint.__self__ if isinstance(entrypoint, MethodType) else None
    )
    return (
        manager
        if current_function is function and current_receiver is receiver
        else None
    )


def selection_includes_path(
    info: GraphQLResolveInfo,
    path: tuple[str, ...],
) -> bool:
    """
    Return whether the current field selection includes the nested path.

    Direct fields, inline fragments, and named fragments are traversed. Named
    fragments are guarded by a visited set so cyclic fragment spreads terminate.
    """
    field_nodes = getattr(info, "field_nodes", ())
    return any(
        _selection_set_includes_path(
            getattr(field_node, "selection_set", None),
            path,
            info,
            frozenset(),
        )
        for field_node in field_nodes
    )


def _selection_set_includes_path(
    selection_set: object,
    path: tuple[str, ...],
    info: GraphQLResolveInfo,
    visited: frozenset[str],
) -> bool:
    if selection_set is None or not path:
        return False
    target, *rest = path
    selections = cast(Iterable[object], getattr(selection_set, "selections", ()))
    for selection in selections:
        if isinstance(selection, FieldNode):
            if selection.name.value != target:
                continue
            if not rest:
                return True
            if _selection_set_includes_path(
                selection.selection_set,
                tuple(rest),
                info,
                visited,
            ):
                return True
        elif isinstance(selection, InlineFragmentNode):
            if _selection_set_includes_path(
                selection.selection_set,
                path,
                info,
                visited,
            ):
                return True
        elif isinstance(selection, FragmentSpreadNode):
            fragment_name = selection.name.value
            if fragment_name in visited:
                continue
            fragment = info.fragments.get(fragment_name)
            if fragment and _selection_set_includes_path(
                fragment.selection_set,
                path,
                info,
                visited | frozenset((fragment_name,)),
            ):
                return True
    return False


def create_resolver(
    field_name: str,
    field_type: object,
    filter_normalizer: ManagerFilterNormalizer | None = None,
) -> Resolver:
    """
    Return the appropriate resolver for *field_name* based on *field_type*.

    Dispatches to :func:`create_list_resolver` for ``GeneralManager`` list
    fields, :func:`create_measurement_resolver` for
    :class:`~general_manager.measurement.Measurement` fields, and
    :func:`create_normal_resolver` for everything else.
    """
    manager_field_type = resolve_general_manager_type(
        field_type,
        get_graphql_manager_registry(),
    )
    if field_name.endswith("_list") and manager_field_type is not None:
        return create_list_resolver(
            lambda self, _include_inactive: cast(
                Bucket[GeneralManager],
                getattr(self, field_name),
            ),
            manager_field_type,
            filter_normalizer,
        )
    if safe_issubclass(field_type, Measurement):
        return create_measurement_resolver(field_name)
    return create_normal_resolver(field_name)
