"""Check exact query populations and units for declared arithmetic bindings."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime, timezone
import json
import re
from typing import TYPE_CHECKING, Any, NoReturn, cast

from general_manager.chat.planned.contract import GROUP_SHARE_BINDING
from general_manager.chat.planned.evidence import EvidenceStore
from general_manager.chat.planned.models import CalculationBinding, PlannedTask

if TYPE_CHECKING:
    from general_manager.chat.planned.calculations import CalculationOperand


def _invalid(message: str) -> NoReturn:
    from general_manager.chat.planned.calculations import CalculationError

    raise CalculationError(message)


def _field(row: object, path: tuple[str, ...]) -> Any:
    value = row
    for part in path:
        if not isinstance(value, Mapping) or part not in value:
            _invalid("bound field is absent from query rows.")
        value = value[part]
    return value


def _bound_paths(row: object, path: tuple[str, ...]) -> list[tuple[str | int, ...]]:
    """Expand at most one explicitly selected child list, never an implicit one."""
    if "*" not in path:
        return [path]
    if path.count("*") != 1 or path[0] == "*":
        _invalid("a collection binding requires one named list path.")
    split = path.index("*")
    values = _field(row, path[:split])
    if not isinstance(values, list) or not values:
        _invalid("each selected row must provide observed child values.")
    return [(*path[:split], index, *path[split + 1 :]) for index in range(len(values))]


def _bound_unit_path(
    unit_path: tuple[str, ...],
    value_path: tuple[str, ...],
    concrete: tuple[str | int, ...],
) -> tuple[str | int, ...]:
    if "*" not in unit_path:
        return unit_path
    if unit_path.count("*") != 1 or "*" not in value_path:
        _invalid("a child unit must come from the same collection as its value.")
    split = unit_path.index("*")
    if unit_path[: split + 1] != value_path[: split + 1]:
        _invalid("a child unit must come from the same collection as its value.")
    return (*unit_path[:split], concrete[split], *unit_path[split + 1 :])


def _bound_value(row: object, path: tuple[str | int, ...]) -> Any:
    value = row
    for part in path:
        if isinstance(part, int):
            if not isinstance(value, list) or not 0 <= part < len(value):
                _invalid("bound collection index is absent.")
            value = value[part]
        else:
            if isinstance(value, list):
                _invalid(
                    "Collection traversal is not a scalar binding; query the collection's source manager as the root population before binding."
                )
            value = _field(value, (part,))
    if isinstance(value, (list, Mapping)):
        _invalid("A value binding must select a scalar, not a collection.")
    return value


def _utc_year(value: object) -> int:
    if not isinstance(value, str):
        _invalid(
            "UTC year grouping requires an ISO date or timezone-qualified timestamp."
        )
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            return date.fromisoformat(value).year
        timestamp = datetime.fromisoformat(value)
    except ValueError:
        _invalid("invalid ISO date for UTC year grouping.")
    if timestamp.tzinfo is None or "T" not in value:
        _invalid("timestamp year grouping requires an explicit timezone.")
    try:
        return timestamp.astimezone(timezone.utc).year
    except (ValueError, OverflowError):
        _invalid("UTC year is outside the supported calendar range.")


def group_key(row: object, binding: CalculationBinding) -> list[object]:
    """Apply only declared scalar fields and the explicit UTC-year transform."""
    values = [_field(row, path) for path in binding.group_by]
    if any(isinstance(value, (Mapping, list)) for value in values):
        _invalid("group values must be scalar.")
    return [*values, *(_utc_year(_field(row, path)) for path in binding.utc_year_by)]


def selected_root_groups(
    rows: list[Any], binding: CalculationBinding
) -> dict[str, list[int]]:
    """Resolve typed root group keys without dropping any row inside a group."""
    groups: dict[str, list[int]] = {}
    for index, row in enumerate(rows):
        key = json.dumps(group_key(row, binding), sort_keys=True, allow_nan=False)
        groups.setdefault(key, []).append(index)
    if not binding.selected_groups:
        return groups
    keys = [
        json.dumps(key, sort_keys=True, allow_nan=False)
        for key in binding.selected_groups
    ]
    if any(key not in groups for key in keys):
        _invalid("a declared root group is absent from the source.")
    return {key: groups[key] for key in keys}


def root_reduction_groups(
    rows: list[Any], binding: CalculationBinding
) -> list[list[int]]:
    """Keep complete row membership when combining explicitly selected root keys."""
    groups = selected_root_groups(rows, binding)
    if binding.combine_groups:
        return [[index for indices in groups.values() for index in indices]]
    return list(groups.values())


def has_child_group(binding: CalculationBinding) -> bool:
    return any("*" in path for path in (*binding.group_by, *binding.utc_year_by))


def child_group_key(
    row: object, binding: CalculationBinding, path: tuple[str | int, ...]
) -> list[object]:
    assert binding.value_path is not None
    values = [
        _bound_value(row, _bound_unit_path(field, binding.value_path, path))
        for field in binding.group_by
    ]
    if any(value is None for value in values):
        _invalid("child grouping requires observed non-null group fields.")
    years = [
        _utc_year(_bound_value(row, _bound_unit_path(field, binding.value_path, path)))
        for field in binding.utc_year_by
    ]
    return [*values, *years]


def observed_child_groups(
    rows: list[Any], binding: CalculationBinding
) -> dict[str, list[tuple[str | int, ...]]]:
    assert binding.value_path is not None
    groups: dict[str, list[tuple[str | int, ...]]] = {}
    for index, row in enumerate(rows):
        for path in _bound_paths(row, binding.value_path):
            key = json.dumps(
                child_group_key(row, binding, path), sort_keys=True, allow_nan=False
            )
            groups.setdefault(key, []).append(("data", index, *path))
    return groups


def selected_child_groups(
    rows: list[Any], binding: CalculationBinding
) -> dict[str, list[tuple[str | int, ...]]]:
    """Resolve declared scalar keys against the complete observed source."""
    observed = observed_child_groups(rows, binding)
    if not binding.selected_groups:
        return observed
    keys = [json.dumps(group, sort_keys=True) for group in binding.selected_groups]
    if any(key not in observed for key in keys):
        _invalid("a declared child group is absent from the source.")
    return {key: observed[key] for key in keys}


def _selected_child_group(
    rows: list[Any], binding: CalculationBinding, leaf: tuple[str | int, ...]
) -> tuple[list[object], list[tuple[str | int, ...]]]:
    assert binding.value_path is not None
    index = leaf[1] if len(leaf) > 1 and leaf[0] == "data" else None
    if type(index) is not int or not 0 <= index < len(rows):
        _invalid("child grouping requires an observed group anchor.")
    if leaf[2:] not in _bound_paths(rows[index], binding.value_path):
        _invalid("child grouping requires an exact observed value path.")
    group = child_group_key(rows[index], binding, leaf[2:])
    encoded = json.dumps(group, sort_keys=True, allow_nan=False)
    selected = selected_child_groups(rows, binding)
    if encoded not in selected:
        _invalid("the child group is outside the declared selection.")
    paths = selected[encoded]
    parent_fields = tuple(path for path in binding.group_by if "*" not in path)
    parent_binding = replace(
        binding,
        group_by=parent_fields,
        utc_year_by=tuple(path for path in binding.utc_year_by if "*" not in path),
        selected_groups=(),
        combine_groups=False,
        rollup_prefix=None,
    )
    parent_group = json.dumps(
        group_key(rows[index], parent_binding), sort_keys=True, allow_nan=False
    )
    relevant_parents = {
        row_index
        for row_index, row in enumerate(rows)
        if json.dumps(group_key(row, parent_binding), sort_keys=True, allow_nan=False)
        == parent_group
    }
    if {path[1] for path in paths} != relevant_parents:
        _invalid("the selected child group is missing from at least one parent row.")
    return group, paths


def grouped_rollup_paths(
    rows: list[Any], binding: CalculationBinding
) -> list[tuple[list[list[object]], list[tuple[str | int, ...]]]]:
    """Return one certified population per retained grouping prefix."""
    prefix = 0 if binding.combine_groups else binding.rollup_prefix
    assert prefix is not None
    partitions: dict[str, tuple[list[list[object]], list[tuple[str | int, ...]]]] = {}
    for paths in selected_child_groups(rows, binding).values():
        key, leaves = _selected_child_group(rows, binding, paths[0])
        encoded_prefix = json.dumps(key[:prefix], sort_keys=True, allow_nan=False)
        keys, operands = partitions.setdefault(encoded_prefix, ([], []))
        keys.append(key)
        operands.extend(leaves)
    return list(partitions.values())


def expand_child_group_anchor(
    operands: list["CalculationOperand"],
    store: EvidenceStore,
    task_id: str,
    binding: CalculationBinding,
) -> list["CalculationOperand"]:
    """Resolve a single parent-row group anchor to exact evidenced child leaves."""
    from general_manager.chat.planned.calculations import CalculationOperand

    if len(operands) != 1 or not isinstance(operands[0], CalculationOperand):
        return operands
    anchor = operands[0]
    child_group = has_child_group(binding)
    if child_group:
        value_path = binding.value_path
        assert value_path is not None
        split = value_path.index("*") if "*" in value_path else -1
        if split < 0:
            _invalid("child grouping requires a value in the same child list.")
        if len(anchor.path) != split + 3 or anchor.path[0] != "data":
            return operands
    elif len(anchor.path) != 2 or anchor.path[0] != "data":
        return operands
    index = anchor.path[1]
    record = store.get(anchor.evidence_id)
    if (
        record is None
        or record.kind != "query"
        or record.task_id != task_id
        or len(binding.source_requirement_ids) != 1
        or not store.is_linked_to(
            task_id, binding.source_requirement_ids[0], anchor.evidence_id
        )
    ):
        _invalid("a collection anchor requires linked query evidence.")
    payload = record.payload()
    rows = payload.get("data") if isinstance(payload, Mapping) else None
    if (
        not isinstance(rows, list)
        or type(index) is not int
        or not 0 <= index < len(rows)
    ):
        _invalid("a collection anchor requires an observed parent row.")
    assert binding.value_path is not None
    if child_group:
        if binding.combine_groups or binding.rollup_prefix is not None:
            return operands
        split = binding.value_path.index("*")
        _, selected = _selected_child_group(
            rows, binding, (*anchor.path, *binding.value_path[split + 1 :])
        )
        return [CalculationOperand(anchor.evidence_id, path) for path in selected]
    group = json.dumps(group_key(rows[index], binding), sort_keys=True)
    return [
        CalculationOperand(anchor.evidence_id, ("data", other, *path))
        for other, row in enumerate(rows)
        if json.dumps(group_key(row, binding), sort_keys=True) == group
        for path in _bound_paths(row, binding.value_path)
    ]


def _compatible_share_sums(part: CalculationBinding, whole: CalculationBinding) -> bool:
    """Check only binding shape. A later operand must still prove one exact group."""
    return bool(
        part.value_path
        and part.unit_path
        and part.group_by
        and not has_child_group(part)
        and not part.utc_year_by
        and len(part.selected_groups) <= 1
        and not part.combine_groups
        and part.rollup_prefix is None
        and whole == replace(part, group_by=(), selected_groups=())
    )


def _check_declared_share(
    task: PlannedTask, requirement_id: str, part: CalculationBinding
) -> None:
    """Reject a doomed grouped sum before an immutable numerator assignment."""
    declared = {req.requirement_id: req for req in task.requirements}
    for req in task.requirements:
        if req.operation != "percentage" or req.binding is None:
            continue
        sources = req.binding.source_requirement_ids
        if len(sources) != 2 or sources[0] != requirement_id:
            continue
        total = declared.get(sources[1])
        if total is None or total.operation != "sum" or total.binding is None:
            continue
        whole = total.binding
        if (
            whole.value_path
            and not whole.group_by
            and not _compatible_share_sums(part, whole)
        ):
            _invalid(
                "This percentage needs one parent group within the full sum. "
                + GROUP_SHARE_BINDING
            )


def _selected_percentage_scope(
    operands: Sequence["CalculationOperand"],
    store: EvidenceStore,
    task_id: str,
    binding: CalculationBinding,
    scopes: list[Mapping[str, Any]],
) -> dict[str, object]:
    """Prove one explicit group is a proper subset of one complete query sum."""
    if len(binding.source_requirement_ids) != 2:
        _invalid("A selected percentage needs two declared operands.")
    sources = []
    for operand, source in zip(operands, binding.source_requirement_ids, strict=True):
        record = store.get(operand.evidence_id)
        if (
            record is None
            or operand.path != ("value",)
            or not store.is_linked_to(task_id, source, operand.evidence_id)
        ):
            _invalid("The percentage must preserve numerator and denominator order.")
        payload = record.payload()
        if payload.get("operation") != "sum":
            _invalid("A selected percentage requires two direct sums.")
        sources.append(CalculationBinding.from_mapping(payload["binding"]))
    part, whole = sources
    numerator, denominator = scopes
    # A linked operand can identify one already verified subtotal after a
    # grouped reduction. Apply the same key checks as an upfront selection
    # without changing the stored binding or choosing a group by position.
    if not part.selected_groups and len(numerator["groups"]) == 1:
        try:
            part = replace(part, selected_groups=(tuple(numerator["groups"][0]),))
        except ValueError:
            _invalid("The selected subtotal needs a single explicit group key.")
    if (
        not _compatible_share_sums(part, whole)
        or len(part.selected_groups) != 1
        or numerator["groups"] != [list(part.selected_groups[0])]
        or denominator["groups"] != [[]]
        or not numerator["unit"]
        or numerator["population_complete"] is not True
        or denominator["population_complete"] is not True
        or not {tuple(path) for path in numerator["leaf_paths"]}
        < {tuple(path) for path in denominator["leaf_paths"]}
    ):
        _invalid("The percentage requires one selected group within its full total.")
    return {
        **numerator,
        "unit": "%",
        "percentage_sources": {
            "numerator": operands[0].evidence_id,
            "denominator": operands[1].evidence_id,
            "numerator_paths": numerator["leaf_paths"],
            "denominator_paths": denominator["leaf_paths"],
            "unit": numerator["unit"],
        },
    }


def calculation_scope(
    operation: str,
    operands: Sequence["CalculationOperand"],
    store: EvidenceStore,
    task_id: str,
    binding: CalculationBinding,
) -> dict[str, object]:
    if binding.cross_query is not None:
        from general_manager.chat.planned.cross_query import cross_query_scope

        return cross_query_scope(operation, operands, store, task_id, binding)
    if binding.conversion is not None:
        if operation != "sum_products":
            _invalid("conversion bindings belong only to sum_products.")
        from general_manager.chat.planned.conversion import conversion_scope

        return conversion_scope(operands, store, task_id, binding)
    if operation == "sum_products":
        _invalid("sum_products requires an explicit conversion binding.")
    records = [store.get(item.evidence_id) for item in operands]
    if not records or any(
        record is None
        or record.task_id != task_id
        or not any(
            store.is_linked_to(task_id, source, record.evidence_id)
            for source in binding.source_requirement_ids
        )
        for record in records
    ):
        _invalid("operands must belong to the declared source requirements.")
    if any(
        not any(
            record is not None
            and store.is_linked_to(task_id, source, record.evidence_id)
            for record in records
        )
        for source in binding.source_requirement_ids
    ):
        _invalid("direct operands must cover every declared source requirement.")
    if binding.value_path is not None:
        if len(binding.source_requirement_ids) != 1 or any(
            record is None
            or record.kind != "query"
            or record.evidence_id != operands[0].evidence_id
            for record in records
        ):
            _invalid("a grouped reduction requires one complete query population.")
        record = records[0]
        assert record is not None
        payload = record.payload()
        rows = payload.get("data") if isinstance(payload, Mapping) else None
        if (
            not isinstance(rows, list)
            or payload.get("complete") is not True
            or payload.get("has_more") is not False
            or type(payload.get("total_count")) is not int
            or payload["total_count"] != len(rows)
        ):
            _invalid("aggregation requires a verified complete query population.")
        assert binding.value_path is not None
        if "*" in binding.value_path:
            from general_manager.chat.graphql_contract import nested_complete

            if not nested_complete(rows):
                _invalid("aggregation requires complete child collections.")
        combined_groups: list[list[object]] | None = None
        group: list[object]
        if operation == "count":
            if (
                binding.value_path
                or binding.group_by
                or binding.utc_year_by
                or len(operands) != 1
                or operands[0].path != ("data",)
            ):
                _invalid(
                    "count requires the complete root collection without row grouping."
                )
            group = []
            indices = list(range(len(rows)))
        else:
            if (
                operation not in ("sum", "average", "minimum", "maximum")
                or not binding.value_path
            ):
                _invalid("query bindings support only complete group reductions.")
            first_path = operands[0].path
            if (
                len(first_path) != len(binding.value_path) + 2
                or first_path[0] != "data"
                or type(first_path[1]) is not int
                or not 0 <= first_path[1] < len(rows)
            ):
                _invalid(
                    "bound operands must identify row values in the root query population."
                )
            if has_child_group(binding):
                if binding.combine_groups or binding.rollup_prefix is not None:
                    for partition_keys, partition_paths in grouped_rollup_paths(
                        rows, binding
                    ):
                        if first_path in partition_paths:
                            combined_groups, selected_paths = (
                                partition_keys,
                                partition_paths,
                            )
                            break
                    else:
                        _invalid("the child group is outside the declared selection.")
                    group = []
                else:
                    group, selected_paths = _selected_child_group(
                        rows, binding, first_path
                    )
                expected = set(selected_paths)
                indices = sorted({cast(int, path[1]) for path in selected_paths})
            else:
                if binding.combine_groups:
                    if operation != "sum":
                        _invalid("Combined root groups require a sum.")
                    [indices] = root_reduction_groups(rows, binding)
                    combined_groups = [list(key) for key in binding.selected_groups]
                    group = []
                else:
                    group = group_key(rows[first_path[1]], binding)
                    indices = selected_root_groups(rows, binding).get(
                        json.dumps(group, sort_keys=True, allow_nan=False), []
                    )
                if not indices:
                    _invalid("the root group is outside the declared selection.")
                expected = {
                    ("data", index, *path)
                    for index in indices
                    for path in _bound_paths(rows[index], binding.value_path)
                }
            actual = [operand.path for operand in operands]
            if len(actual) != len(expected) or set(actual) != expected:
                if binding.combine_groups or binding.rollup_prefix is not None:
                    _invalid(
                        "operands must cover every selected group and its rows exactly once."
                    )
                _invalid(
                    "operands must include every row of exactly one declared group, once."
                )
        units: list[object] = []
        if binding.unit_path is not None:
            if has_child_group(binding):
                if operation == "count":
                    _invalid("count does not group child rows.")
                for operand in operands:
                    row = rows[cast(int, operand.path[1])]
                    path = _bound_unit_path(
                        binding.unit_path, binding.value_path, operand.path[2:]
                    )
                    units.append(_bound_value(row, path))
            else:
                for index in indices:
                    row = rows[index]
                    if "*" in binding.unit_path:
                        units.extend(
                            _bound_value(
                                row,
                                _bound_unit_path(
                                    binding.unit_path, binding.value_path, path
                                ),
                            )
                            for path in _bound_paths(row, binding.value_path)
                        )
                    else:
                        units.append(_field(row, binding.unit_path))
        if units and (
            any(not isinstance(unit, str) or not unit.strip() for unit in units)
            or any(unit != units[0] for unit in units)
        ):
            _invalid("group values have unknown or incompatible explicit units.")
        return {
            "query_evidence_id": record.evidence_id,
            "query_call_identity": record.call_identity,
            "value_path": list(binding.value_path),
            "group_by": [list(path) for path in binding.group_by],
            "utc_year_by": [list(path) for path in binding.utc_year_by],
            "groups": [group] if combined_groups is None else combined_groups,
            "leaf_paths": [list(operand.path) for operand in operands],
            "unit": "records" if operation == "count" else units[0] if units else None,
            "population_complete": True,
        }
    scopes = []
    for record in records:
        assert record is not None
        payload = record.payload()
        if (
            record.kind != "calculation"
            or not isinstance(payload, Mapping)
            or not isinstance(payload.get("scope"), Mapping)
        ):
            _invalid(
                "derived bindings require population-verified predecessor calculations."
            )
        scopes.append(payload["scope"])
    selected_share = (
        operation == "percentage"
        and len(scopes) == 2
        and scopes[0].get("group_by") != scopes[1].get("group_by")
    )
    for key in (
        "query_evidence_id",
        "query_call_identity",
        "value_path",
        *(() if selected_share else ("group_by",)),
        "utc_year_by",
        "percentage_sources",
        "unit",
        "population_complete",
        *(("conversion",) if any("conversion" in scope for scope in scopes) else ()),
    ):
        if any(scope.get(key) != scopes[0].get(key) for scope in scopes):
            _invalid("derived operands have incompatible populations, fields or units.")
    if selected_share:
        return _selected_percentage_scope(operands, store, task_id, binding, scopes)
    result = dict(scopes[0])
    # Scope records source membership, while operands preserve arithmetic multiplicity.
    # Shared ancestors must not double their metadata at every derivation depth.
    for field in ("groups", "leaf_paths"):
        result[field] = list(
            {
                json.dumps(item, sort_keys=True): item
                for scope in scopes
                for item in scope[field]
            }.values()
        )
    if operation in ("ratio", "percentage"):
        result["unit"] = "ratio" if operation == "ratio" else "%"
    if operation == "multiply":
        if any(scope.get("unit") is not None for scope in scopes):
            _invalid(
                "numeric multiplication cannot infer unit dimensions; use an explicit conversion."
            )
        result["unit"] = None
    return result


def validate_calculation_binding_evidence(
    task: "PlannedTask",
    requirement_id: str,
    binding: CalculationBinding,
    store: EvidenceStore,
) -> None:
    """Reject inexecutable deferred bindings before their immutable assignment."""
    from general_manager.chat.planned.calculations import (
        CalculationError,
        CalculationOperand,
        calculate,
        calculate_evidence,
    )

    requirement = next(
        req for req in task.requirements if req.requirement_id == requirement_id
    )
    sources = [
        tuple(
            record
            for record in store.for_task(task.task_id)
            if store.is_linked_to(task.task_id, source, record.evidence_id)
        )
        for source in binding.source_requirement_ids
    ]
    if not sources or any(not records for records in sources):
        _invalid("Read concrete evidence for every declared source before binding.")
    if binding.cross_query is not None:
        if requirement.operation != "difference":
            _invalid("cross-query bindings support only difference.")
        position = task.requirements.index(requirement)
        earlier = {item.requirement_id: item for item in task.requirements[:position]}
        if any(
            earlier.get(source) is None
            or earlier[source].kind != "calculation"
            or earlier[source].operation != "sum"
            for source in binding.source_requirement_ids
        ) or any(
            earlier.get(source) is None or earlier[source].kind != "schema"
            for source in binding.cross_query.schema_requirement_ids
        ):
            _invalid(
                "cross-query sources and schema requirements must be earlier declarations in this task."
            )
        if any(
            store.get(source.calculation_evidence_id)
            not in store.for_requirement(
                task.task_id, earlier[source.source_requirement_id]
            )
            for source in binding.cross_query.sources
        ):
            _invalid(
                "cross-query predecessors must satisfy their exact current declared requirements."
            )
        calculate_evidence(
            "cross-query-binding-validation",
            task.task_id,
            "difference",
            [
                CalculationOperand(source.calculation_evidence_id, ("value",))
                for source in binding.cross_query.sources
            ],
            store,
            require_linked=True,
            binding=binding,
        )
        return
    if binding.conversion is not None:
        if requirement.operation != "sum_products" or len(sources) != 1:
            _invalid("conversion bindings require one query source and sum_products.")
        errors = []
        for record in sources[0]:
            if record.kind != "query":
                continue
            try:
                payload = record.payload()
                rows = payload.get("data") if isinstance(payload, Mapping) else None
                if not isinstance(rows, list) or not rows:
                    _invalid("conversion requires observed complete rows.")
                conversion_groups: dict[str, list[int]] = {}
                for index, row in enumerate(rows):
                    conversion_groups.setdefault(
                        json.dumps(group_key(row, binding), sort_keys=True), []
                    ).append(index)
                for indices in conversion_groups.values():
                    assert binding.value_path is not None
                    calculate_evidence(
                        "conversion-binding-validation",
                        task.task_id,
                        "sum_products",
                        [
                            CalculationOperand(
                                record.evidence_id, ("data", index, *path)
                            )
                            for index in indices
                            for path in (
                                binding.value_path,
                                binding.conversion.factor_path,
                            )
                        ],
                        store,
                        require_linked=True,
                        binding=binding,
                    )
            except CalculationError as exc:
                errors.append(str(exc))
            else:
                return
        _invalid(
            errors[-1] if errors else "No current compatible conversion query evidence."
        )
    if binding.value_path is None:
        if any(
            not any(record.kind == "calculation" for record in records)
            for records in sources
        ):
            _invalid("Derived bindings require calculation evidence for every source.")
        if requirement.operation == "percentage" and len(sources) == 2:
            declared = {req.requirement_id: req for req in task.requirements}
            part, total = (declared.get(key) for key in binding.source_requirement_ids)
            if part is None or total is None:
                _invalid("A percentage requires declared sources.")
            if (
                part.operation == total.operation == "sum"
                and part.binding is not None
                and part.binding.group_by
                and total.binding is not None
                and not total.binding.group_by
            ):
                # Summing a group and its population is invalid. Prove every
                # candidate with the actual ordered operation, without selecting
                # a numerator or publishing any of the provisional results.
                groups, totals = sources
                if (
                    len(totals) != 1
                    or len(groups) != len(store.for_requirement(task.task_id, part))
                    or totals != store.for_requirement(task.task_id, total)
                ):
                    _invalid("A group share requires matching sums and one total.")
                denominator = CalculationOperand(totals[0].evidence_id, ("value",))
                seen: set[tuple[str | int, ...]] = set()
                for group in groups:
                    result = calculate_evidence(
                        "binding-validation",
                        task.task_id,
                        "percentage",
                        [
                            CalculationOperand(group.evidence_id, ("value",)),
                            denominator,
                        ],
                        store,
                        require_linked=True,
                        binding=binding,
                    )
                    paths = result.payload()["scope"]["leaf_paths"]
                    if any(tuple(path) in seen for path in paths):
                        _invalid("Group candidates must not repeat source rows.")
                    seen.update(tuple(path) for path in paths)
                return
        # Verify all linked predecessors without publishing a new calculation.
        # The sum is only a numeric/provenance probe, not the requested operation;
        # its operand selection/order remains the executor's responsibility.
        operands = [
            CalculationOperand(record.evidence_id, ("value",))
            for record in {
                record.evidence_id: record
                for records in sources
                for record in records
                if record.kind == "calculation"
            }.values()
        ]
        calculate_evidence(
            "binding-validation",
            task.task_id,
            "sum",
            operands,
            store,
            require_linked=True,
            binding=binding,
        )
        return
    if len(sources) != 1:
        _invalid("A root population binding requires exactly one source requirement.")
    errors = []
    for record in sources[0]:
        if record.kind != "query":
            continue
        try:
            payload = record.payload()
            rows = payload.get("data") if isinstance(payload, Mapping) else None
            if not isinstance(rows, list):
                _invalid("Binding requires a concrete root query population.")
            if requirement.operation == "count":
                calculation_scope(
                    "count",
                    [CalculationOperand(record.evidence_id, ("data",))],
                    store,
                    task.task_id,
                    binding,
                )
                return
            if not rows:
                _invalid("A scalar reduction binding requires observed row values.")
            if binding.selected_groups and has_child_group(binding):
                for paths in selected_child_groups(rows, binding).values():
                    for _, row_index, *leaf_suffix in paths:
                        calculate(
                            "sum",
                            [
                                _bound_value(
                                    rows[cast(int, row_index)], tuple(leaf_suffix)
                                )
                            ],
                        )
            else:
                relevant_rows = (
                    [
                        rows[index]
                        for indices in selected_root_groups(rows, binding).values()
                        for index in indices
                    ]
                    if binding.selected_groups
                    else rows
                )
                for row in relevant_rows:
                    for path in _bound_paths(row, binding.value_path):
                        calculate("sum", [_bound_value(row, path)])
            path_groups: Iterable[list[tuple[str | int, ...]]]
            if has_child_group(binding):
                path_groups = (
                    [paths for _, paths in grouped_rollup_paths(rows, binding)]
                    if binding.combine_groups or binding.rollup_prefix is not None
                    else selected_child_groups(rows, binding).values()
                )
            else:
                path_groups = (
                    [
                        ("data", index, *path)
                        for index in indices
                        for path in _bound_paths(rows[index], binding.value_path)
                    ]
                    for indices in root_reduction_groups(rows, binding)
                )
            for paths in path_groups:
                calculation_scope(
                    str(requirement.operation),
                    [CalculationOperand(record.evidence_id, path) for path in paths],
                    store,
                    task.task_id,
                    binding,
                )
        except CalculationError as exc:
            errors.append(str(exc))
        else:
            if requirement.operation == "sum" and binding.group_by:
                _check_declared_share(task, requirement_id, binding)
            return
    _invalid(
        errors[-1]
        if errors
        else "No compatible query evidence exists for this binding."
    )
