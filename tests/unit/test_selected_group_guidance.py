"""Explicit user scope drives the action, independent of row order or missing data."""

import asyncio
from dataclasses import replace
from decimal import Decimal
import json

import pytest

from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    canonical_call_identity,
)
from general_manager.chat.planned.models import CalculationBinding, EvidenceRequirement
from general_manager.chat.planned.scheduler import (
    _executor_messages,
    _parse_action_with_feedback,
)
from tests.unit.test_chat_planned_scheduler import _task
from tests.unit.test_chat_planned_tool_feedback import (
    _runner,
    _record_rounds,
    _reference,
)


def _fixture(basis, *, reverse=False, feb_load=0, wrong_scope=False):
    facts = [
        ("actual", "Jan", 110, 100),
        ("actual", "Feb", feb_load, 300),
        ("approved", "Jan", 100, 100),
        ("approved", "Feb", 240, 300),
    ]
    points = [
        {"basis": b, "period": month, "measure": metric, "hours": value, "unit": "h"}
        for b, month, load, capacity in facts
        for metric, value in (("load", load), ("capacity", capacity))
    ]
    if reverse:
        points.reverse()
    rows = [
        {"site": "X", "id": "A", "year": 2031, "values": points},
        {
            "site": "Y",
            "id": "A",
            "year": 2031,
            "values": [dict(p, hours=13) for p in points],
        },
    ]
    if wrong_scope:
        points[:] = [
            p
            for p in points
            if (p["basis"], p["period"], p["measure"]) != (basis, "Feb", "capacity")
        ]
    if reverse:
        rows.reverse()
    intent = f"Use {basis} for A at X, Jan and Feb 2031. Report total load, available hours and utilization."
    query = EvidenceRequirement("read", "query", "Read both bases with units", None)
    requests = []
    requirements = [query]
    for metric in ("load", "capacity"):
        requirements.append(
            EvidenceRequirement(
                metric,
                "calculation",
                f"Sum {metric} for {basis}",
                "sum",
                binding_required=True,
            )
        )
        binding = CalculationBinding(
            ("read",),
            ("values", "*", "hours"),
            (
                ("site",),
                ("id",),
                ("year",),
                ("values", "*", "basis"),
                ("values", "*", "measure"),
                ("values", "*", "period"),
            ),
            ("values", "*", "unit"),
            selected_groups=tuple(
                ("X", "A", 2031, basis, metric, month) for month in ("Jan", "Feb")
            ),
            combine_groups=True,
        )
        requests.append(
            dict(
                requirement_id=metric,
                query_evidence_id="q",
                binding=binding.as_mapping(),
            )
        )
    requirements.append(
        EvidenceRequirement(
            "share",
            "calculation",
            "Ratio of totals",
            "percentage",
            CalculationBinding(("load", "capacity"), None),
            binding_required=True,
        )
    )
    task = replace(
        _task("t"),
        objective=intent,
        requirements=tuple(requirements),
        completion_criteria=tuple(r.requirement_id for r in requirements),
        routing_features=("requires_calculation",),
    )
    runner = _runner(lambda *_: None, tasks=[task])
    runner.prepared.user_text = intent
    runner.evidence.add(
        EvidenceRecord.create(
            "q",
            "t",
            "query",
            canonical_call_identity(
                "query",
                {
                    "manager": "Ledger",
                    "fields": [
                        "site",
                        "id",
                        "year",
                        {"values": ["basis", "period", "measure", "hours", "unit"]},
                    ],
                },
            ),
            {},
            dict(data=rows, total_count=len(rows), has_more=False, complete=True),
        ),
        requirement=query,
    )
    return runner, {"action": "calculate_groups", "requests": requests}


def _step(monkeypatch, runner, action):
    _record_rounds(monkeypatch, [action])
    return asyncio.run(runner._execute_one_pass(runner.runtimes["t"], ()))


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    ("basis", "feb_load", "totals", "expected"),
    [
        ("actual", 0, (110, 400), "27.5"),
        ("approved", 0, (340, 400), "85"),
        ("approved", None, (340, 400), "85"),
    ],
)
def test_weighted_totals_by_requested_basis(
    monkeypatch, reverse, basis, feb_load, totals, expected
):
    runner, action = _fixture(basis, reverse=reverse, feb_load=feb_load)
    assert _step(monkeypatch, runner, action) is None
    _, load, capacity = runner.evidence.records
    assert tuple(r.payload()["value"] for r in (load, capacity)) == totals
    for record, metric in ((load, "load"), (capacity, "capacity")):
        scope = record.payload()["scope"]
        assert scope["groups"] == [
            ["X", "A", 2031, basis, metric, month] for month in ("Jan", "Feb")
        ]
        assert len(scope["leaf_paths"]) == 2 and scope["unit"] == "h"
    ratio = dict(
        action="calculate",
        requirement_id="share",
        operation="percentage",
        operands=[
            dict(evidence_id=r.evidence_id, path=["value"]) for r in (load, capacity)
        ],
    )
    assert _step(monkeypatch, runner, ratio) is None
    assert Decimal(runner.evidence.records[-1].payload()["value"]) == Decimal(expected)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("missing", ["load", "capacity"])
def test_missing_requested_value_or_wrong_denominator_scope_cannot_borrow(
    monkeypatch, reverse, missing
):
    runner, action = _fixture(
        "actual",
        reverse=reverse,
        feb_load=None if missing == "load" else 0,
        wrong_scope=missing == "capacity",
    )
    stored = runner.evidence.records
    assert _step(monkeypatch, runner, action) == "provider_failed"
    assert (
        runner.runtimes["t"].action_validation_error["code"]
        == "invalid_calculation_binding"
    )
    assert runner.evidence.records == stored


def test_group_example_is_conditional_parseable_and_never_selects_evidence():
    from general_manager.chat.planned.evidence import EvidenceStore

    runner, _ = _fixture("actual")
    task = runner.runtimes["t"].task
    before = runner.evidence.records

    def context(store):
        return _reference(_executor_messages(task.objective, task, store))

    empty = context(EvidenceStore())
    pending = context(runner.evidence)

    def groups(ref):
        return [
            x for x in ref["valid_action_examples"] if x["action"] == "calculate_groups"
        ]

    assert groups(empty) == []
    assert pending["task"] == empty["task"]
    assert runner.evidence.records == before
    (example,) = groups(pending)
    assert _parse_action_with_feedback(json.dumps(example)) == (example, None)
    (req,) = example["requests"]
    binding = CalculationBinding.from_mapping(req["binding"])
    assert binding.selected_groups and "*" in binding.value_path
    assert any("*" in path for path in binding.group_by)
    assert not binding.combine_groups
    assert all(len(k) == len(binding.group_by) for k in binding.selected_groups)
    assert req["query_evidence_id"] != before[0].evidence_id
    assert not any(
        name in json.dumps(example) for name in ("actual", "approved", "Jan", "Feb")
    )
    assert all(
        item["binding_validated"] is False for item in pending["deferred_calculations"]
    )
    assert all(
        t["binding"] is None
        for t in pending["task"]["requirements"]
        if t["requirement_id"] in ("capacity", "load")
    )
