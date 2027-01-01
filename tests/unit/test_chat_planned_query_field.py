"""Declared evidence fields and sorting cannot be substituted by a proxy."""

from __future__ import annotations

from dataclasses import replace

import pytest

from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    EvidenceStore,
    canonical_call_identity,
)
from general_manager.chat.planned.evidence_selection import requirement_coverage
from general_manager.chat.planned.models import QueryFieldBinding
from general_manager.chat.planned.validation import (
    PlanValidationError,
    validate_dynamic_children,
    validate_plan,
)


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
    *,
    manager="Project",
    fields=None,
    primary="createdAt",
    direction="DESC",
    primary_term=None,
    singleton=False,
    data=None,
    complete=True,
):
    fields = ["id", "createdAt"] if fields is None else fields
    data = [{"id": 5, "createdAt": "2026-03-01T10:21:00Z"}] if data is None else data
    first = (
        {"field": primary, "direction": direction}
        if primary_term is None
        else primary_term
    )
    order = first if singleton else [first, {"field": "id", "direction": "DESC"}]
    identity = canonical_call_identity(
        "query", {"manager": manager, "fields": fields, "arguments": {"orderBy": order}}
    )
    return EvidenceRecord.create(
        "root:query:1",
        "root",
        "query",
        identity,
        None,
        {"data": data, "complete": complete},
    )


