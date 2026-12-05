"""One fact-ready executor pass can avoid resending inspected definitions."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import replace
import json
from typing import Any

import pytest

from general_manager.chat.planned.models import (
    EvidenceRequirement,
    QueryFieldBinding,
    SchemaBinding,
)
from general_manager.chat.planned.scheduler import (
    _Runner,
    _executor_messages,
)
from general_manager.chat.planned.schema_projection import (
    compact_messages,
    logical_messages,
)
from general_manager.chat.providers.base import (
    ChatEvent,
    DoneEvent,
    Message,
    TextChunkEvent,
    TokenUsage,
    ToolCallEvent,
)
from tests.unit.test_chat_planned_action_feedback import _reference, _runner, _task
from tests.unit.test_chat_planned_multi_tool import _BatchProvider

_PROJECT_MARKER = "PROJECT_OVERVIEW_DEFINITION"
_CUSTOMER_MARKER = "CUSTOMER_OVERVIEW_DEFINITION"
_SCHEMA_IDS = ["root:schema:1", "root:schema:2"]
_DATA_ONE = {
    "data": [{"name": "Example X20", "customer": {"name": "Example Customer"}}],
    "total_count": 1,
    "has_more": False,
    "complete": True,
}


def _lookup_requirements(project_view: str) -> tuple[EvidenceRequirement, ...]:
    return (
        EvidenceRequirement(
            "project_schema",
            "schema",
            "Observe the Project query",
            None,
            schema=SchemaBinding("Project", project_view, (), "current"),
        ),
        EvidenceRequirement(
            "customer_schema",
            "schema",
            "Observe the Customer result field",
            None,
            schema=SchemaBinding("Customer", "overview", (), "current"),
        ),
        EvidenceRequirement(
            "record",
            "query",
            "Read the matching project's customer",
            None,
            query_field=QueryFieldBinding("Project", "name"),
        ),
    )


def _schema(manager: str, view: str) -> dict[str, Any]:
    marker = _PROJECT_MARKER if manager == "Project" else _CUSTOMER_MARKER
    # Keep these model inputs large even after deduplication: most information
    # is distinct fields and each unique description, as in production.
    fields = {
        f"field{index:04}": {
            "type": "String",
            "description": f"{marker} option {index:04} includes {index * index:08}.",
        }
        for index in range(160)
    }
    return {
        "manager": manager,
        "schema_view": view,
        "schema_complete": view == "full",
        "snapshot": ("a" if manager == "Project" else "b") * 64,
        "inspection_version": 3,
        "contract_version": 2,
        **(
            {"types": {manager: {"kind": "object", "fields": fields}}}
            if view == "full"
            else {"output_fields": fields}
        ),
    }


def _done(*events: ChatEvent) -> list[ChatEvent]:
    return [*events, DoneEvent(TokenUsage(100, 5))]


def _schema_calls(project_view: str) -> list[ChatEvent]:
    return _done(
        ToolCallEvent(
            "p",
            "get_manager_schema",
            {
                "manager": "Project",
                "view": project_view,
                "requirement_id": "project_schema",
            },
        ),
        ToolCallEvent(
            "c",
            "get_manager_schema",
            {"manager": "Customer", "requirement_id": "customer_schema"},
        ),
    )


def _query(call_id: str = "q", name: str = "Example X20") -> ToolCallEvent:
    return ToolCallEvent(
        call_id,
        "query",
        {
            "manager": "Project",
            "root": "projectList",
            # Name is directly bound; nested customer is selected unchanged.
            "fields": ["name", {"customer": ["name"]}],
            "filters": {"name": name},
        },
    )


def _complete(evidence_id: str) -> list[ChatEvent]:
    return _done(
        TextChunkEvent(
            json.dumps(
                {"action": "complete", "evidence_ids": [*_SCHEMA_IDS, evidence_id]}
            )
        )
    )


def _configure(
    monkeypatch: pytest.MonkeyPatch,
    rounds: list[list[ChatEvent]],
    *,
    project_view: str = "overview",
    result: dict[str, Any] | None = None,
) -> tuple[_Runner, _BatchProvider, list[str]]:
    requirements = _lookup_requirements(project_view)
    task = replace(
        _task(),
        objective="Read the customer's name",
        requirements=requirements,
        completion_criteria=tuple(req.requirement_id for req in requirements),
    )
    runner = _runner(task)
    provider = _BatchProvider(rounds)
    monkeypatch.setattr(
        "general_manager.chat.planned.scheduler.build_profile_provider",
        lambda _: provider,
    )
    calls: list[str] = []

    def execute(name: str, arguments: Mapping[str, Any], context: object) -> object:
        calls.append(name)
        if name == "get_manager_schema":
            return _schema(arguments["manager"], arguments.get("view", "overview"))
        assert name == "query"
        return _DATA_ONE if result is None else result

    runner.callbacks = replace(runner.callbacks, execute_tool=execute)
    return runner, provider, calls


def _wire_size(messages: list[Message]) -> int:
    return sum(len(message.content.encode()) for message in messages)


def _contains_definition(messages: list[Message]) -> bool:
    return any(_PROJECT_MARKER in m.content for m in logical_messages(messages))


def test_fact_ready_projection_keeps_result_and_native_pairs_without_resending_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner, provider, calls = _configure(
        monkeypatch,
        [_schema_calls("overview"), _done(_query()), _complete("root:query:3")],
    )
    runtime = runner.runtimes["root"]
    asyncio.run(runner.run_task(runtime))

    assert runtime.status == "resolved"
    assert runtime.selected_evidence_ids == (*_SCHEMA_IDS, "root:query:3")
    assert calls == ["get_manager_schema", "get_manager_schema", "query"]
    assert _contains_definition(provider.seen[1])

    final = logical_messages(provider.seen[2])
    assert not _contains_definition(final)
    assert all(_CUSTOMER_MARKER not in message.content for message in final)
    evidence = _reference(final)["task_evidence"]
    assert evidence[0] == {
        "evidence_id": _SCHEMA_IDS[0],
        "kind": "schema",
        "payload": {
            "manager": "Project",
            "schema_view": "overview",
            "snapshot": "a" * 64,
            "schema_complete": False,
        },
        "definitions_omitted": True,
        "requirement_ids": ["project_schema"],
    }
    assert evidence[2]["payload"] == _DATA_ONE
    assert evidence[2]["requirement_ids"] == ["record"]
    assert [m.tool_call_id for m in final if m.role == "tool"] == ["p", "c", "q"]
    assert [call.id for m in final for call in m.tool_calls] == ["p", "c", "q"]
    assert [m.tool_result for m in final if m.tool_call_id == "p"] == [
        {"schema_reference": _SCHEMA_IDS[0], "definitions_omitted": True}
    ]
    assert runner.evidence.get(_SCHEMA_IDS[0]).payload() == _schema(
        "Project", "overview"
    )
    assert next(
        m.tool_result for m in runtime.tool_history if m.tool_call_id == "p"
    ) == _schema("Project", "overview")

    full = compact_messages(
        _executor_messages(
            runner.prepared.user_text,
            runtime.task,
            runner.evidence,
            tool_history=runtime.tool_history,
        )
    )
    assert _wire_size(provider.seen[2]) < _wire_size(full) * 0.65


def test_a_request_for_more_work_restores_the_full_view_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner, provider, calls = _configure(
        monkeypatch,
        [
            _schema_calls("overview"),
            _done(_query()),
            _done(_query("q2", "More specific name")),
            _complete("root:query:4"),
        ],
    )
    runtime = runner.runtimes["root"]
    asyncio.run(runner.run_task(runtime))

    assert runtime.status == "resolved"
    assert runtime.selected_evidence_ids == (*_SCHEMA_IDS, "root:query:4")
    assert calls.count("query") == 2
    assert not _contains_definition(provider.seen[2])
    assert _contains_definition(provider.seen[3])


def test_a_block_from_compact_view_is_rechecked_with_full_definitions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner, provider, _calls = _configure(
        monkeypatch,
        [
            _schema_calls("overview"),
            _done(_query()),
            _done(TextChunkEvent('{"action":"block","reason":"manager_unresolved"}')),
            _complete("root:query:3"),
        ],
    )
    runtime = runner.runtimes["root"]
    asyncio.run(runner.run_task(runtime))

    assert runtime.status == "resolved"
    assert not _contains_definition(provider.seen[2])
    assert _contains_definition(provider.seen[3])


@pytest.mark.parametrize(
    ("project_view", "result"),
    [
        ("full", _DATA_ONE),
        (
            "overview",
            {**_DATA_ONE, "total_count": 3, "has_more": True, "complete": False},
        ),
        (
            "overview",
            {**_DATA_ONE, "total_count": 2, "data": _DATA_ONE["data"] * 2},
        ),
    ],
)
def test_explicit_full_schema_incomplete_and_ambiguous_results_keep_definitions(
    monkeypatch: pytest.MonkeyPatch, project_view: str, result: dict[str, Any]
) -> None:
    runner, provider, _calls = _configure(
        monkeypatch,
        [_schema_calls(project_view), _done(_query()), _complete("root:query:3")],
        project_view=project_view,
        result=result,
    )
    runtime = runner.runtimes["root"]
    asyncio.run(runner.run_task(runtime))

    assert runtime.status == "resolved"
    assert _contains_definition(provider.seen[2])
    assert not runtime.compact_completion_attempted
