"""Distinguish combining nested periods from selecting scalar parent totals."""

import asyncio
from dataclasses import replace
import json

import pytest

from general_manager.chat.planned.action_contract import executor_action_schema
from general_manager.chat.planned.contract import PLAN_SCHEMA
from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    canonical_call_identity,
)
from general_manager.chat.planned.evidence_selection import covers_requirement
from general_manager.chat.planned.models import EvidenceRequirement
from general_manager.chat.planned.scheduler import _parse_action_with_feedback
from tests.unit.test_chat_planned_scheduler import _task
from tests.unit.test_chat_planned_tool_feedback import (
    _record_rounds,
    _runner,
    _reference,
)


def selection():
    return dict(
        source_requirement_ids=["observed"],
        value_path=["entries", "*", "time", "value"],
        unit_path=["entries", "*", "time", "unit"],
        group_by=[["facility", "code"]],
        selected_groups=[["west"], ["east"]],
        combine_groups=True,
    )


def command(binding, action):
    if action == "bind_calculation":
        return dict(action=action, requirement_id="combined", binding=binding)
    return dict(
        action=action,
        requests=[
            dict(requirement_id="combined", query_evidence_id="q", binding=binding)
        ],
    )


@pytest.mark.parametrize("action", ["bind_calculation", "calculate_groups"])
def test_parent_only_combination_stays_invalid_and_explains_child_keys(action):
    binding = selection()
    parsed, error = _parse_action_with_feedback(json.dumps(command(binding, action)))
    assert parsed is None and error["code"] == "invalid_calculation_binding"
    assert error["path"] == (
        "$.binding" if action == "bind_calculation" else "$.requests[0].binding"
    )
    detail = error.get("detail", "")
    for part in ("child", "group_by", "selected_groups", "period"):
        assert part in detail
    assert "west" not in detail and "entries" not in detail
    for schema in (PLAN_SCHEMA, executor_action_schema(bind_group_sums=True)):
        assert detail in json.dumps(schema)
    # Ordinary per-parent sums and flat combined totals retain their original shapes.
    for b in (
        dict(binding, combine_groups=False),
        dict(binding, value_path=["time", "value"], unit_path=["time", "unit"]),
    ):
        cmd = command(b, action)
        assert _parse_action_with_feedback(json.dumps(cmd)) == (cmd, None)


@pytest.mark.parametrize(
    "case",
    ["normal", "reverse", "wrong_period", "excluded", "null", "mixed_units", "partial"],
)
def test_combined_periods_across_entities(monkeypatch, case):
    def facility(code, march, april):
        entries = [
            dict(period=month, time=dict(value=x, unit="hour"))
            for month, x in [("2032-02", 600), ("2032-03", march), ("2032-04", april)]
        ]
        return dict(facility=dict(code=code), entries=entries)

    rows = [facility("west", 8, 0), facility("south", 999, 998), facility("east", 7, 5)]
    last = rows[-1]["entries"][-1]
    if case == "reverse":
        rows.reverse()
        for row in rows:
            row["entries"].reverse()
    if case == "wrong_period":
        last["period"] = "2031-04"
    if case == "excluded":
        rows.pop()
    if case == "null":
        last["time"]["value"] = None
    if case == "mixed_units":
        last["time"]["unit"] = "minutes"
    query = EvidenceRequirement("observed", "query", "Current facility readings", None)
    total = EvidenceRequirement(
        "combined",
        "calculation",
        "Combined west and east hours in March and April 2032",
        "sum",
        binding_required=True,
    )
    task = replace(
        _task("t"),
        requirements=(query, total),
        completion_criteria=("observed", "combined"),
        routing_features=("requires_calculation",),
    )
    runner = _runner(lambda *_: pytest.fail("Unexpected tool request"), tasks=[task])
    runner.prepared.user_text = total.description
    runner.evidence.add(
        EvidenceRecord.create(
            "q",
            "t",
            "query",
            canonical_call_identity("query", {"manager": "Readings"}),
            {},
            dict(
                data=rows,
                complete=case != "partial",
                has_more=case == "partial",
                total_count=len(rows),
            ),
        ),
        requirement=query,
    )
    initial = runner.evidence.records
    corrected = selection()
    corrected["group_by"].append(["entries", "*", "period"])
    corrected["selected_groups"] = [
        [code, month] for code in ("west", "east") for month in ("2032-03", "2032-04")
    ]
    runtime = runner.runtimes["t"]
    calls = _record_rounds(
        monkeypatch, [command(b, "calculate_groups") for b in [selection(), corrected]]
    )

    def step():
        return asyncio.run(runner._execute_one_pass(runtime, ()))

    assert step() == "provider_failed"
    assert runner.evidence.records == initial and runtime.task == task
    error = runtime.action_validation_error
    result = step()
    assert (
        len(calls) == 2 and _reference(calls[-1][1])["action_validation_error"] == error
    )
    if case not in ("normal", "reverse"):
        assert result == "provider_failed" and runner.evidence.records == initial
        return
    assert result is None
    _, record = runner.evidence.records
    assert covers_requirement(
        runner.evidence, "t", runtime.task.requirements[-1], [record]
    )
    payload = record.payload()
    scope = payload["scope"]
    assert (
        payload["value"] == 20
        and scope["unit"] == "hour"
        and scope["population_complete"]
    )
    assert scope["groups"] == corrected["selected_groups"]
    paths = scope["leaf_paths"]
    assert len(paths) == len(set(map(tuple, paths))) == 4
    assert {
        (rows[p[1]]["facility"]["code"], rows[p[1]]["entries"][p[3]]["period"])
        for p in paths
    } == set(map(tuple, corrected["selected_groups"]))