@pytest.mark.parametrize(
    ("case", "allowed"),
    [
        ({}, True),
        ({"fields": ["id", {"field": "createdAt"}]}, True),
        ({"fields": [{"field": "createdAt", "arguments": {}, "fields": None}]}, True),
        ({"fields": [{"createdAt": None}]}, True),
        ({"fields": [{"field": "project", "fields": ["createdAt"]}]}, False),
        ({"fields": [{"project": ["createdAt"]}]}, False),
        ({"fields": [{"field": "createdAt", "fields": ["id"]}]}, False),
        ({"fields": [{"field": "createdAt", "arguments": []}]}, False),
        ({"fields": [{"field": "createdAt", "extra": True}]}, False),
        ({"fields": [True]}, False),
        ({"fields": "createdAt"}, False),
        ({"manager": "Customer"}, False),
        ({"fields": ["id", "modifiedAt"], "primary": "modifiedAt"}, False),
        ({"fields": ["id"], "primary": "id"}, False),
        ({"primary": "id"}, False),  # Right field read but wrong ordering.
        ({"direction": "ASC"}, False),
        ({"data": [{"id": 5}]}, False),
        ({"data": [{"id": 5, "createdAt": None}]}, False),
        ({"data": [{"id": 5, "createdAt": {"not": "scalar"}}]}, False),
        ({"data": []}, True),  # A genuinely complete empty matching read is evidence.
        ({"data": [], "complete": False}, False),
        ({"data": {"createdAt": "not rows"}}, False),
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


@pytest.mark.parametrize("singleton", [False, True])
@pytest.mark.parametrize(
    ("direction", "term", "allowed"),
    [
        ("ASC", {"field": "createdAt"}, True),
        ("ASC", {"field": "createdAt", "direction": "ASC"}, True),
        ("ASC", {"field": "createdAt", "direction": None}, False),
        ("ASC", {"field": "createdAt", "extra": True}, False),
        ("ASC", "createdAt", False),
        ("DESC", {"field": "createdAt"}, False),
        ("DESC", {}, False),
        ("DESC", [], False),
        ("DESC", {"field": "createdAt", "direction": "DESC"}, True),
        ("DESC", {"field": "modifiedAt", "direction": "DESC"}, False),
    ],
)
def test_primary_order_uses_effective_direction(direction, term, allowed, singleton):
    plan = _plan(
        binding={"manager": "Project", "field": "createdAt", "direction": direction}
    )
    (requirement,) = validate_plan(plan).tasks[0].requirements
    assert (
        EvidenceStore().can_link(
            requirement, _query_result(primary_term=term, singleton=singleton)
        )
        is allowed
    )


@pytest.mark.parametrize(
    "identity",
    ["invalid JSON", "[]", '{"name":"find_path"}', '{"name":"query","args":[]}'],
)
def test_a_binding_requires_recoverable_query_arguments(identity):
    (requirement,) = validate_plan(_plan()).tasks[0].requirements
    malformed = replace(_query_result(), call_identity=identity)
    assert not EvidenceStore().can_link(requirement, malformed)


def test_missing_criterion_is_explained_when_a_proxy_is_selected():
    (requirement,) = validate_plan(_plan()).tasks[0].requirements
    store = EvidenceStore()
    proxy = store.add(_query_result(fields=["id"], primary="id"))
    assert requirement_coverage(store, "root", requirement, [proxy]) == (
        False,
        {
            "requirement_id": "creation",
            "kind": "query",
            "code": "missing_selected_evidence",
            "query_field": {
                "manager": "Project",
                "field": "createdAt",
                "direction": "DESC",
            },
        },
    )


def test_unordered_binding_round_trips_without_an_explicit_direction():
    supplied = {"manager": "Project", "field": "createdAt"}
    assert QueryFieldBinding.from_mapping(supplied).as_mapping() == supplied


@pytest.mark.parametrize("kind", ["path", "query"])
def test_dynamic_admission_revalidates_runtime_field_bindings(kind):
    (parent,) = validate_plan(_plan()).tasks
    (requirement,) = parent.requirements
    invalid = replace(
        requirement,
        kind=kind,
        query_field=object() if kind == "query" else requirement.query_field,
    )
    parent = replace(parent, requirements=(invalid,))
    with pytest.raises(PlanValidationError) as error:
        validate_dynamic_children(parent, {"children": []}, ())
    assert error.value.path == "$.requirements[0].query_field"


@pytest.mark.parametrize(
    ("fields", "data", "expected"),
    [
        ([{"owner": ["code"]}], [{"owner": {"code": "p"}}], True),
        ([{"field": "owner", "fields": ["code"]}], [{"owner": {"code": "p"}}], True),
        ([{"owner": ["code"]}], [], True),
        (["code"], [{"code": "p", "owner": {"code": "p"}}], False),
        ([{"other": ["code"]}], [{"owner": {"code": "p"}}], False),
        ([{"owner": ["name"]}], [{"owner": {"code": "p"}}], False),
        ([{"owner": ["code"]}], [{"code": "p"}], False),
        ([{"owner": ["code"]}], [{"owner": {"code": None}}], False),
        ([{"owner": ["code"]}], [{"owner": {"code": "p"}}, {"owner": {}}], False),
        ([{"owner": ["code"]}], [{"owner": [{"code": "p"}]}], False),
        ([{"owner": ["code"], "other": []}], [{"owner": {"code": "p"}}], False),
        (
            [{"field": "owner", "fields": ["code"], "arguments": False}],
            [{"owner": {"code": "p"}}],
            False,
        ),
    ],
)
def test_one_exact_related_scalar_must_be_declared_selected_and_returned(
    fields, data, expected
):
    binding = {"manager": "Project", "relation": "owner", "field": "code"}
    (requirement,) = validate_plan(_plan(binding=binding)).tasks[0].requirements
    assert requirement.query_field.as_mapping() == binding
    assert (
        EvidenceStore().can_link(requirement, _query_result(fields=fields, data=data))
        is expected
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"direction": "ASC"},
        {"relation": ""},
        {"relation": None},
        {"relation": "owner.team"},
        {"relation": []},
        {"relation": False},
    ],
)
def test_related_field_cannot_claim_a_direct_sort_or_unbounded_relation(changes):
    binding = {"manager": "Project", "field": "code", "relation": "owner"}
    with pytest.raises(PlanValidationError):
        validate_plan(_plan(binding={**binding, **changes}))
