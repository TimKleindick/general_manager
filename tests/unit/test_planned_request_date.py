"""An effective local date travels with a planned turn, independently of its data cutoff."""

import asyncio
import json
from datetime import datetime, timezone
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone as local_time

from general_manager.chat.planned.scheduler import (
    SchedulerCallbacks,
    iter_planned_read_events,
    prepare_planned_turn,
)
from tests.unit.test_chat_planned_planner import _plan
from tests.unit.test_chat_planned_scheduler import (
    _collect,
    _Executor,
    _reference_content,
    _resolved_executor_responses,
    _settings,
)


@override_settings(USE_TZ=True)
def test_relative_question_has_one_local_anchor_across_repair_and_rollover(monkeypatch):
    """Use a leap-day boundary. User text may specify another period, never the clock."""
    instant = datetime(2032, 2, 28, 23, 45, tzinfo=timezone.utc)
    question = "Which parts are late today? Compare with 2028-07-14."
    monkeypatch.setattr(_Executor, "calls", [])
    monkeypatch.setattr(_Executor, "responses", [])
    monkeypatch.setattr(_Executor, "responses_by_task", {})
    monkeypatch.setattr(_Executor, "roles", [])
    _resolved_executor_responses()
    _Executor.responses[:0] = [{"invalid": True}, _plan()]

    async def turn():
        with (
            local_time.override("Europe/Berlin"),
            patch.object(local_time, "now", return_value=instant),
        ):
            prepared = await prepare_planned_turn(question, [], _settings(), {})
        # No wall-clock reads at execution or answer time can change the plan's date.
        with local_time.override("America/New_York"):
            await _collect(
                iter_planned_read_events(
                    prepared,
                    scope={},
                    conversation=None,
                    messages=[],
                    callbacks=SchedulerCallbacks(
                        execute_tool=lambda *_: {"status": "success", "data": []}
                    ),
                )
            )

    asyncio.run(turn())
    references = [
        json.loads(_reference_content(call).split("=", 1)[1])
        for call in _Executor.calls
    ]
    assert len(references) == 5
    assert "previous_rejection" in references[1]
    assert "resolved_evidence" in references[-1]
    assert all(r["original_request"] == question for r in references)
    assert all(r["request_local_date"] == "2032-02-29" for r in references)
    assert all("data_cutoff" not in r for r in references)


@override_settings(USE_TZ=False)
def test_naive_server_clock_uses_its_own_day(monkeypatch):
    instant = datetime(2029, 3, 5, 23, 55)
    monkeypatch.setattr(_Executor, "calls", [])
    monkeypatch.setattr(_Executor, "responses", [_plan()])
    monkeypatch.setattr(_Executor, "responses_by_task", {})
    monkeypatch.setattr(_Executor, "roles", [])
    with patch.object(local_time, "now", return_value=instant):
        asyncio.run(prepare_planned_turn("due today", [], _settings(), {}))
    ref = json.loads(_reference_content(_Executor.calls[0]).split("=", 1)[1])
    assert ref["request_local_date"] == "2029-03-05"