@pytest.mark.parametrize("action", ["bind_calculation", "calculate_groups"])
def test_combining_root_rows_needs_a_direct_common_unit_and_explains_it(action):
    request = dict(selection(), value_path=["privateValue"], unit_path=None)
    parsed, error = _parse_action_with_feedback(json.dumps(command(request, action)))
    assert parsed is None and error["code"] == "invalid_calculation_binding"
    detail = error.get("detail", "")
    for word in ("unit_path", "root", "query", "same unit"):
        assert word in detail
    for private in ("west", "east", "privateValue"):
        assert private not in detail
    for schema in (PLAN_SCHEMA, executor_action_schema(bind_group_sums=True)):
        assert detail in json.dumps(schema)
    # A nested unit is not a unit for a different root scalar.
    child = dict(request, unit_path=["measurements", "*", "unit"])
    assert _parse_action_with_feedback(json.dumps(command(child, action)))[0] is None
    corrected = command(dict(request, unit_path=["unit"]), action)
    assert _parse_action_with_feedback(json.dumps(corrected)) == (corrected, None)
    separate = command(dict(request, combine_groups=False), action)
    assert _parse_action_with_feedback(json.dumps(separate)) == (separate, None)


@pytest.mark.parametrize("second_unit", ["pieces", "kg", None])
def test_root_selection_stays_atomic_on_missing_or_mixed_units(
    monkeypatch, second_unit
):
    query = EvidenceRequirement(
        "observed", "query", "Published facility readings", None
    )
    aggregate = EvidenceRequirement(
        "combined", "calculation", "Combine two periods", "sum", binding_required=True
    )
    task = replace(
        _task("t"),
        requirements=(query, aggregate),
        completion_criteria=("observed", "combined"),
        routing_features=("requires_calculation",),
    )
    runner = _runner(lambda *_: pytest.fail("No new tool was requested"), tasks=[task])
    rows = [
        {"month": "2025-11", "amount": 65, "unit": second_unit},
        {"month": "2025-10", "amount": 19, "unit": "pieces"},
        {"month": "2025-12", "amount": 800, "unit": "pieces"},
    ]
    runner.evidence.add(
        EvidenceRecord.create(
            "q",
            "t",
            "query",
            canonical_call_identity("query", {"manager": "Readings"}),
            {},
            dict(data=rows, complete=True, has_more=False, total_count=len(rows)),
        ),
        requirement=query,
    )
    scope = dict(
        source_requirement_ids=["observed"],
        value_path=["amount"],
        unit_path=["unit"],
        group_by=[["month"]],
        selected_groups=[["2025-10"], ["2025-11"]],
        combine_groups=True,
    )
    _record_rounds(monkeypatch, [command(scope, "calculate_groups")])
    result = asyncio.run(runner._execute_one_pass(runner.runtimes["t"], ()))
    if second_unit == "pieces":
        assert result is None
        _, one = runner.evidence.records
        assert (
            one.payload()["value"] == 84 and one.payload()["scope"]["unit"] == "pieces"
        )
    else:
        assert result == "provider_failed" and len(runner.evidence.records) == 1
