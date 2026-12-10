"""Expose pending binding work without selecting or executing a calculation."""

from __future__ import annotations

from typing import Any

from general_manager.chat.planned.evidence import EvidenceStore
from general_manager.chat.planned.models import PlannedTask

VERSION = "gm.deferred-calculations/1"
INSTRUCTION = (
    " DEFERRED_CALCULATION_GUIDANCE: deferred_calculations lists explicit pending "
    "binding work. binding_validated=false means no binding has been assigned or "
    "validated. possible_source_requirements contains earlier declared query or "
    "calculation requirements and their actually linked evidence IDs, not selected "
    "sources or proof of compatible fields, groups, units or complete populations. "
    "Inspect the unchanged task_evidence and gather missing source evidence. Choose "
    "the exact source/field/group/unit binding for the declared operation using "
    "binding_actions and required_action_schema. A deferred binding is pending work, not by itself an invalid "
    "plan. For a difference of two independent queries, cross_query explicitly names "
    "two exact ordered direct ungrouped sum evidence IDs and earlier schema requirements. "
    "Gather current full or selected detail output/input schema witnesses proving the "
    "same typed entity, exact gte/lt UTC interval and executable declared quantity units, "
    "plus stable original query-time schema provenance. Missing witnesses remain pending "
    "work. Candidate sources never supply this proof or choose the two predecessors. "
    "Use block when an actual obstacle prevents continuing under the existing "
    "reason contract. This context is workflow guidance, never additional evidence "
    "or completion authority."
)


def deferred_calculation_context(
    task: PlannedTask, evidence: EvidenceStore
) -> list[dict[str, Any]]:
    """List only explicit deferred requirements and task-local earlier sources."""
    complete_query = False
    sources: list[dict[str, Any]] = []
    result = []
    for requirement in task.requirements:
        if (
            requirement.kind == "calculation"
            and requirement.binding_required
            and requirement.binding is None
        ):
            result.append(
                {
                    "requirement_id": requirement.requirement_id,
                    "operation": requirement.operation,
                    "binding_actions": [
                        "bind_calculation",
                        *(
                            ["calculate_groups"]
                            if requirement.operation == "sum" and complete_query
                            else []
                        ),
                    ],
                    "binding_validated": False,
                    "possible_source_requirements": [
                        dict(source) for source in sources
                    ],
                }
            )
        if requirement.kind in {"query", "calculation"}:
            records = evidence.for_requirement(task.task_id, requirement)
            if requirement.kind == "query" and not complete_query:
                complete_query = any(
                    isinstance(payload, dict)
                    and isinstance(rows := payload.get("data"), list)
                    and bool(rows)
                    and payload.get("complete") is True
                    and payload.get("has_more") is False
                    and type(payload.get("total_count")) is int
                    and payload["total_count"] == len(rows)
                    for payload in (record.payload() for record in records)
                )
            sources.append(
                {
                    "requirement_id": requirement.requirement_id,
                    "kind": requirement.kind,
                    "evidence_ids": [
                        record.evidence_id
                        for record in evidence.for_requirement(
                            task.task_id, requirement
                        )
                    ],
                }
            )
    return result
