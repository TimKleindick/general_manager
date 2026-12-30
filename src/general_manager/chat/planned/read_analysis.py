"""Translate catalogued reductions into ordinary, bound calculation actions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from general_manager.chat.planned.group_actions import expand_group_calculations
from general_manager.chat.planned.models import CalculationBinding

if TYPE_CHECKING:
    from general_manager.chat.planned.evidence import EvidenceStore
    from general_manager.chat.planned.models import PlannedTask

Path = tuple[str, ...]


@dataclass(frozen=True)
class GroupSum:
    """Group a complete query by typed fields, optionally selecting exact keys."""

    key: str
    description: str
    source: int
    path: Path
    unit: Path | None = None
    by: tuple[Path, ...] = ()
    groups: tuple[tuple[str | int, ...], ...] = ()
    combine: bool = False
    prefix: int | None = None

    def binding(self) -> CalculationBinding:
        return CalculationBinding(
            (f"read_{self.source}",),
            self.path,
            self.by,
            self.unit,
            selected_groups=self.groups,
            combine_groups=self.combine,
            rollup_prefix=self.prefix,
        )


@dataclass(frozen=True)
class Comparison:
    """Calculate from two individually resolved predecessors in declared order."""

    key: str
    description: str
    operation: Literal["difference", "percentage", "ratio"]
    left: str
    right: str

    def binding(self) -> CalculationBinding:
        return CalculationBinding((self.left, self.right), None)


Measure = GroupSum | Comparison


def calculation_requirements(measures: tuple[Measure, ...]) -> list[dict[str, Any]]:
    if len(measures) > 32 or not all(
        isinstance(m, (GroupSum, Comparison)) for m in measures
    ):
        msg = "Expected at most 32 registered measures."
        raise ValueError(msg)
    return [
        {
            "requirement_id": m.key,
            "kind": "calculation",
            "description": m.description,
            "operation": "sum" if isinstance(m, GroupSum) else m.operation,
            "binding": m.binding().as_mapping(),
        }
        for m in measures
    ]


def calculation_actions(
    task: PlannedTask, measure: Measure, store: EvidenceStore
) -> tuple[dict[str, object], ...]:
    """Never infer an operand from a row number or choose between groups."""

    requirements = {r.requirement_id: r for r in task.requirements}

    def source(key: str) -> str:
        (record,) = store.for_requirement(task.task_id, requirements[key])
        return record.evidence_id

    if isinstance(measure, GroupSum):
        groups = expand_group_calculations(
            task,
            [
                {
                    "requirement_id": measure.key,
                    "query_evidence_id": source(f"read_{measure.source}"),
                }
            ],
            store,
        )
        return tuple(action for _, action in groups)
    return (
        {
            "action": "calculate",
            "requirement_id": measure.key,
            "operation": measure.operation,
            "operands": [
                {"evidence_id": source(name), "path": ["value"]}
                for name in (measure.left, measure.right)
            ],
        },
    )
