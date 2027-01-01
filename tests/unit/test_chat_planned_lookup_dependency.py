"""A verified lookup can be useful even if no ID is available for a second read."""

import asyncio
import json

import pytest

from general_manager.chat.planned.scheduler import (
    PreparedPlannedTurn,
    SchedulerCallbacks,
    iter_planned_read_events,
)
from general_manager.chat.planned.validation import validate_plan
from general_manager.chat.providers.base import ToolCallEvent
from tests.unit.test_chat_planned_prompt_contract import role_messages
from tests.unit.test_chat_planned_scheduler import (
    _Executor,
    _ProviderFailure,
    _collect,
    _settings,
    _reference_content,
)


def test_planner_distinguishes_empty_lookup_from_dependent_reads():
    prompt = " ".join(m.content for m in role_messages("planner") if m.role == "system")
    assert "keep the lookup in its own root task" in prompt
    assert "a dependent task for the separate read" in prompt
    assert "no visible match in that scope" in prompt
    assert "query_field" in prompt
    assert "Prefer one authorized query" in prompt


def plan(*, split=True):
    lookup = dict(
        requirement_id="lookup",
        kind="query",
        description="Check for visible matching assets, including an empty selection.",
        operation=None,
        query_field={"manager": "Asset", "field": "id"},
    )
    service = dict(
        requirement_id="record",
        kind="query",
        description="Read service records by verified asset ID.",
        operation=None,
        query_field={"manager": "ServiceEntry", "field": "assetId"},
    )
    root = dict(
        task_id="match",
        objective="Which assets match the requested designation?",
        requirements=[lookup],
        completion_criteria=["lookup"],
        depends_on=[],
        routing_features=[],
    )
    tasks = [root]
    if split:
        tasks.append(
            dict(
                task_id="detail",
                objective="Check service records only for a confirmed asset",
                requirements=[service],
                completion_criteria=["record"],
                depends_on=["match"],
                routing_features=["has_dependency"],
            )
        )
    else:
        root.update(
            requirements=[lookup, service],
            completion_criteria=["lookup", "record"],
            routing_features=["multiple_queries"],
        )
    return validate_plan({"intent": "read", "tasks": tasks})


LOOKUP = ToolCallEvent(
    "read",
    "query",
    {
        "manager": "Asset",
        "fields": ["id", "name"],
        "filters": {"designation_Exact": "Mill"},
        "requirement_id": "lookup",
    },
)
RECEIPT = "match:query:1"
COMPLETE = {"action": "complete", "evidence_ids": [RECEIPT]}
BLOCK = {"action": "block", "reason": "dependency_blocked"}
EMPTY = {"data": [], "total_count": 0, "has_more": False, "complete": True}


def run(monkeypatch, source, steps, *, split=True):
    reads = []

    def query(name, args, _context):
        assert name == "query"
        reads.append(args)
        if isinstance(source, Exception):
            raise source
        return source[args["manager"]]

    for attr, value in (("calls", []), ("responses", []), ("responses_by_task", steps)):
        monkeypatch.setattr(_Executor, attr, value)
    prepared = PreparedPlannedTurn.for_plan(
        plan(split=split),
        _settings(max_concurrent_tasks=1),
        user_text="When was Mill last serviced?",
    )
    events = asyncio.run(
        _collect(
            iter_planned_read_events(
                prepared,
                scope={},
                conversation=None,
                messages=[],
                callbacks=SchedulerCallbacks(execute_tool=query),
            )
        )
    )
    assert prepared.result is not None
    contexts = [
        json.loads(_reference_content(m).split("=", 1)[1]) for m in _Executor.calls
    ]
    return prepared.result, events[-1], reads, contexts


def test_explicit_block_is_not_automatically_treated_as_completion(monkeypatch):
    result, last, reads, _ = run(
        monkeypatch, {"Asset": EMPTY}, {"match": [LOOKUP, BLOCK]}, split=False
    )
    assert len(reads) == 1 and last["type"] == "error"
    assert result.reason_origins == {"match": "model_declared_block"}
    assert result.coverage.resolved == 0 and not result.selected_evidence_ids


def test_empty_lookup_never_satisfies_required_detail(monkeypatch):
    result, last, reads, contexts = run(
        monkeypatch, {"Asset": EMPTY}, {"match": [LOOKUP, COMPLETE, BLOCK]}, split=False
    )
    assert len(reads) == 1 and last["type"] == "error"
    assert contexts[2]["action_validation_error"]
    assert not result.selected_evidence_ids


