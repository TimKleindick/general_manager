"""Preflight an immutable share numerator without choosing or relinking evidence."""

import asyncio
from dataclasses import replace
import pytest
from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    canonical_call_identity,
)
from general_manager.chat.planned.models import CalculationBinding, EvidenceRequirement
from tests.unit.test_chat_planned_scheduler import _task
from tests.unit.test_chat_planned_tool_feedback import (
    _runner,
    _record_rounds,
    _reference,
)

VALUE = ("entries", "*", "load", "amount")
UNIT = ("entries", "*", "load", "unit")
PARENT = (("account", "key"),)
MONTH = ("entries", "*", "month")
PERIOD = ("2034-08", "2034-09")
WHOLE = CalculationBinding(("source",), VALUE, (), UNIT)
ONE = replace(WHOLE, group_by=PARENT, selected_groups=(("R",),))
MONTHS = replace(
    ONE,
    group_by=(*PARENT, MONTH),
    selected_groups=tuple(("R", p) for p in PERIOD),
    combine_groups=True,
)


def setup_share(monkeypatch, actions, *, mode="normal", operation="percentage"):
    source = EvidenceRequirement(
        "source", "query", "Posted loads in selected interval", None
    )
    rank = EvidenceRequirement(
        "rank", "calculation", "Account loads", "sum", replace(ONE, selected_groups=())
    )
    part = EvidenceRequirement(
        "part", "calculation", "Requested account load", "sum", binding_required=True
    )
    whole = EvidenceRequirement(
        "whole",
        "calculation",
        "Reference load",
        "sum",
        MONTHS if mode == "peer" else WHOLE,
    )
    result = EvidenceRequirement(
        "result",
        "calculation",
        "Account share",
        operation,
        CalculationBinding(("part", "whole"), None),
    )
    requirements = (source, rank, part, whole, result)
    task = replace(
        _task("op"),
        requirements=requirements,
        completion_criteria=tuple(v.requirement_id for v in requirements),
        routing_features=("requires_calculation",),
    )
    runner = _runner(lambda *_: pytest.fail("unexpected tool"), tasks=[task])
    runner.prepared.user_text = "What share does the requested account have?"

    def row(k, x, y):
        return dict(
            account=dict(key=k),
            entries=[
                dict(month=m, load=dict(amount=z, unit="t"))
                for m, z in zip(PERIOD, (x, y), strict=True)
            ],
        )

    data = [row("Q", 10, 2), row("R", 0, 4), row("S", 4, 0)]
    if mode == "reverse":
        data.reverse()
        for v in data:
            v["entries"].reverse()
    if mode == "zero":
        data = [row("R", 0, 0), row("Q", 4, 2)]
    if mode == "den_zero":
        data = [row("R", 0, 0), row("Q", 0, 0)]
    if mode == "null":
        data[1]["entries"][1]["load"]["amount"] = None
    if mode == "unit":
        data[1]["entries"][0]["load"]["unit"] = "kg"
    if mode == "excluded":
        data.pop(1)

    def add(label, period, rows):
        runner.evidence.add(
            EvidenceRecord.create(
                label,
                "op",
                "query",
                canonical_call_identity(
                    "query", dict(manager="Posted", parameters=dict(period=period))
                ),
                {},
                dict(
                    data=rows,
                    complete=mode != "partial",
                    has_more=mode == "partial",
                    total_count=len(rows),
                ),
            ),
            requirement=source,
        )

    add("q", PERIOD, data)
    if mode == "receipt":
        add("other", PERIOD, data)
    if mode in ("period", "population"):
        other = [
            row("Q", 10, 2),
            row("R", 0, 4),
            row("T" if mode == "population" else "S", 4, 0),
        ]
        months = ("2035-08", "2035-09") if mode == "period" else PERIOD
        for item in other:
            for point, month in zip(item["entries"], months, strict=True):
                point["month"] = month
        add("other", months, other)
    runtime = runner.runtimes["op"]
    calls = _record_rounds(monkeypatch, actions)

    def step():
        return asyncio.run(runner._execute_one_pass(runtime, ()))

    return runner, runtime, step, calls


