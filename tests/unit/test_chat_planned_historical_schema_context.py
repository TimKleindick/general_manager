"""Bound the cost of previous schema inspections without dropping chat context."""

import json
from hashlib import sha256
from types import SimpleNamespace

import pytest

from general_manager.chat.models import provider_messages_from_context
from general_manager.chat.planned.evidence import EvidenceStore
from general_manager.chat.planned.models import PlannedTask
from general_manager.chat.planned.scheduler import _executor_messages
from general_manager.chat.planned.schema_projection import compact_messages
from general_manager.chat.planned.synthesis import _messages as synthesis_messages
from general_manager.chat.providers.base import Message

QUESTION = "Name a project I can see."
ANSWER = "Earlier we discussed the pilot project."
QUERY_DATA = '{"data":[{"name":"Previously visible project"}]}'


def _history() -> list[Message]:
    stored = []
    for index in range(3):
        schema = {
            "contract_version": 2,
            "inspection_version": 3,
            "manager": "Project",
            "schema_view": "overview",
            "schema_complete": False,
            "snapshot": str(index + 1) * 64,
            "output_fields": {
                f"field_{number}": {
                    "type": "String",
                    "description": sha256(f"{index}:{number}".encode()).hexdigest(),
                }
                for number in range(420)
            },
        }
        stored.append(
            SimpleNamespace(
                pk=index + 1,
                conversation_id=1,
                role="tool",
                content=json.dumps(schema, sort_keys=True),
                tool_name="get_manager_schema",
                tool_args={"manager": "Project"},
                tool_result=schema,
                tool_call_id=None,
            )
        )
    return [
        Message("assistant", ANSWER),
        Message("assistant", QUERY_DATA),
        *provider_messages_from_context(stored),
        Message("user", QUESTION),
    ]


def _role_messages(role: str, history: list[Message]) -> list[Message]:
    if role == "executor":
        task = PlannedTask("task_1", QUESTION, (), (), (), ())
        return _executor_messages(
            QUESTION, task, EvidenceStore(), conversation_context=history
        )
    return synthesis_messages(QUESTION, (), {}, conversation_context=history)


@pytest.mark.parametrize("role", ["executor", "synthesizer"])
def test_historical_schema_uses_small_reload_references(role: str) -> None:
    history = _history()
    old_payloads = [message.content for message in history[2:5]]
    assert sum(map(len, old_payloads)) > 130_000

    messages = _role_messages(role, history)
    reference = next(
        json.loads(message.content.split("=", 1)[1])
        for message in messages
        if message.content.startswith(("REFERENCE_DATA=", "RESOLVED_REFERENCE_DATA="))
    )
    contents = [entry["content"] for entry in reference["conversation_context"]]
    assert contents[:2] == [ANSWER, QUERY_DATA]
    assert contents[-1] == QUESTION
    assert len(contents[2:5]) == 3
    for content in contents[2:5]:
        prefix = "HISTORICAL_SCHEMA_REFERENCE="
        assert content.startswith(prefix)
        pointer = json.loads(content.removeprefix(prefix))
        assert pointer["reload"]["arguments"] == {
            "manager": "Project",
            "view": "overview",
        }
        assert pointer["current_schema_or_completion_authority"] is False
    assert [message.content for message in history[2:5]] == old_payloads

    def wire_bytes(messages: list[Message]) -> int:
        return sum(
            len(message.content.encode()) for message in compact_messages(messages)
        )

    baseline = _role_messages(role, [history[0], history[1], history[-1]])
    assert wire_bytes(messages) - wire_bytes(baseline) < 4_000
