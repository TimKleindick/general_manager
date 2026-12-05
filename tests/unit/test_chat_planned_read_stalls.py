"""Successful reads must not keep an unchanged executor on a retry loop."""

from __future__ import annotations

import asyncio
import json

import pytest

from general_manager.chat.planned.scheduler import iter_planned_read_events
from general_manager.chat.providers.base import (
    DoneEvent,
    TextChunkEvent,
    TokenUsage,
    ToolCallEvent,
)
from tests.unit.test_chat_planned_multi_tool import _BatchProvider, _configured_runner


def _query(call_id: str, **selectors: object) -> ToolCallEvent:
    return ToolCallEvent(
        call_id,
        "query",
        {"manager": "PartManager", "fields": ["name"], **selectors},
    )


def _read(call: ToolCallEvent) -> list:
    return [call, DoneEvent(TokenUsage(2, 1))]


def test_repeated_successful_read_stops_with_an_unresolved_data_notice(monkeypatch):
    provider = _BatchProvider([_read(_query(f"query-{index}")) for index in range(5)])
    executed = []

    def execute(_name, args, _context):
        executed.append(args)
        return {"data": [{"name": "Unverified candidate"}]}

    runner = _configured_runner(monkeypatch, provider, execute)

    async def run():
        return [
            event
            async for event in iter_planned_read_events(
                runner.prepared,
                scope={},
                conversation=None,
                messages=[],
                callbacks=runner.callbacks,
            )
        ]

    events = asyncio.run(run())
    assert len(provider.seen) == 3
    assert len(executed) == 1
    assert not any(event["type"] == "text_chunk" for event in events)
    assert events[-1] == {
        "type": "error",
        "code": "manager_unresolved",
        "message": "I could not reliably answer that from the available data.",
    }


@pytest.mark.parametrize("repair", [{"page": 2}, {"filters": {"name": "Witness"}}])
def test_one_idle_round_leaves_room_for_a_new_page_or_corrected_filter(
    monkeypatch, repair
):
    responses = [
        _read(_query("original")),
        _read(_query("same-read")),
        _read(_query("corrected", **repair)),
        [
            TextChunkEvent(
                json.dumps({"action": "complete", "evidence_ids": ["root:query:2"]})
            ),
            DoneEvent(TokenUsage(2, 1)),
        ],
    ]
    provider = _BatchProvider(responses)
    executed = []

    def execute(_name, args, _context):
        executed.append(args)
        return {"data": [{"name": "Witness" if len(executed) > 1 else "First result"}]}

    runner = _configured_runner(monkeypatch, provider, execute)
    runtime = runner.runtimes["root"]
    asyncio.run(runner.run_task(runtime))

    assert runtime.status == "resolved"
    assert len(executed) == 2
    assert executed[-1] == {"manager": "PartManager", "fields": ["name"], **repair}
    assert [record.payload() for record in runner.evidence.records] == [
        {"data": [{"name": "First result"}]},
        {"data": [{"name": "Witness"}]},
    ]


def test_new_validation_feedback_in_a_mixed_round_is_not_a_repeat(monkeypatch):
    known = _query("known")
    invalid = _query("invalid", filters={"unknownField": 1})
    another_invalid = _query("changed-invalid", filters={"anotherUnknownField": 1})
    provider = _BatchProvider(
        [
            _read(known),
            _read(_query("repeat-one")),
            [_query("repeat-two"), invalid, DoneEvent(TokenUsage(2, 1))],
            [_query("repeat-three"), another_invalid, DoneEvent(TokenUsage(2, 1))],
            _read(_query("corrected", filters={"name": "Witness"})),
            [
                TextChunkEvent(
                    json.dumps({"action": "complete", "evidence_ids": ["root:query:2"]})
                ),
                DoneEvent(TokenUsage(2, 1)),
            ],
        ]
    )
    executed = []

    def execute(_name, args, _context):
        filters = args.get("filters", {})
        executed.append(filters)
        if filters and "name" not in filters:
            return {"status": "error", "code": "invalid_filter"}
        return {"data": [{"name": filters.get("name", "First result")}]}

    runner = _configured_runner(monkeypatch, provider, execute)
    runtime = runner.runtimes["root"]
    asyncio.run(runner.run_task(runtime))

    assert runtime.status == "resolved"
    assert len(provider.seen) == 6
    assert executed == [
        {},
        {"unknownField": 1},
        {"anotherUnknownField": 1},
        {"name": "Witness"},
    ]