def group(binding, query="q"):
    return dict(
        action="calculate_groups",
        requests=[
            dict(
                requirement_id="part",
                query_evidence_id=query,
                binding=binding.as_mapping(),
            )
        ],
    )


def bind(binding):
    return dict(
        action="bind_calculation", requirement_id="part", binding=binding.as_mapping()
    )


def total():
    return dict(
        action="calculate_groups",
        requests=[dict(requirement_id="whole", query_evidence_id="q")],
    )


def share(part, whole):
    return dict(
        action="calculate",
        requirement_id="result",
        operation="percentage",
        operands=[dict(evidence_id=v, path=["value"]) for v in (part, whole)],
    )


@pytest.mark.parametrize("make", [group, bind])
@pytest.mark.parametrize(
    "invalid",
    [
        MONTHS,
        replace(
            MONTHS, selected_groups=MONTHS.selected_groups[:1], combine_groups=False
        ),
        replace(MONTHS, combine_groups=False, rollup_prefix=1),
        replace(ONE, selected_groups=(("R",), ("S",))),
    ],
)
def test_conflicting_binding_never_commits(monkeypatch, make, invalid):
    runner, runtime, step, _ = setup_share(monkeypatch, [make(invalid)])
    initial = runner.evidence.records
    original = runtime.task
    assert step() == "provider_failed"
    assert "selected_groups" in runtime.action_validation_error["detail"]
    assert runner.evidence.records == initial and runtime.task == original


@pytest.mark.parametrize(
    "mode,expected", [("normal", 20), ("reverse", 20), ("zero", 0), ("den_zero", None)]
)
def test_failed_selection_can_be_bound_explicitly(monkeypatch, mode, expected):
    actions = [total(), group(MONTHS), group(ONE)]
    runner, runtime, step, calls = setup_share(monkeypatch, actions, mode=mode)
    assert step() is None
    denominator = runner.evidence.records[-1]
    assert step() == "provider_failed"
    assert runner.evidence.records[-1] == denominator
    error = runtime.action_validation_error
    assert step() is None
    assert _reference(calls[-1][1])["action_validation_error"] == error
    numerator = runner.evidence.records[-1]
    assert numerator.payload()["scope"]["groups"] == [["R"]]
    actions.append(share(numerator.evidence_id, denominator.evidence_id))
    if expected is None:
        assert step() == "provider_failed" and runner.evidence.records[-1] == numerator
    else:
        assert step() is None
        result = runner.evidence.records[-1].payload()
        assert result["value"] == expected and result["scope"]["unit"] == "%"
        assert result["scope"]["percentage_sources"]["unit"] == "t"


@pytest.mark.parametrize("mode", ["null", "unit", "partial", "excluded"])
def test_ineligible_parent_is_not_substituted(monkeypatch, mode):
    runner, runtime, step, _ = setup_share(monkeypatch, [group(ONE)], mode=mode)
    initial = runner.evidence.records
    assert step() == "provider_failed" and runner.evidence.records == initial
    assert runtime.task.requirements[2].binding is None


@pytest.mark.parametrize("mode", ["receipt", "period", "population", "rank"])
def test_equal_totals_cannot_replace_lineage(monkeypatch, mode):
    actions = [total(), group(ONE, "q" if mode == "rank" else "other")]
    runner, _, step, _ = setup_share(monkeypatch, actions, mode=mode)
    assert step() is None
    total_record = runner.evidence.records[-1]
    assert step() is None
    part = runner.evidence.records[-1]
    if mode == "rank":
        actions.append(
            dict(
                action="calculate_groups",
                requests=[dict(requirement_id="rank", query_evidence_id="q")],
            )
        )
        assert step() is None
        alias = next(
            r
            for r in runner.evidence.records
            if r != part
            and r.kind == "calculation"
            and r.payload()["scope"]["groups"] == [["R"]]
        )
        assert (
            alias.payload()["scope"]["leaf_paths"]
            == part.payload()["scope"]["leaf_paths"]
        )
        part = alias
    assert part.payload()["value"] == 4 and total_record.payload()["value"] == 20
    initial = runner.evidence.records
    actions.append(share(part.evidence_id, total_record.evidence_id))
    assert step() == "provider_failed" and runner.evidence.records == initial


