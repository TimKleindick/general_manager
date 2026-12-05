"""Declared evidence fields and sorting cannot be substituted by a proxy."""

from __future__ import annotations

import pytest

from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    EvidenceStore,
    canonical_call_identity,
)
from general_manager.chat.planned.validation import PlanValidationError, validate_plan


def _plan(*, binding_kind="query", binding=None):
    if binding is None:
        binding = {"manager": "Project", "field": "createdAt", "direction": "DESC"}
    requirement = {
        "requirement_id": "creation",
        "kind": binding_kind,
        "description": "Most recent actual creation time.",
        "operation": None,
        "query_field": binding,
    }
    return {
        "intent": "read",
        "tasks": [
            {
                "task_id": "root",
                "objective": "Find the most recently created project.",
                "depends_on": [],
                "requirements": [requirement],
                "completion_criteria": ["creation"],
                "routing_features": [],
            }
        ],
    }


def _query_result(
    *, manager="Project", fields=None, primary="createdAt", direction="DESC", data=None
):
    fields = ["id", "createdAt"] if fields is None else fields
    data = [{"id": 5, "createdAt": "2026-03-01T10:21:00Z"}] if data is None else data
    identity = canonical_call_identity(
        "query",
        {
            "manager": manager,
            "fields": fields,
            "arguments": {
                "orderBy": [
                    {"field": primary, "direction": direction},
                    {"field": "id", "direction": "DESC"},
                ]
            },
        },
    )
    return EvidenceRecord.create(
        "root:query:1",
        "root",
        "query",
        identity,
        None,
        {"data": data, "complete": True},
    )


@pytest.mark.parametrize(
    ("case", "allowed"),
    [
        ({}, True),
        ({"manager": "Customer"}, False),
        ({"fields": ["id", "modifiedAt"], "primary": "modifiedAt"}, False),
        ({"fields": ["id"], "primary": "id"}, False),
        ({"primary": "id"}, False),  # Right field read but wrong ordering.
        ({"direction": "ASC"}, False),
        ({"data": [{"id": 5}]}, False),
        ({"data": [{"id": 5, "createdAt": None}]}, False),
        ({"data": [{"id": 5, "createdAt": {"not": "scalar"}}]}, False),
        ({"data": []}, True),  # A genuinely complete empty matching read is evidence.
    ],
)
def test_exact_declared_field_and_sort_are_required_for_evidence(case, allowed):
    (requirement,) = validate_plan(_plan()).tasks[0].requirements
    record = _query_result(**case)
    store = EvidenceStore()
    store.add(record)
    assert store.can_link(requirement, record) is allowed
    if allowed:
        store.link("root", requirement, record.evidence_id)
        assert store.for_requirement("root", requirement) == (record,)


def test_field_only_binding_does_not_require_a_sorting_direction():
    plan = _plan(binding={"manager": "Project", "field": "createdAt"})
    (requirement,) = validate_plan(plan).tasks[0].requirements
    record = _query_result(primary="id")
    assert EvidenceStore().can_link(requirement, record)


@pytest.mark.parametrize(
    ("kind", "binding"),
    [
        ("path", {"manager": "Project", "field": "createdAt"}),
        ("query", {"manager": "Project", "field": "project.createdAt"}),
        ("query", {"manager": "Project", "field": "createdAt", "direction": "DOWN"}),
        ("query", {"manager": "Project", "field": "createdAt", "unexpected": True}),
    ],
)
def test_invalid_query_field_bindings_are_rejected(kind, binding):
    with pytest.raises(PlanValidationError):
        validate_plan(_plan(binding_kind=kind, binding=binding))