def test_only_completed_lookup_reaches_partial_synthesis(monkeypatch):
    result, last, reads, contexts = run(
        monkeypatch,
        {"Asset": EMPTY},
        {
            "match": [LOOKUP, COMPLETE],
            "detail": [BLOCK],
            "synthesis": [
                {
                    "answer": "No visible asset matches that designation. Its service date is unknown.",
                    "evidence_ids": [RECEIPT],
                }
            ],
        },
    )
    assert last["type"] == "done" and last["orchestration"]["status"] == "partial"
    assert len(reads) == 1 and reads[0]["filters"] == {"designation_Exact": "Mill"}
    assert result.statuses == {"match": "resolved", "detail": "blocked"}
    assert result.reason_origins == {"detail": "model_declared_block"}
    assert result.selected_evidence_ids == {"match": (RECEIPT,)}
    assert contexts[2]["task_evidence"] == []
    (current,) = contexts[-1]["resolved_evidence"]
    assert current["evidence_id"] == RECEIPT and current["payload"] == EMPTY
    assert json.loads(current["call_identity"])["args"] == reads[0]
    assert contexts[2]["dependency_evidence"][0]["evidence_id"] == RECEIPT


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {"data": None, "complete": True},
        dict(EMPTY, data=[{"id": None, "name": "Mill"}], total_count=1),
        dict(EMPTY, complete=False, has_more=True, total_count=2),
        {"status": "error", "code": "permission_denied"},
        {"status": "error", "code": "sql_error"},
        RuntimeError("backend unavailable"),
    ],
)
def test_failed_or_unbound_lookup_cannot_be_selected_as_empty(monkeypatch, payload):
    source = payload if isinstance(payload, Exception) else {"Asset": payload}
    result, last, reads, contexts = run(
        monkeypatch, source, {"match": [LOOKUP, COMPLETE, BLOCK]}
    )
    assert last["type"] == "error" and len(reads) == 1
    assert result.reason_origins["match"] != "provider_exception"
    assert result.reason_origins["detail"] == "scheduler"
    assert result.reasons["detail"] == "dependency_blocked"
    assert not result.selected_evidence_ids
    assert all(d["task"]["task_id"] == "match" for d in contexts)


def test_provider_failure_blocks_successor_without_creating_a_negative_fact(
    monkeypatch,
):
    result, last, reads, _ = run(
        monkeypatch, {}, {"match": [_ProviderFailure("failed")]}
    )
    assert not reads and last["type"] == "error"
    assert result.reason_origins == {
        "match": "provider_exception",
        "detail": "scheduler",
    }
    assert not result.selected_evidence_ids


def test_ambiguous_match_pauses_before_reading_any_service_record(monkeypatch):
    page = dict(
        EMPTY,
        data=[{"id": "x", "name": "North mill"}, {"id": "y", "name": "South mill"}],
        total_count=2,
    )
    choice = dict(
        action="clarify_selector",
        language="en",
        requirement_id="lookup",
        selector={"evidence_id": RECEIPT, "field": "name"},
    )
    result, last, reads, _ = run(
        monkeypatch, {"Asset": page}, {"match": [LOOKUP, choice]}
    )
    assert last["type"] == "done" and len(reads) == 1
    assert result.statuses == {
        "match": "awaiting_clarification",
        "detail": "awaiting_clarification",
    }
    assert not result.selected_evidence_ids


def service_query():
    return ToolCallEvent(
        "jobs",
        "query",
        {
            "manager": "ServiceEntry",
            "fields": ["assetId", "date"],
            "filters": {"assetId": "a7"},
        },
    )


def test_visible_match_supports_the_declared_second_query(monkeypatch):
    service = service_query()
    asset = dict(EMPTY, data=[{"id": "a7", "name": "Mill"}], total_count=1)
    records = dict(EMPTY, data=[{"assetId": "a7", "date": "2026-10-04"}], total_count=1)
    second = "detail:query:1"
    result, last, reads, contexts = run(
        monkeypatch,
        {"Asset": asset, "ServiceEntry": records},
        {
            "match": [LOOKUP, COMPLETE],
            "detail": [service, {"action": "complete", "evidence_ids": [second]}],
            "synthesis": [
                {
                    "answer": "The service record is dated 4 October 2026.",
                    "evidence_ids": [RECEIPT, second],
                }
            ],
        },
    )
    assert last["type"] == "done" and result.coverage.resolved == 2
    assert (
        reads[1]["filters"]["assetId"]
        == contexts[2]["dependency_evidence"][0]["payload"]["data"][0]["id"]
    )
    assert [e["payload"] for e in contexts[-1]["resolved_evidence"]] == [asset, records]


@pytest.mark.parametrize("code", ["permission_denied", "sql_error"])
def test_failed_detail_preserves_only_verified_identity(monkeypatch, code):
    asset = dict(EMPTY, data=[{"id": "a7", "name": "Mill"}], total_count=1)
    result, last, reads, contexts = run(
        monkeypatch,
        {"Asset": asset, "ServiceEntry": {"status": "error", "code": code}},
        {
            "match": [LOOKUP, COMPLETE],
            "detail": [
                service_query(),
                {"action": "block", "reason": "manager_unresolved"},
            ],
            "synthesis": [
                {
                    "answer": "Mill matches. I could not verify a service date.",
                    "evidence_ids": [RECEIPT],
                }
            ],
        },
    )
    assert len(reads) == 2 and last["orchestration"]["status"] == "partial"
    assert result.reasons == {"detail": "manager_unresolved"}
    assert result.selected_evidence_ids == {"match": (RECEIPT,)}
    assert [e["payload"] for e in contexts[-1]["resolved_evidence"]] == [asset]
