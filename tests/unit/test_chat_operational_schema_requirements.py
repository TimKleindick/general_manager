"""Operational use is an optional presentation annotation on an otherwise unchanged plan."""

import json
from dataclasses import replace

import pytest
from general_manager.chat.planned.contract import PLAN_SCHEMA
from general_manager.chat.planned.validation import (
    PlanValidationError,
    validate_dynamic_children,
    validate_plan,
)


def schema_requirement(**fields):
    return {
        "requirement_id": "schema",
        "kind": "schema",
        "description": "Discover required fields before reading records",
        "operation": None,
        **fields,
    }


def query_requirement(**fields):
    return {
        "requirement_id": "rows",
        "kind": "query",
        "description": "Read eligible records",
        "operation": None,
        **fields,
    }


def task_payload(*requirements, task_id="read", depends_on=()):
    features = ["has_dependency"] if depends_on else []
    if any(item["kind"] == "calculation" for item in requirements):
        features.append("requires_calculation")
    return {
        "task_id": task_id,
        "objective": "Read visible project facts",
        "depends_on": list(depends_on),
        "requirements": list(requirements),
        "completion_criteria": [item["requirement_id"] for item in requirements],
        "routing_features": features,
    }


def _plan(*requirements):
    # Match the JSON roundtrip used for model transport and replay.
    wire = json.dumps({"intent": "read", "tasks": [task_payload(*requirements)]})
    return validate_plan(json.loads(wire))


@pytest.mark.parametrize(
    ("marker", "expected"),
    [
        ({}, False),
        ({"operational_schema": False}, False),
        ({"operational_schema": True}, True),
    ],
)
def test_only_explicit_operational_marker_changes_presentation_intent(marker, expected):
    task = _plan(schema_requirement(**marker), query_requirement()).tasks[0]
    assert task.requirements[0].operational_schema is expected
    assert task.completion_criteria == ("schema", "rows")
    assert [requirement.kind for requirement in task.requirements] == [
        "schema",
        "query",
    ]


def test_planner_contract_advertises_the_optional_boolean():
    schema = PLAN_SCHEMA["properties"]["tasks"]["items"]["properties"]["requirements"][
        "items"
    ]
    assert schema["properties"]["operational_schema"]["type"] == "boolean"
    assert "operational_schema" not in schema["required"]
    assert "definition" in schema["properties"]["operational_schema"]["description"]


@pytest.mark.parametrize("marker", [None, "true", 1, []])
def test_operational_marker_must_be_boolean(marker):
    with pytest.raises(PlanValidationError) as error:
        _plan(schema_requirement(operational_schema=marker), query_requirement())
    assert error.value.path == "$.tasks[0].requirements[0].operational_schema"
    assert "boolean" in error.value.expected


def test_operational_marker_is_not_a_query_property():
    with pytest.raises(PlanValidationError) as error:
        _plan(query_requirement(operational_schema=False))
    assert error.value.path == "$.tasks[0].requirements[0].operational_schema"


@pytest.mark.parametrize(
    "other_requirements",
    [
        (),
        (
            query_requirement(),
            {
                "requirement_id": "sum",
                "kind": "calculation",
                "description": "Derive a total",
                "operation": "sum",
                "binding": None,
            },
        ),
    ],
)
def test_operational_marker_requires_a_query_only_factual_task(other_requirements):
    with pytest.raises(PlanValidationError) as error:
        _plan(schema_requirement(operational_schema=True), *other_requirements)
    assert error.value.path == "$.tasks[0].requirements[0].operational_schema"
    assert "factual" in error.value.expected


def test_dynamic_admission_retains_marker_only_in_valid_factual_tasks():
    parent = _plan(query_requirement()).tasks[0]
    (child,) = validate_dynamic_children(
        parent,
        {
            "children": [
                task_payload(
                    schema_requirement(operational_schema=True),
                    query_requirement(),
                    task_id="child",
                    depends_on=("read",),
                )
            ]
        },
        (parent,),
    )
    assert child.requirements[0].operational_schema is True
    assert child.parent_id == parent.task_id
    invalid = replace(
        child, requirements=child.requirements[:1], completion_criteria=("schema",)
    )
    with pytest.raises(PlanValidationError) as error:
        validate_dynamic_children(parent, {"children": []}, (parent, invalid))
    assert error.value.path.endswith(".requirements[0].operational_schema")
