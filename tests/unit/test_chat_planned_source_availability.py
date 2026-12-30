"""Only a complete, exact, authorized availability check can rule out a source."""

import asyncio
from dataclasses import replace

import pytest

from general_manager.chat.planned.catalog import load_manager_catalog
from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    EvidenceStore,
    canonical_call_identity,
)
from general_manager.chat.planned.models import (
    EvidenceRequirement,
    PlannedTask,
    SchemaBinding,
    ValidatedPlan,
)
from general_manager.chat.planned.resolver import ManagerResolver
from general_manager.chat.planned.scheduler import (
    PreparedPlannedTurn,
    SchedulerCallbacks,
    iter_planned_read_events,
)
from general_manager.chat.providers.base import ToolCallEvent
from general_manager.chat.settings import ChatConfigurationError
from tests.unit.test_chat_planned_scheduler import _Executor, _collect, _settings

SOURCE = "DailyReport"
CHECK = "Publications"
FIELDS = ["report", "published"]
RULE = {"manager": CHECK, "key": "report", "flag": "published"}
INDEX = {SOURCE: {}, CHECK: {}, "Other": {}}
META = {
    "domain": "Reporting",
    "aliases": (),
    "distinguish_from": (),
    "use_when": "Find reports",
}
ARGS = dict(manager=CHECK, filters={"report_Exact": SOURCE}, fields=FIELDS)
ROW = {"report": SOURCE, "published": False}
RESULT = {"data": [ROW], "complete": True, "has_more": False, "total_count": 1}


def catalog(**overrides):
    return load_manager_catalog({SOURCE: dict(META, **overrides)}, INDEX)


def task_pair():
    lookup = EvidenceRequirement("state", "query", "Check publication", None)
    probe = PlannedTask(
        "check", "Read publication status", (), (lookup,), ("state",), ()
    )
    schema = EvidenceRequirement(
        "shape",
        "schema",
        "Inspect report",
        None,
        schema=SchemaBinding(SOURCE, "overview", (), "current"),
    )
    rows = EvidenceRequirement("values", "query", "Read amounts", None)
    task = PlannedTask(
        "amounts",
        "Read report amounts",
        ("check",),
        (schema, rows),
        ("shape", "values"),
        ("has_dependency",),
    )
    return probe, task


def test_availability_is_trusted_catalog_metadata_with_a_stable_fingerprint():
    source = dict(RULE)
    actual = catalog(availability=source)
    source["key"] = "other"
    assert actual.entries[SOURCE].availability.key == "report"
    assert actual.fingerprint == catalog(availability=RULE).fingerprint
    assert actual.fingerprint != catalog().fingerprint
    assert (
        actual.fingerprint != catalog(availability=dict(RULE, key="name")).fingerprint
    )


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        dict(RULE, manager="Hidden"),
        dict(RULE, manager=SOURCE),
        dict(RULE, key="published"),
        dict(RULE, flag="report.active"),
        dict(RULE, key=""),
        dict(RULE, key=True),
        dict(RULE, expected=False),
    ],
)
def test_invalid_availability_configuration_is_rejected(bad):
    with pytest.raises(ChatConfigurationError):
        catalog(availability=bad)


def proof(
    *,
    args=ARGS,
    result=RESULT,
    provenance=None,
    linked=True,
    selected=True,
    extra=False,
    mixed=False,
    configured=True,
    other_parent=False,
):
    from general_manager.chat.planned.source_availability import unavailable_source

    probe, task = task_pair()
    config = catalog(availability=RULE) if configured else catalog()
    if mixed:
        other = replace(
            task.requirements[0],
            requirement_id="other",
            schema=SchemaBinding("Other", "overview", (), "current"),
        )
        task = replace(
            task,
            requirements=(*task.requirements, other),
            completion_criteria=(*task.completion_criteria, "other"),
        )
    if other_parent:
        task = replace(task, depends_on=("wrong",))
    store = EvidenceStore()
    data = EvidenceRecord.create(
        "check:query:1",
        "check",
        "query",
        canonical_call_identity("query", args),
        provenance or {"manager": CHECK, "tool": "query"},
        result,
    )
    store.add(data, requirement=probe.requirements[0] if linked else None)
    if extra:
        store.add(
            replace(data, evidence_id="check:query:2"),
            requirement=probe.requirements[0],
        )
    return unavailable_source(task, probe, store, (data,) if selected else (), config)


def test_single_current_false_observation_rules_out_only_its_named_source():
    assert proof() == "check:query:1"
    assert proof(args=dict(ARGS, root="publicationsList", limit=1)) == "check:query:1"


