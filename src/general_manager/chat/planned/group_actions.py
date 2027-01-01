"""Expand explicitly selected complete queries into ordinary bound group sums."""

from collections.abc import Mapping, Sequence
from typing import NoReturn

from general_manager.chat.planned.calculation_scope import (
    QueryInputs,
    has_child_group,
    root_reduction_groups,
)
from general_manager.chat.planned.calculations import CalculationError
from general_manager.chat.planned.evidence import EvidenceStore
from general_manager.chat.planned.models import PlannedTask


class GroupCalculationError(CalculationError):
    """Identify the explicit request that cannot supply complete group sums."""

    def __init__(self, request_index: int, message: str) -> None:
        super().__init__(message)
        self.request_index = request_index


def _invalid(message: str) -> NoReturn:
    raise CalculationError(message)


def expand_group_calculations(
    task: PlannedTask,
    requests: Sequence[Mapping[str, object]],
    store: EvidenceStore,
    *,
    inputs: QueryInputs | None = None,
) -> tuple[tuple[int, dict[str, object]], ...]:
    """Generate exact paths; the existing calculator must validate every result.

    No evidence or binding is assigned here. Distinct declared requirements
    bound the request count, and complete observed rows bound the group count.
    """
    inputs = inputs or QueryInputs()
    actions: list[tuple[int, dict[str, object]]] = []
    for request_index, request in enumerate(requests):
        try:
            requirement_index = next(
                (
                    index
                    for index, item in enumerate(task.requirements)
                    if item.requirement_id == request["requirement_id"]
                ),
                None,
            )
            if requirement_index is None:
                _invalid("Select a declared calculation requirement of this task.")
            requirement = task.requirements[requirement_index]
            binding = requirement.binding
            if (
                requirement.kind != "calculation"
                or requirement.operation != "sum"
                or binding is None
                or not binding.value_path
                or len(binding.source_requirement_ids) != 1
                or binding.conversion is not None
                or binding.cross_query is not None
            ):
                _invalid(
                    "calculate_groups requires an already bound ordinary direct query sum."
                )
            source_id = binding.source_requirement_ids[0]
            if not any(
                source.requirement_id == source_id and source.kind == "query"
                for source in task.requirements[:requirement_index]
            ):
                _invalid("The sole bound source must be an earlier query requirement.")
            query_id = request["query_evidence_id"]
            record = store.get(query_id) if isinstance(query_id, str) else None
            if (
                record is None
                or record.kind != "query"
                or record.task_id != task.task_id
                or not store.is_linked_to(task.task_id, source_id, record.evidence_id)
            ):
                _invalid(
                    "Select task-owned query evidence linked to the exact bound source."
                )
            payload = inputs.payload(record)
            rows = payload.get("data") if isinstance(payload, Mapping) else None
            if (
                not isinstance(rows, list)
                or not rows
                or payload.get("complete") is not True
                or payload.get("has_more") is not False
                or type(payload.get("total_count")) is not int
                or payload["total_count"] != len(rows)
            ):
                _invalid(
                    "Group sums require a nonempty verified complete root query population."
                )
            if has_child_group(binding):
                if "*" not in binding.value_path:
                    _invalid("child grouping requires a value in the same child list.")
                anchor_length = binding.value_path.index("*") + 3
                children = inputs.children(record, rows, binding)
                operand_sets = (
                    [[list(path) for path in paths] for _, paths in children.partitions]
                    if binding.combine_groups or binding.rollup_prefix is not None
                    else [
                        [list(paths[0][:anchor_length])]
                        for paths in children.groups.values()
                    ]
                )
            else:
                operand_sets = [
                    [["data", indices[0]]]
                    if "*" in binding.value_path
                    else [
                        ["data", row_index, *binding.value_path]
                        for row_index in indices
                    ]
                    for indices in root_reduction_groups(rows, binding)
                ]
            for paths in operand_sets:
                actions.append(
                    (
                        request_index,
                        {
                            "action": "calculate",
                            "requirement_id": requirement.requirement_id,
                            "operation": "sum",
                            "operands": [
                                {
                                    "evidence_id": record.evidence_id,
                                    "path": path,
                                }
                                for path in paths
                            ],
                        },
                    )
                )
        except (CalculationError, KeyError, TypeError, ValueError) as exc:
            raise GroupCalculationError(request_index, str(exc)) from exc
    return tuple(actions)
