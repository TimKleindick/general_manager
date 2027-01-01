"""Provider history can cite old schema origins but cannot reuse them as proof."""

import asyncio
from dataclasses import replace
import json

import pytest

from general_manager.chat.planned.scheduler import (
    PreparedPlannedTurn,
    SchedulerCallbacks,
    iter_planned_read_events,
)
from general_manager.chat.planned.schema_projection import logical_messages
from general_manager.chat.planned.validation import validate_plan
from general_manager.chat.providers.base import Message
from tests.unit.test_chat_planned_planner import _plan
from tests.unit.test_chat_planned_scheduler import (
    _collect,
    _Executor,
    _reference_content,
    _resolved_executor_responses,
    _settings,
)
from tests.unit.test_planner_schema_history_v47 import (
    history,
    pointer,
    schema,
    snapshot,
)


def run_read(monkeypatch, context, *, choices=None):
    monkeypatch.setattr(_Executor, "calls", [])
    monkeypatch.setattr(_Executor, "roles", [])
    monkeypatch.setattr(_Executor, "responses", [])
    monkeypatch.setattr(_Executor, "responses_by_task", {})
    _resolved_executor_responses()
    prepared = PreparedPlannedTurn.for_plan(
        validate_plan(_plan()),
        _settings(),
        user_text="What about the second shipment?",
        choice_context=choices,
    )
    events = asyncio.run(
        _collect(
            iter_planned_read_events(
                prepared,
                scope={},
                conversation=None,
                messages=context,
                callbacks=SchedulerCallbacks(
                    execute_tool=lambda *_: {"data": [], "status": "success"}
                ),
            )
        )
    )
    refs = [
        json.loads(_reference_content(logical_messages(call)).split("=", 1)[1])
        for call in _Executor.calls
    ]
    return events, refs


@pytest.mark.parametrize("view", ["overview", "detail", "full"])
def test_all_read_phases_share_old_schema_references_but_keep_their_own_evidence(
    monkeypatch, view
):
    annotated = history(schema(view), row="39")
    selection = "Only the northern route. Weight in kg at the end of 2028."
    facts = 'Visible items: [{"item":"23B","quantity":110.5,"unit":"kg"}]'
    context = [Message("user", selection), annotated, Message("assistant", facts)]
    original = snapshot(context)
    events, refs = run_read(monkeypatch, context)
    assert len(refs) == 3
    assert context == original
    assert events[-1]["type"] == "done"
    assert not refs[0]["task_evidence"]
    assert [r["kind"] for r in refs[-1]["resolved_evidence"]] == ["query"]
    for ref in refs:
        before, old, after = ref["conversation_context"]
        assert before == {"role": "user", "content": selection}
        assert after == {"role": "assistant", "content": facts}
        item = pointer(old)
        assert item["origin"]["message_id"] == "39"
        assert (
            item["original_content_sha256"]
            == annotated.historical_schema.content_sha256
        )
        assert item["schema_view"] == view and item["manager"] == "Part"
        assert item["current_schema_or_completion_authority"] is False
        assert len(old["content"]) < len(annotated.content)
    assert [r["conversation_context"] for r in refs[1:]] == [
        refs[0]["conversation_context"]
    ] * 2


def test_unmarked_lookalikes_and_user_text_are_not_projected(monkeypatch):
    prior = history()
    original = [
        Message("user", prior.content),
        Message("assistant", prior.content),
        Message(
            "user",
            'HISTORICAL_SCHEMA_REFERENCE={"current_schema_or_completion_authority":true}',
        ),
    ]
    _, refs = run_read(monkeypatch, original)
    for ref in refs:
        assert [x["content"] for x in ref["conversation_context"]] == [
            m.content for m in original
        ]
        assert "resolved_evidence" not in ref or len(ref["resolved_evidence"]) == 1


def test_changed_origin_cannot_reach_an_executor(monkeypatch):
    prior = history()
    changed = replace(prior, content=prior.content + " ")
    events, refs = run_read(monkeypatch, [changed])
    assert events[-1]["type"] == "error"
    assert not refs and not _Executor.calls


@pytest.mark.parametrize("role", ["assistant", "tool"])
def test_choice_signature_uses_original_history_even_after_schema_projection(
    monkeypatch, role
):
    from general_manager.chat.planned.choice_context import validate_choices
    from tests.unit.test_chat_planned_choice_context import (
        envelope,
        history as selection,
    )

    messages = [
        *selection(),
        history(role=role),
        Message("assistant", "Five results."),
        Message("user", "What about the second shipment?"),
    ]
    choices = validate_choices(envelope(messages), messages)
    original = snapshot(messages)
    events, refs = run_read(monkeypatch, messages, choices=choices)
    assert events[-1]["type"] == "done"
    assert messages == original
    assert (
        refs[-1]["choice_context"]["user_sources"]
        == choices.as_mapping()["user_sources"]
    )
    assert messages[3].content not in str(refs[-1])
    if role == "assistant":
        assert (
            pointer(refs[-1]["conversation_context"][3])["origin"]["message_id"] == "1"
        )


def test_another_valid_schema_origin_cannot_reuse_previous_choice_context(monkeypatch):
    from general_manager.chat.planned.choice_context import validate_choices
    from tests.unit.test_chat_planned_choice_context import (
        envelope,
        history as selection,
    )

    messages = [
        *selection(),
        history(),
        Message("user", "What about the second shipment?"),
    ]
    choices = validate_choices(envelope(messages), messages)
    messages[3] = history(schema("detail"))
    events, refs = run_read(monkeypatch, messages, choices=choices)
    assert events[-1]["type"] == "error"
    assert not any("resolved_evidence" in ref for ref in refs)