@pytest.mark.parametrize(
    "overrides",
    [
        dict(configured=False),
        dict(linked=False),
        dict(selected=False),
        dict(extra=True),
        dict(mixed=True),
        dict(other_parent=True),
        dict(provenance={"manager": "Other", "tool": "query"}),
        dict(provenance={"manager": CHECK, "tool": "search_managers"}),
        dict(args=dict(ARGS, manager="Other")),
        dict(args=dict(ARGS, fields=["published"])),
        dict(args=dict(ARGS, filters={"report_Exact": "Other"})),
        dict(args=dict(ARGS, filters={})),
        dict(args=dict(ARGS, filters={"report_Exact": SOURCE, "year": 2024})),
        dict(args=dict(ARGS, arguments={"parameters": {"year": 2024}})),
        dict(result=dict(RESULT, has_more=True)),
        dict(result=dict(RESULT, complete=False)),
        dict(result=dict(RESULT, total_count=True)),
        dict(result=dict(RESULT, total_count=2)),
        dict(result=dict(RESULT, data=[])),
        dict(result=dict(RESULT, data=[ROW, ROW])),
        dict(result=dict(RESULT, data=[dict(ROW, report="Other")])),
        *(
            dict(result=dict(RESULT, data=[dict(ROW, published=value)]))
            for value in (True, None, 0, "false")
        ),
    ],
)
def test_unconfirmed_unavailability_cannot_cancel_requested_work(overrides):
    assert proof(**overrides) is None


def run_turn(available):
    probe, task = task_pair()
    plan = ValidatedPlan("read", (probe, task))
    resolver = ManagerResolver(INDEX, catalog(availability=RULE))
    prepared = PreparedPlannedTurn.for_plan(
        plan, _settings(), user_text="What is in this report?", resolver=resolver
    )
    result = dict(RESULT, data=[dict(ROW, published=available)])
    _Executor.calls = []
    _Executor.roles = []
    _Executor.responses_by_task = {
        "check": [
            ToolCallEvent("read", "query", ARGS),
            {"action": "complete", "evidence_ids": ["check:query:1"]},
        ],
        "amounts": [{"action": "block", "reason": "dependency_blocked"}],
        "synthesis": [
            {"answer": "Publication status checked.", "evidence_ids": ["check:query:1"]}
        ],
    }
    try:
        events = asyncio.run(
            _collect(
                iter_planned_read_events(
                    prepared,
                    scope={},
                    conversation=None,
                    messages=[],
                    callbacks=SchedulerCallbacks(execute_tool=lambda *_: result),
                )
            )
        )
        assert events[-1]["type"] == "done"
        return (
            events[-1]["orchestration"],
            prepared.result,
            len(_Executor.responses_by_task["amounts"]),
        )
    finally:
        _Executor.responses_by_task = {}


def test_verifiably_missing_source_excludes_only_its_conditional_read_before_execution():
    outcome, result, remaining = run_turn(False)
    assert remaining == 1
    assert outcome["status"] == "complete"
    assert outcome["coverage"] == {"resolved": 1, "total": 1}
    assert result.statuses == {"check": "resolved", "amounts": "not_applicable"}
    assert result.unavailable_sources == {"amounts": "check:query:1"}
    assert result.selected_evidence_ids == {"check": ("check:query:1",)}


def test_confirmed_source_still_requires_its_own_amounts_and_preserves_a_block():
    outcome, result, remaining = run_turn(True)
    assert remaining == 0
    assert outcome["status"] == "partial"
    assert outcome["coverage"] == {"resolved": 1, "total": 2}
    assert result.statuses == {"check": "resolved", "amounts": "blocked"}
    assert result.unavailable_sources == {}


def test_source_decision_must_be_cited_on_first_response_and_fallback():
    import json
    from general_manager.chat.planned.synthesis import (
        synthesize_answer,
        SynthesisFailedError,
    )
    from general_manager.chat.planned.budget import RoundBudget
    from tests.unit.test_chat_planned_synthesis import (
        _settings as synthesis_settings,
        _SynthesisProvider,
    )

    data = EvidenceRecord.create(
        "check:query:1",
        "check",
        "query",
        canonical_call_identity("query", ARGS),
        {"manager": CHECK, "tool": "query"},
        RESULT,
    )
    other = replace(data, evidence_id="other:query:1", task_id="other")
    citation = (data.evidence_id,)
    wrong = json.dumps({"answer": "No report.", "evidence_ids": [other.evidence_id]})
    right = json.dumps({"answer": "No report.", "evidence_ids": [data.evidence_id]})

    def synthesize(required):
        return asyncio.run(
            synthesize_answer(
                "Show amounts",
                (data, other),
                {},
                synthesis_settings(),
                RoundBudget(()),
                unavailable_source_ids=required,
            )
        )

    _SynthesisProvider.calls.clear()
    _SynthesisProvider.responses = [wrong, right]
    assert synthesize(citation).evidence_ids == citation
    assert len(_SynthesisProvider.calls) == 2
    for attempt in _SynthesisProvider.calls:
        assert "unavailable_source_ids" in repr(attempt)
    _SynthesisProvider.responses = [wrong, wrong]
    with pytest.raises(SynthesisFailedError):
        synthesize(citation)
    _SynthesisProvider.calls.clear()
    with pytest.raises(SynthesisFailedError):
        synthesize(("not-in-selection",))
    assert _SynthesisProvider.calls == []
