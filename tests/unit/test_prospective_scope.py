"""Prospective scope instructions and deterministic binding/coverage controls.

Scripted decisions below exercise what the validator permits, not model behavior.
"""

import pytest

from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    canonical_call_identity,
)
from general_manager.chat.planned.evidence_selection import covers_requirement
from general_manager.chat.planned.models import CalculationBinding
from general_manager.chat.planned.planner import _request_messages
from general_manager.chat.planned.validation import validate_plan
from tests.unit.test_chat_planned_tool_feedback import _runner
from tests.unit.test_selected_group_guidance import _step


@pytest.mark.parametrize("correction", [False, True])
def test_planner_explains_commitment_before_group_keys_are_observed(correction):
    messages = _request_messages(
        "Compare the requested totals", [], {}, correction=correction
    )
    system = messages[0].content
    assert "Omitting selected_groups commits to every observed group" in system
    assert "use binding=null even when field names are known" in system
    assert "all requested groups" in system
    assert "never infer scope from row order" in system
    assert "calculate_groups" in system


def _ledger(intent, rows):
    (task,) = validate_plan(
        {
            "intent": "read",
            "tasks": [
                {
                    "task_id": "t",
                    "objective": intent,
                    "depends_on": [],
                    "requirements": [
                        dict(
                            requirement_id="q",
                            kind="query",
                            description="Complete ledger",
                            operation=None,
                        ),
                        dict(
                            requirement_id="s",
                            kind="calculation",
                            description=intent,
                            operation="sum",
                            binding=None,
                        ),
                    ],
                    "completion_criteria": ["q", "s"],
                    "routing_features": ["requires_calculation"],
                }
            ],
        }
    ).tasks
    runner = _runner(lambda *_: None, tasks=[task])
    runner.prepared.user_text = intent
    runner.evidence.add(
        EvidenceRecord.create(
            "ledger",
            "t",
            "query",
            canonical_call_identity(
                "query", {"manager": "Ledger", "fields": list(rows[0])}
            ),
            {},
            dict(data=rows, total_count=len(rows), has_more=False, complete=True),
        ),
        requirement=task.requirements[0],
    )
    return runner


def _apply(monkeypatch, runner, binding):
    return _step(
        monkeypatch,
        runner,
        dict(
            action="calculate_groups",
            requests=[
                dict(
                    requirement_id="s",
                    query_evidence_id="ledger",
                    binding=binding.as_mapping(),
                )
            ],
        ),
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    ("intent", "requested"),
    [
        ("Actual totals only", ("actual",)),
        ("Compare actual and approved totals", ("actual", "approved")),
        ("Report every basis separately", ()),
    ],
)
def test_scoped_and_all_group_coverage(monkeypatch, reverse, intent, requested):
    rows = [
        dict(machine="M", basis=basis, amount=amount, unit="h")
        for basis, amount in (
            ("approved", 5),
            ("actual", 0),
            ("approved", 8),
            ("actual", 7),
        )
    ]
    if reverse:
        rows.reverse()
    runner = _ledger(intent, rows)
    selected = tuple(("M", name) for name in requested)
    binding = CalculationBinding(
        ("q",),
        ("amount",),
        (("machine",), ("basis",)),
        ("unit",),
        selected_groups=selected,
    )
    assert _apply(monkeypatch, runner, binding) is None
    req = runner.runtimes["t"].task.requirements[1]
    assert req.binding == binding
    _, *records = runner.evidence.records
    assert covers_requirement(runner.evidence, "t", req, records)
    assert not covers_requirement(runner.evidence, "t", req, records[:-1])
    totals = {}
    for record in records:
        payload = record.payload()
        scope = payload["scope"]
        ((machine, basis),) = scope["groups"]
        assert machine == "M" and scope["unit"] == "h" and len(scope["leaf_paths"]) == 2
        totals[basis] = payload["value"]
    assert totals == (
        {"actual": 7} if requested == ("actual",) else {"actual": 7, "approved": 13}
    )


@pytest.mark.parametrize(
    "requested", [("actual",), ("absent",), ("actual", "approved"), ()]
)
def test_unknown_or_partial_requested_group_cannot_disappear(monkeypatch, requested):
    rows = [
        dict(basis=b, amount=v)
        for b, v in (("approved", 5), ("actual", 8), ("actual", None))
    ]
    runner = _ledger(f"Report {requested or 'every basis'} in full", rows)
    binding = CalculationBinding(
        ("q",),
        ("amount",),
        (("basis",),),
        selected_groups=tuple((k,) for k in requested),
    )
    before = runner.evidence.records
    assert _apply(monkeypatch, runner, binding) == "provider_failed"
    runtime = runner.runtimes["t"]
    assert runtime.action_validation_error["code"] == "invalid_calculation_binding"
    assert (
        runtime.task.requirements[1].binding is None
        and runner.evidence.records == before
    )


def test_commercial_region_and_utc_year_keep_every_shipment(monkeypatch):
    rows = [
        dict(region=r, shippedAt=d, mass=q, unit="kg")
        for r, d, q in (
            ("East", "2031-04-02", 41),
            ("North", "2031-12-31", 7),
            ("North", "2032-01-01T00:15:00+01:00", 5),
            ("North", "2032-01-02", 53),
        )
    ]
    runner = _ledger("Shipped mass in North for UTC year 2031", rows)
    binding = CalculationBinding(
        ("q",),
        ("mass",),
        (("region",),),
        ("unit",),
        (("shippedAt",),),
        selected_groups=(("North", 2031),),
    )
    assert _apply(monkeypatch, runner, binding) is None
    _, record = runner.evidence.records
    assert record.payload()["value"] == 12
    assert record.payload()["scope"]["unit"] == "kg"
    assert record.payload()["scope"]["leaf_paths"] == [
        ["data", 1, "mass"],
        ["data", 2, "mass"],
    ]