def test_other_operations_keep_valid_child_subtotal(monkeypatch):
    runner, _, step, _ = setup_share(
        monkeypatch, [group(MONTHS)], operation="difference"
    )
    assert step() is None and runner.evidence.records[-1].payload()["value"] == 4


def test_peer_percentage_is_not_a_group_share(monkeypatch):
    other = replace(MONTHS, selected_groups=tuple(("Q", m) for m in PERIOD))
    actions = [total(), group(other)]
    runner, _, step, _ = setup_share(monkeypatch, actions, mode="peer")
    assert step() is None
    reference = runner.evidence.records[-1]
    assert step() is None
    chosen = runner.evidence.records[-1]
    actions.append(share(chosen.evidence_id, reference.evidence_id))
    assert step() is None
    assert runner.evidence.records[-1].payload()["value"] == 300


def test_one_late_operand_remains_selectable(monkeypatch):
    actions = [total(), group(replace(ONE, selected_groups=()))]
    runner, _, step, _ = setup_share(monkeypatch, actions)
    assert step() is None
    denominator = runner.evidence.records[-1]
    assert step() is None
    (chosen,) = [
        e
        for e in runner.evidence.records
        if e.kind == "calculation" and e.payload()["scope"]["groups"] == [["Q"]]
    ]
    actions.append(share(chosen.evidence_id, denominator.evidence_id))
    assert step() is None
    assert runner.evidence.records[-1].payload()["value"] == 60


@pytest.mark.parametrize("correction", [False, True])
def test_share_rule_precedes_selection_in_both_roles(monkeypatch, correction):
    from general_manager.chat.planned.planner import _request_messages

    plan = _request_messages("Compare the totals", [], {}, correction=correction)
    _, runtime, step, calls = setup_share(monkeypatch, [group(MONTHS)])
    assert step() == "provider_failed"
    detail = runtime.action_validation_error["detail"]
    instruction = detail[detail.index("Bind the numerator") :]
    for prompt in (plan[0].content, calls[0][1][0].content):
        assert prompt.count(instruction) == 1
        assert "percentage of the full ungrouped sum" in prompt
        assert "filters, period and units" in prompt
        assert "one observed key in selected_groups" in prompt
        assert "only do this if all nested values" in prompt.casefold()
        assert "one subtotal over several nested periods" not in prompt
        assert "a subtotal per entity across nested periods" not in prompt


@pytest.mark.parametrize("mode", ["normal", "reverse"])
def test_scoped_share_binds_first_attempt_without_repair(monkeypatch, mode):
    actions = [total(), group(ONE)]
    runner, runtime, step, calls = setup_share(monkeypatch, actions, mode=mode)
    assert step() is None
    denominator = runner.evidence.records[-1]
    assert step() is None
    numerator = runner.evidence.records[-1]
    actions.append(share(numerator.evidence_id, denominator.evidence_id))
    assert step() is None
    payload = runner.evidence.records[-1].payload()
    proof = payload["scope"]["percentage_sources"]
    assert payload["value"] == 20 and payload["scope"]["groups"] == [["R"]]
    assert proof["unit"] == "t"
    assert len(proof["numerator_paths"]) == 2
    assert len(proof["denominator_paths"]) == 6
    assert runtime.action_validation_error is None
    assert all("action_validation_error" not in _reference(c[1]) for c in calls)
