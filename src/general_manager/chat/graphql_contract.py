"""Version 2 chat reads use the executable GraphQL schema without name aliases."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
from threading import RLock
from types import MappingProxyType
from typing import Any, Never, cast
from weakref import WeakKeyDictionary

from graphql import (
    GraphQLSchema,
    Undefined,
    ast_from_value,
    get_named_type,
    is_enum_type,
    is_input_object_type,
    is_leaf_type,
    is_list_type,
    is_non_null_type,
    is_object_type,
    parse_type,
    print_ast,
    validate,
    value_from_ast_untyped,
)
from graphql.execution.values import get_variable_values
from graphql.language import ast
from graphql.language.ast import OperationType

from general_manager.api.graphql import GraphQL
from general_manager.api.graphql_calculation_parameters import (
    public_parameter_contracts,
)
from general_manager.api.graphql_descriptions import (
    FILTER_OPERATION_DESCRIPTIONS,
    UNIT_ARGUMENT_DESCRIPTION,
)
from general_manager.chat.query_parameter_feedback import QueryParameterFeedback
from general_manager.api.graphql_filter_contract import (
    _capture_filter_contract_batch,
    public_population_contract,
)
from general_manager.api.graphql_value_contract import public_value_contracts
from general_manager.interface.unit_contract import (
    public_unit_contract,
    public_unit_identity,
)

CONTRACT_VERSION = 2
INSPECTION_VERSION = 3

# These conventions remain on the GraphQL API for humans and generated clients.
# The chat contract already carries their names and executable predicate/shape.
_GENERIC_ARGUMENT_DESCRIPTIONS = frozenset(
    (
        *FILTER_OPERATION_DESCRIPTIONS.values(),
        UNIT_ARGUMENT_DESCRIPTION,
        "Values supplied to each selected calculation, not record filters.",
        "Page number to return, starting at 1.",
        "Maximum number of records on this page.",
        "Keep records that match these predicates.",
        "Omit records that match these predicates.",
        "Sort records in the order of the supplied sort keys.",
        "Include inactive records when permitted.",
        "Sort groups by the supplied group or aggregate fields.",
        "Field paths used as grouping keys.",
        "Field used as the sort key.",
        "Ascending or descending order; defaults to ascending.",
        "At least one related record matches.",
        "No related record matches.",
    )
)


@dataclass(frozen=True)
class _CompiledContract:
    """Public metadata belongs to one verified executable-schema generation."""

    index: Mapping[str, Any]
    contracts: Mapping[str, Any]
    snapshots: Mapping[str, str]


_COMPILED: WeakKeyDictionary[GraphQLSchema, _CompiledContract] = WeakKeyDictionary()
_COMPILE_LOCK = RLock()
_COMPILING: set[GraphQLSchema] = set()
_GENERATION = 0
_RESET_REVISION = 0


def _freeze_public(value: Any, memo: dict[int, Any] | None = None) -> Any:
    """Freeze JSON contract containers while retaining shared public subtrees."""
    memo = {} if memo is None else memo
    if type(value) not in (dict, list):
        return value
    if id(value) in memo:
        return memo[id(value)]
    if type(value) is dict:
        target: dict[str, Any] = {}
        frozen: Any = MappingProxyType(target)
        memo[id(value)] = frozen
        target.update({key: _freeze_public(item, memo) for key, item in value.items()})
    else:
        frozen = tuple(_freeze_public(item, memo) for item in value)
        memo[id(value)] = frozen
    return frozen


def _export_public(value: Any, memo: dict[int, Any] | None = None) -> Any:
    memo = {} if memo is None else memo
    if not isinstance(value, (Mapping, tuple)):
        return value
    if id(value) in memo:
        return memo[id(value)]
    result: Any = {} if isinstance(value, Mapping) else []
    memo[id(value)] = result
    if isinstance(value, Mapping):
        result.update({key: _export_public(item, memo) for key, item in value.items()})
    else:
        result.extend(_export_public(item, memo) for item in value)
    return result


class ChatReadContractError(ValueError):
    """A request cannot be expressed by the exposed read contract."""


def fail_read_contract(message: str) -> Never:
    raise ChatReadContractError(message)


def runtime_schema() -> GraphQLSchema:
    schema = getattr(GraphQL.get_schema(), "graphql_schema", None)
    if not isinstance(schema, GraphQLSchema):
        fail_read_contract("GraphQL read schema is not initialized.")
    return schema


def argument_name(field: Any, role: str) -> str | None:
    """Find the native argument carrying a generated resolver parameter.

    graphql-core's out_name is the executable schema's resolver binding, not a
    guessed spelling or an accepted alias in a tool request.
    """
    matches = [
        name for name, arg in field.args.items() if (arg.out_name or name) == role
    ]
    return matches[0] if len(matches) == 1 else None


def argument_value(
    field: Any, values: Mapping[str, Any], name: str | None, fallback: Any = None
) -> Any:
    """Resolve an argument exactly as declared before applying chat limits."""
    if name is None:
        return fallback
    if name in values:
        return values[name]
    default = field.args[name].default_value
    return fallback if default is Undefined else default


def _manager_types(
    schema: GraphQLSchema, registry: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    by_identity = {
        id(value): name
        for name, value in (
            GraphQL.graphql_type_registry if registry is None else registry
        ).items()
    }
    return {
        by_identity[id(getattr(value, "graphene_type", None))]: value
        for value in schema.type_map.values()
        if id(getattr(value, "graphene_type", None)) in by_identity
    }


def exposed(manager: str) -> bool:
    return bool(getattr(GraphQL.manager_registry.get(manager), "chat_exposed", False))


def _unsupported_group_type(field_type: Any) -> bool:
    """Native grouped outputs have no modeled manager-owned chat contract yet."""
    named = get_named_type(field_type)
    return (
        getattr(
            getattr(named, "graphene_type", None),
            "_general_manager_group_owner",
            None,
        )
        is not None
    )


def _hidden_type(
    field_type: Any,
    manager_types: Mapping[str, Any],
    visibility: Mapping[str, bool] | None = None,
) -> bool:
    named = get_named_type(field_type)
    if _unsupported_group_type(named):
        return True
    if visibility is not None:
        return not visibility.get(named.name, True)
    owner = getattr(
        getattr(named, "graphene_type", None), "_general_manager_filter_owner", None
    )
    if owner is not None and not bool(getattr(owner, "chat_exposed", False)):
        return True
    return any(
        value is named and not exposed(manager)
        for manager, value in manager_types.items()
    )


def _input_allowed(
    input_type: Any,
    value: Any,
    manager_types: Mapping[str, Any],
    *,
    coerced: bool = False,
    visibility: Mapping[str, bool] | None = None,
) -> bool:
    """Check supplied inputs and effective defaults against manager exposure."""
    if _hidden_type(input_type, manager_types, visibility):
        return False
    if value is Undefined or value is None:
        return True
    if is_non_null_type(input_type):
        input_type = input_type.of_type
    if is_list_type(input_type):
        return all(
            _input_allowed(
                input_type.of_type,
                item,
                manager_types,
                coerced=coerced,
                visibility=visibility,
            )
            for item in (
                value
                if isinstance(value, Sequence) and not isinstance(value, (str, bytes))
                else [value]
            )
        )
    if is_input_object_type(input_type) and isinstance(value, Mapping):
        for name, field in input_type.fields.items():
            key = (field.out_name or name) if coerced else name
            if key in value:
                if not _input_allowed(
                    field.type,
                    value[key],
                    manager_types,
                    coerced=coerced,
                    visibility=visibility,
                ):
                    return False
            elif field.default_value is not Undefined and not _input_allowed(
                field.type,
                field.default_value,
                manager_types,
                coerced=True,
                visibility=visibility,
            ):
                return False
    return True


def _visible_arguments(
    field: Any,
    manager_types: Mapping[str, Any],
    visibility: Mapping[str, bool] | None = None,
) -> dict[str, Any]:
    return {
        name: arg
        for name, arg in getattr(field, "args", {}).items()
        if _input_allowed(
            arg.type,
            arg.default_value,
            manager_types,
            coerced=True,
            visibility=visibility,
        )
    }


def _list_item(field_type: Any) -> Any:
    if is_non_null_type(field_type):
        field_type = field_type.of_type
    return get_named_type(field_type.of_type) if is_list_type(field_type) else None


def page_shape(output_type: Any) -> tuple[str, str, str] | None:
    """Recognize the generated page capability, never guess a manager root."""
    named = get_named_type(output_type)
    if not is_object_type(named):
        return None
    item = named.fields.get("items")
    if item is None or _list_item(item.type) is None:
        return None
    for info_name in ("pageInfo", "page_info"):
        info = named.fields.get(info_name)
        info_type = get_named_type(info.type) if info else None
        if info_type is not None and is_object_type(info_type):
            for count_name in ("totalCount", "total_count"):
                if count_name in info_type.fields:
                    return "items", info_name, count_name
    return None


def _relations(
    output_type: Any,
    manager_types: Mapping[str, Any],
    visibility: Mapping[str, bool] | None = None,
) -> list[dict[str, Any]]:
    relations = []
    for name, field in output_type.fields.items():
        named = get_named_type(field.type)
        path = [name]
        shape = page_shape(named)
        if shape:
            named = _list_item(cast(Any, named).fields[shape[0]].type)
            path.append(shape[0])
        for manager, target in manager_types.items():
            if named is target and not _hidden_type(target, manager_types, visibility):
                relations.append({"name": name, "target": manager, "path": path})
    return relations


def _can_discover_list(manager: object) -> bool:
    """A native calculation list cannot enumerate required, unbounded inputs."""
    interface = getattr(manager, "Interface", None)
    if getattr(interface, "_interface_type", None) != "calculation":
        return True
    assert interface is not None
    return not any(
        field.required and field.possible_values is None and not field.is_collection
        for name, field in interface.input_fields.items()
        if name not in interface.parameter_fields
    )


def _build_index(
    schema: GraphQLSchema,
    registry: Mapping[str, Any],
    manager_types: Mapping[str, Any],
    visibility: Mapping[str, bool] | None = None,
    *,
    selected_manager: str | None = None,
) -> dict[str, dict[str, Any]]:
    roots_by_output: dict[int, list[tuple[str, Any]]] = {}
    for name, field in (schema.query_type.fields if schema.query_type else {}).items():
        shape = page_shape(field.type)
        if shape:
            output = _list_item(
                cast(Any, get_named_type(field.type)).fields[shape[0]].type
            )
            roots_by_output.setdefault(id(output), []).append((name, field))
    index = {}
    for manager, output in manager_types.items():
        if selected_manager is not None and manager != selected_manager:
            continue
        if _hidden_type(output, manager_types, visibility):
            continue
        model = registry.get(manager)
        can_discover_list = _can_discover_list(model)
        roots = []
        filters: set[str] = set()
        for name, field in roots_by_output.get(id(output), ()):
            if not can_discover_list:
                from general_manager.api.graphql_resolvers import root_population_owner

                if root_population_owner(field.resolve) is model:
                    continue
            roots.append(name)
            filter_key = argument_name(field, "filter")
            filter_arg = field.args.get(filter_key) if filter_key else None
            filter_type = get_named_type(filter_arg.type) if filter_arg else None
            if filter_type is not None and is_input_object_type(filter_type):
                filters.update(
                    key
                    for key, value in filter_type.fields.items()
                    if _input_allowed(
                        value.type,
                        value.default_value,
                        manager_types,
                        coerced=True,
                        visibility=visibility,
                    )
                )
        description = (
            output.description or getattr(registry.get(manager), "__doc__", "") or ""
        )
        index[manager] = {
            "contract_version": CONTRACT_VERSION,
            "manager": manager,
            "description": " ".join(description.split()),
            "type": output.name,
            "roots": sorted(roots),
            "fields": sorted(
                name
                for name, field in output.fields.items()
                if is_leaf_type(get_named_type(field.type))
            ),
            "relations": _relations(output, manager_types, visibility),
            "filters": sorted(filters),
        }
    return dict(sorted(index.items()))


def _compiled_index_view(
    *, list_roots_only: bool = False
) -> Mapping[str, Mapping[str, Any]]:
    """Use a single immutable generation for discovery or relation traversal."""
    schema = getattr(GraphQL.get_schema(), "graphql_schema", None)
    if not isinstance(schema, GraphQLSchema):
        return MappingProxyType({})
    compiled = compile_read_contract(schema)
    return compiled.index if list_roots_only else compiled.contracts


def compact_index() -> dict[str, dict[str, Any]]:
    """Public callers receive a detached, mutable index as before."""
    return cast(
        dict[str, dict[str, Any]],
        _export_public(_compiled_index_view(list_roots_only=True)),
    )


def clear_contract_cache() -> None:
    """Explicit schema reset/rebuild boundary; never called for a tool lookup."""
    global _RESET_REVISION
    with _COMPILE_LOCK:
        _COMPILED.clear()
        _RESET_REVISION += 1


def _argument_info(argument: Any) -> dict[str, Any]:
    frozen = getattr(argument, "_contract_argument_info", None)
    if frozen is None:
        return _serialize_argument_info(argument)
    if type(frozen) is dict:
        predicate = frozen.get("filter_contract")
        flat_predicate = type(predicate) is dict and all(
            type(key) is str and type(value) is str for key, value in predicate.items()
        )
        if all(
            type(key) is str
            and (
                value is None
                or type(value) is str
                or type(value) is int
                or type(value) is float
                or type(value) is bool
                or (key == "filter_contract" and flat_predicate)
            )
            for key, value in frozen.items()
        ):
            # These public values are immutable. Detach the two mapping levels
            # without a recursive copy walk for each scalar input field.
            result = dict(frozen)
            if flat_predicate and predicate is not None:
                result["filter_contract"] = dict(predicate)
            return result
    # Structured defaults retain the original isolation and alias behavior.
    return deepcopy(frozen)


def _serialize_argument_info(argument: Any) -> dict[str, Any]:
    result: dict[str, Any] = {"type": str(argument.type)}
    if (
        argument.description
        and argument.description not in _GENERIC_ARGUMENT_DESCRIPTIONS
    ):
        result["description"] = argument.description
    if argument.default_value is not Undefined:
        default_ast = ast_from_value(argument.default_value, argument.type)
        # Preserve JSON-compatible values while retaining custom-scalar defaults.
        result["default"] = (
            value_from_ast_untyped(default_ast) if default_ast is not None else None
        )
        if default_ast is not None:
            result["default_graphql"] = print_ast(default_ast)
    return result


def _contract_fields(
    named: Any,
    manager_types: Mapping[str, Any],
    visibility: Mapping[str, bool],
) -> dict[str, Any]:
    """Select definitions using the same exposure/default rules as inspection."""
    fields = {}
    for name, field in named.fields.items():
        target = get_named_type(field.type)
        if _hidden_type(target, manager_types, visibility):
            continue
        if is_input_object_type(named) and not _input_allowed(
            field.type,
            field.default_value,
            manager_types,
            coerced=True,
            visibility=visibility,
        ):
            continue
        shape = page_shape(target)
        if shape and _hidden_type(
            _list_item(target.fields[shape[0]].type), manager_types, visibility
        ):
            continue
        fields[name] = field
    return fields


def _copy_contract_schema(
    schema: GraphQLSchema,
    *,
    manager: str | None = None,
    roots: Sequence[str] = (),
    manager_types: Mapping[str, Any] | None = None,
    visibility: Mapping[str, bool] | None = None,
    registry: Mapping[str, Any] | None = None,
    compile_all: bool = False,
) -> GraphQLSchema:
    """Freeze observable definitions; never clone private runtime values.

    A shared compile captures exposed roots once; manager projections still
    stop at related-manager references. Standalone captures select one manager.
    Native GraphQL serialization freezes
    public defaults before later formatting hooks; arbitrary internal enum values,
    custom-scalar state, resolvers and metadata are not copied. The concrete shells
    are an inspection graph and must never execute or validate GraphQL requests.
    An omitted manager returns named shells only for internal identity checks.
    """
    manager_types = {} if manager_types is None else manager_types
    visibility = {} if visibility is None else visibility
    selected: dict[str, tuple[Any, dict[str, Any]]] = {}
    root_fields = (
        {name: schema.query_type.fields[name] for name in roots}
        if schema.query_type is not None and (manager is not None or compile_all)
        else {}
    )
    pending = (
        [get_named_type(field.type) for field in root_fields.values()]
        if manager is not None or compile_all
        else []
    )
    pending.extend(
        get_named_type(arg.type)
        for field in root_fields.values()
        for arg in _visible_arguments(field, manager_types, visibility).values()
    )
    while pending:
        named = pending.pop()
        if named.name in selected or _hidden_type(named, manager_types, visibility):
            continue
        fields = {}
        reference = not compile_all and any(
            target is named and name != manager
            for name, target in manager_types.items()
        )
        if not reference and (is_object_type(named) or is_input_object_type(named)):
            fields = _contract_fields(named, manager_types, visibility)
            for field in fields.values():
                pending.append(get_named_type(field.type))
                pending.extend(
                    get_named_type(arg.type)
                    for arg in _visible_arguments(
                        field, manager_types, visibility
                    ).values()
                )
        selected[named.name] = (named, fields)

    # Freeze only explicit public units before default serialization hooks can
    # mutate runtime objects. Opaque extensions remain outside this capture.
    captured_units = {
        id(field): public_unit_contract(field)
        for named, fields in selected.values()
        if is_object_type(named)
        for field in fields.values()
    }
    captured_identities = {
        id(field): public_unit_identity(field)
        for named, fields in selected.values()
        if is_object_type(named)
        for field in fields.values()
    }
    # Wide generated filter inputs carry metadata for many fields. Index the
    # visible identities once per type instead of rescanning for each entry.
    visible_field_ids = {
        named.name: {id(field) for field in fields.values()}
        for named, fields in selected.values()
        if is_input_object_type(named) or is_object_type(named)
    }
    captured_filters = {
        identity: contract
        for named, filters in _capture_filter_contract_batch(
            named for named, _ in selected.values() if is_input_object_type(named)
        )
        for identity, contract in filters.items()
        if identity in visible_field_ids[named.name]
    }
    captured_parameters = {
        identity: contract
        for named, _ in selected.values()
        if is_input_object_type(named)
        for identity, contract in public_parameter_contracts(named).items()
        if identity in visible_field_ids[named.name]
    }
    captured_values = {
        identity: contract
        for named, _ in selected.values()
        if is_object_type(named)
        for identity, contract in public_value_contracts(named).items()
        if identity in visible_field_ids[named.name]
    }
    captured_populations = {
        id(field): public_population_contract(
            field, GraphQL.manager_registry if registry is None else registry
        )
        for field in root_fields.values()
    }
    result = object.__new__(type(schema))
    memo: dict[int, Any] = {id(schema): result}
    for named in schema.type_map.values():
        copied = cast(Any, object.__new__(type(named)))
        copied.name, copied.description = named.name, named.description
        if hasattr(named, "graphene_type"):
            copied.graphene_type = named.graphene_type
        if is_object_type(named) or is_input_object_type(named):
            copied.fields = {}
        elif is_enum_type(named):
            copied.values = {}
        elif is_leaf_type(named):
            copied.serialize = cast(Any, named).serialize
        memo[id(named)] = copied

    def type_ref(value: Any) -> Any:
        if id(value) not in memo:
            copied = object.__new__(type(value))
            copied.of_type = type_ref(value.of_type)
            memo[id(value)] = copied
        return memo[id(value)]

    def argument(value: Any) -> Any:
        copied = object.__new__(type(value))
        copied.type = type_ref(value.type)
        copied.description, copied.out_name = value.description, value.out_name
        # Exposure/default admissibility was checked on the original capture.
        # Only its native serialized public representation is observable here.
        copied.default_value = Undefined
        copied._contract_argument_info = _serialize_argument_info(value)
        filter_contract = captured_filters.get(id(value))
        if filter_contract is not None:
            copied._contract_argument_info["filter_contract"] = deepcopy(
                filter_contract
            )
        parameter_contract = captured_parameters.get(id(value))
        if parameter_contract is not None:
            copied._contract_argument_info["parameter_contract"] = parameter_contract
        return copied

    def copy_field(value: Any, *, input_field: bool) -> Any:
        if input_field:
            return argument(value)
        copied = object.__new__(type(value))
        copied.type, copied.description = type_ref(value.type), value.description
        copied._contract_unit_info = deepcopy(captured_units.get(id(value)))
        copied._contract_identity_info = deepcopy(captured_identities.get(id(value)))
        copied._contract_value_info = deepcopy(captured_values.get(id(value)))
        copied._contract_population_info = deepcopy(captured_populations.get(id(value)))
        copied.args = {
            name: argument(arg)
            for name, arg in _visible_arguments(
                value, manager_types, visibility
            ).items()
        }
        return copied

    # Freeze enum spellings and field memberships before serializing defaults.
    for named, _ in selected.values():
        if is_enum_type(named):
            memo[id(named)].values = dict.fromkeys(cast(Any, named).values)
    definitions = [
        (memo[id(named)], tuple(fields.items()), is_input_object_type(named))
        for named, fields in selected.values()
        if is_object_type(named) or is_input_object_type(named)
    ]
    for copied, field_items, input_field in definitions:
        copied.fields = {
            name: copy_field(value, input_field=input_field)
            for name, value in field_items
        }
    if schema.query_type is not None and (manager is not None or compile_all):
        memo[id(schema.query_type)].fields = {
            name: copy_field(value, input_field=False)
            for name, value in root_fields.items()
        }
    result.type_map = {name: memo[id(named)] for name, named in schema.type_map.items()}
    result.query_type = (
        memo[id(schema.query_type)] if schema.query_type is not None else None
    )
    return result


def _compile_read_contract(
    original: GraphQLSchema, generation: int
) -> _CompiledContract:
    """Compile the shared public graph once, then project bounded manager views."""
    registry = dict(GraphQL.manager_registry)
    type_registry = dict(GraphQL.graphql_type_registry)
    original_managers = _manager_types(original, type_registry)
    exposure = {
        name: bool(getattr(value, "chat_exposed", False))
        for name, value in registry.items()
    }
    visibility = {
        named.name: exposure.get(name, False)
        for name, named in original_managers.items()
    }
    for named in original.type_map.values():
        if _unsupported_group_type(named):
            visibility[named.name] = False
            continue
        owner = getattr(
            getattr(named, "graphene_type", None), "_general_manager_filter_owner", None
        )
        if owner is not None:
            visibility[named.name] = bool(getattr(owner, "chat_exposed", False))
    summaries = _build_index(original, registry, original_managers, visibility)
    index = {name: item for name, item in summaries.items() if item["roots"]}
    schema = _copy_contract_schema(
        original,
        roots=tuple({root for summary in index.values() for root in summary["roots"]}),
        manager_types=original_managers,
        visibility=visibility,
        registry=registry,
        compile_all=True,
    )
    manager_types = {
        name: schema.get_type(named.name) for name, named in original_managers.items()
    }
    contracts = {}
    snapshots = {}
    # These fields belong to the private, already captured generation. Shared
    # input definitions need one exposure/default inspection, while each manager
    # still builds its own reference boundary and detached public values.
    fields_by_type: dict[str, dict[str, Any]] = {}
    # Follow the same visible output references that inspection actually
    # publishes, including those nested inside application-defined wrappers.
    pending = list(index)
    while pending:
        manager = pending.pop()
        if manager in contracts:
            continue
        full = _manager_contract(
            manager,
            summaries[manager],
            schema,
            manager_types,
            visibility,
            fields_by_type=fields_by_type,
        )
        contracts[manager] = full
        pending.extend(
            definition["manager"]
            for definition in full["types"].values()
            if definition["kind"] == "reference"
            and definition["manager"] in summaries
            and definition["manager"] not in contracts
        )
        snapshots[manager] = hashlib.sha256(
            json.dumps(
                {
                    "projection_version": INSPECTION_VERSION,
                    "generation": generation,
                    "manager": manager,
                    "contract": full,
                    "exposure": exposure,
                    "visibility": visibility,
                },
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            ).encode()
        ).hexdigest()
    return _CompiledContract(
        _freeze_public(index), _freeze_public(contracts), MappingProxyType(snapshots)
    )


def compile_read_contract(schema: GraphQLSchema) -> _CompiledContract:
    """Bind immutable metadata to a finished schema, with atomic publication.

    Startup schemas have deterministic generation order across equivalent workers.
    Explicit in-process rebuilds require the same coordinated construction order
    on workers that exchange snapshots; production uses one schema per process.
    Direct schema fixtures compile on their first lookup through this same path.
    """
    global _GENERATION
    with _COMPILE_LOCK:
        cached = _COMPILED.get(schema)
        if cached is not None:
            return cached
        if _COMPILING:
            fail_read_contract("Reentrant schema contract compilation is unsupported.")
        revision = _RESET_REVISION
        generation = _GENERATION + 1
        _COMPILING.add(schema)
        try:
            compiled = _compile_read_contract(schema, generation)
        finally:
            _COMPILING.remove(schema)
        if revision != _RESET_REVISION:
            fail_read_contract("Schema rebuild interrupted contract compilation.")
        _COMPILED[schema] = compiled
        _GENERATION = generation
        return compiled


def _manager_contract_view(manager: str) -> tuple[Mapping[str, Any] | None, str]:
    """Read the immutable exposed contract and snapshot of the current generation."""
    schema = getattr(GraphQL.get_schema(), "graphql_schema", None)
    if not isinstance(schema, GraphQLSchema):
        return None, ""
    compiled = compile_read_contract(schema)
    full = compiled.contracts.get(manager)
    return (None, "") if full is None else (full, compiled.snapshots[manager])


def capture_manager_contract(manager: str) -> tuple[dict[str, Any] | None, str]:
    """Public callers receive a detached mutable export of the same generation."""
    full, snapshot = _manager_contract_view(manager)
    return (None if full is None else _export_public(full)), snapshot


def manager_schema(manager: str) -> dict[str, Any] | None:
    """Full Python contract; selective inspection is an explicit separate API."""
    return capture_manager_contract(manager)[0]


def _manager_contract(
    manager: str,
    summary: Mapping[str, Any],
    schema: GraphQLSchema,
    manager_types: Mapping[str, Any],
    visibility: Mapping[str, bool],
    *,
    fields_by_type: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    fields_by_type = {} if fields_by_type is None else fields_by_type
    assert schema.query_type is not None
    roots = {name: schema.query_type.fields[name] for name in summary["roots"]}
    pending = [get_named_type(field.type) for field in roots.values()]
    if not roots:
        pending.append(manager_types[manager])
    pending.extend(
        get_named_type(arg.type)
        for field in roots.values()
        for arg in _visible_arguments(field, manager_types, visibility).values()
    )
    types: dict[str, Any] = {}
    while pending:
        named = pending.pop()
        if named.name in types or _hidden_type(named, manager_types, visibility):
            continue
        other_manager = next(
            (
                name
                for name, target in manager_types.items()
                if target is named and name != manager
            ),
            None,
        )
        if other_manager is not None:
            types[named.name] = {"kind": "reference", "manager": other_manager}
            continue
        if is_enum_type(named):
            types[named.name] = {"kind": "enum", "values": list(named.values)}
        elif is_object_type(named) or is_input_object_type(named):
            fields: dict[str, dict[str, Any]] = {}
            types[named.name] = {
                "kind": "object" if is_object_type(named) else "input",
                "fields": fields,
            }
            if named.name not in fields_by_type:
                fields_by_type[named.name] = _contract_fields(
                    named, manager_types, visibility
                )
            for name, field in fields_by_type[named.name].items():
                target = get_named_type(field.type)
                fields[name] = (
                    _argument_info(field)
                    if is_input_object_type(named)
                    else {"type": str(field.type)}
                )
                if field.description and not is_input_object_type(named):
                    fields[name]["description"] = field.description
                if not is_input_object_type(named):
                    unit = getattr(field, "_contract_unit_info", None)
                    if unit is not None:
                        fields[name]["unit_contract"] = deepcopy(unit)
                    identity = getattr(field, "_contract_identity_info", None)
                    if identity is not None:
                        fields[name]["identity_contract"] = deepcopy(identity)
                    value = getattr(field, "_contract_value_info", None)
                    if value is not None:
                        fields[name]["value_contract"] = deepcopy(value)
                args = _visible_arguments(field, manager_types, visibility)
                if args:
                    fields[name]["arguments"] = {
                        key: _argument_info(arg) for key, arg in args.items()
                    }
                pending.append(target)
                pending.extend(get_named_type(arg.type) for arg in args.values())
        else:
            types[named.name] = {
                "kind": "scalar" if is_leaf_type(named) else "unsupported"
            }
    return {
        **summary,
        "root_fields": {
            name: {
                "type": str(field.type),
                **(
                    {"population_contract": deepcopy(field._contract_population_info)}
                    if getattr(field, "_contract_population_info", None) is not None
                    else {}
                ),
                "arguments": {
                    key: _argument_info(arg)
                    for key, arg in _visible_arguments(
                        field, manager_types, visibility
                    ).items()
                },
            }
            for name, field in roots.items()
        },
        "types": types,
        "unsupported": [
            "unions/interfaces/fragments",
            "arbitrary query roots",
            "Python field aliases",
            "native recursive grouped outputs",
        ],
    }


class ReadCompiler:
    """Compile structured native selections with schema-typed variables."""

    def __init__(self, schema: GraphQLSchema, max_results: int | None) -> None:
        self.schema = schema
        self.max_results = max_results
        self.manager_types = _manager_types(schema)
        self.variables: dict[str, Any] = {}
        self.definitions: list[ast.VariableDefinitionNode] = []
        self.parameter_feedback = QueryParameterFeedback()

    def arguments(
        self,
        field: Any,
        values: Mapping[str, Any],
        field_path: tuple[str, ...] = (),
    ) -> tuple[ast.ArgumentNode, ...]:
        nodes = []
        for name, argument in field.args.items():
            value = values.get(name, argument.default_value)
            if (name in values or value is not Undefined) and not _input_allowed(
                argument.type, value, self.manager_types, coerced=name not in values
            ):
                fail_read_contract(
                    f"Argument {name!r} targets a manager that is not chat-exposed."
                )
        for name, value in values.items():
            if name not in field.args:
                fail_read_contract(
                    f"Unknown GraphQL argument {name!r}; inspect get_manager_schema (contract 2)."
                )
            argument = field.args[name]
            variable_name = f"v{len(self.variables)}"
            self.parameter_feedback.add(variable_name, field_path, name, argument)
            self.variables[variable_name] = value
            variable = ast.VariableNode(name=ast.NameNode(value=variable_name))
            self.definitions.append(
                ast.VariableDefinitionNode(
                    variable=variable, type=parse_type(str(argument.type))
                )
            )
            nodes.append(
                ast.ArgumentNode(name=ast.NameNode(value=name), value=variable)
            )
        return tuple(nodes)

    def selection(
        self,
        output: Any,
        fields: Sequence[Any],
        field_path: tuple[str, ...] = (),
    ) -> ast.SelectionSetNode:
        named = get_named_type(output)
        if not is_object_type(named):
            fail_read_contract(
                f"Unsupported selection on {named}; object selections are required."
            )
        if isinstance(fields, (str, bytes)) or not fields:
            fail_read_contract("A nonempty list of GraphQL fields is required.")
        nodes = []
        seen: set[str] = set()
        expanded: list[Any] = []
        for item in fields:
            if item == "*":
                expanded.extend(
                    name
                    for name, field in named.fields.items()
                    if is_leaf_type(get_named_type(field.type))
                    and not any(
                        is_non_null_type(arg.type) and arg.default_value is Undefined
                        for arg in field.args.values()
                    )
                )
            else:
                expanded.append(item)
        for item in expanded:
            arguments: Mapping[str, Any] = {}
            nested: Sequence[Any] | None = None
            if isinstance(item, str):
                name = item
            elif isinstance(item, Mapping) and "field" in item:
                if set(item) - {"field", "arguments", "fields"}:
                    fail_read_contract("Unknown structured selection keys.")
                name, arguments, nested = (
                    item["field"],
                    item.get("arguments", {}),
                    item.get("fields"),
                )
            elif isinstance(item, Mapping) and len(item) == 1:
                name, nested = next(iter(item.items()))
            else:
                fail_read_contract(
                    "Use a GraphQL field name, {name: fields}, or {field, arguments, fields}."
                )
            if (
                not isinstance(name, str)
                or name not in named.fields
                or name.startswith("__")
            ):
                fail_read_contract(
                    f"Unknown GraphQL field {name!r} on {named.name}; inspect get_manager_schema (contract 2)."
                )
            if name in seen:
                fail_read_contract(
                    f"Duplicate selection {name!r}; select each field once."
                )
            seen.add(name)
            field = named.fields[name]
            target = get_named_type(field.type)
            if _unsupported_group_type(target):
                fail_read_contract(
                    f"Unsupported native recursive grouped output on field {name!r}."
                )
            if _hidden_type(target, self.manager_types):
                fail_read_contract(
                    f"Field {name!r} targets a manager that is not chat-exposed."
                )
            shape = page_shape(target)
            if shape and _unsupported_group_type(
                _list_item(target.fields[shape[0]].type)
            ):
                fail_read_contract(
                    f"Unsupported native recursive grouped output on field {name!r}."
                )
            if shape and _hidden_type(
                _list_item(target.fields[shape[0]].type), self.manager_types
            ):
                fail_read_contract(
                    f"Field {name!r} targets a manager that is not chat-exposed."
                )
            if not isinstance(arguments, Mapping):
                fail_read_contract("Field arguments must be an object.")
            arguments = dict(arguments)
            if shape and self.max_results is not None:
                page_size = argument_name(field, "page_size")
                if page_size is None:
                    fail_read_contract(
                        f"Nested page {name!r} cannot enforce the configured result cap."
                    )
                requested = argument_value(
                    field, arguments, page_size, self.max_results
                )
                if (
                    isinstance(requested, bool)
                    or not isinstance(requested, int)
                    or requested < 1
                ):
                    fail_read_contract("pageSize must be a positive integer.")
                arguments[page_size] = min(requested, self.max_results)
            if nested is not None and (
                not isinstance(nested, Sequence) or isinstance(nested, (str, bytes))
            ):
                fail_read_contract("Nested fields must be a list.")
            nested_path = (*field_path, name)
            selection = (
                self.selection(target, nested, nested_path)
                if nested is not None
                else None
            )
            nodes.append(
                ast.FieldNode(
                    name=ast.NameNode(value=name),
                    arguments=self.arguments(field, arguments, nested_path),
                    selection_set=selection,
                )
            )
        return ast.SelectionSetNode(selections=tuple(nodes))

    def document(
        self, root: str, arguments: Mapping[str, Any], fields: Sequence[Any]
    ) -> tuple[str, dict[str, Any]]:
        assert self.schema.query_type is not None
        root_field = self.schema.query_type.fields[root]
        selection = self.selection(root_field.type, fields, (root,))
        field = ast.FieldNode(
            name=ast.NameNode(value=root),
            arguments=self.arguments(root_field, arguments, (root,)),
            selection_set=selection,
        )
        document = ast.DocumentNode(
            definitions=(
                ast.OperationDefinitionNode(
                    operation=OperationType.QUERY,
                    name=ast.NameNode(value="ChatQuery"),
                    variable_definitions=tuple(self.definitions),
                    selection_set=ast.SelectionSetNode(selections=(field,)),
                ),
            )
        )
        errors = validate(self.schema, document)
        if errors:
            fail_read_contract("; ".join(error.message for error in errors))
        coerced = get_variable_values(self.schema, self.definitions, self.variables)
        if isinstance(coerced, list):
            parameter_error = self.parameter_feedback.coercion_error(
                coerced, self.variables
            )
            if parameter_error is not None:
                raise parameter_error
            fail_read_contract("; ".join(error.message for error in coerced))
        return print_ast(document), self.variables


def nested_complete(value: Any) -> bool:
    """Unknown/missing nested page totals cannot prove a complete result."""
    if isinstance(value, list):
        return all(nested_complete(item) for item in value)
    if not isinstance(value, Mapping):
        return True
    if "items" in value:
        info = value.get("pageInfo", value.get("page_info"))
        count = (
            info.get("totalCount", info.get("total_count"))
            if isinstance(info, Mapping)
            else None
        )
        if (
            not isinstance(count, int)
            or isinstance(count, bool)
            or not isinstance(value["items"], list)
            or count < 0
            or count != len(value["items"])
        ):
            return False
    return all(nested_complete(item) for item in value.values())
