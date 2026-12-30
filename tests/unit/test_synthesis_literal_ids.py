"""Text adapters see the transported contract before logical expansion."""

import json

import pytest

from experiments.siwc_eval.provider import payload
from general_manager.chat.planned import schema_projection as codec, synthesis
from general_manager.chat.planned.evidence import EvidenceRecord


def messages_for(identifier, retry):
    records = (
        EvidenceRecord.create(
            identifier,
            "t",
            "query",
            "read",
            {"manager": "Ledger"},
            {"data": [{"note": "~17", "$gm_ref": "opaque"}], "complete": True},
        ),
        EvidenceRecord.create(
            "t:calculation:2",
            "t",
            "calculation",
            "sum",
            {},
            {
                "operands": [
                    {"evidence_id": identifier, "path": ["values", i, "amount"]}
                    for i in range(150)
                ]
            },
        ),
    )
    return synthesis._messages(
        "Total",
        records,
        {"resolved_task_ids": ["t"]},
        previous_rejection={"code": "invalid_synthesis_response"} if retry else None,
    )


@pytest.mark.parametrize("retry", [False, True])
@pytest.mark.parametrize(
    "identifier", ["ledger_task:query:1", "ledger_" + "x" * 90 + ":query:1"]
)
def test_text_contract_uses_the_structured_providers_literal_ids(identifier, retry):
    source = messages_for(identifier, retry)
    logical = json.loads(source[-1].content.split("=", 1)[1])
    wire = codec.compact_messages(source)
    assert wire[-1].logical_content == source[-1].content
    assert codec.logical_messages(wire) == source
    assert wire[:-1] == source[:-1]
    assert len(json.dumps(payload("test", wire, []))) < len(
        json.dumps(payload("test", source, []))
    )
    sent = json.loads(wire[-1].content.split("=", 1)[1])
    assert sent["schema_transport"]["format"] == codec.SYNTHESIS_REFERENCE_VERSION
    assert sent["required_json_schema"] == logical["required_json_schema"]
    choices = sent["required_json_schema"]["oneOf"][0]["properties"]["evidence_ids"][
        "items"
    ]["enum"]
    assert choices == sorted([identifier, "t:calculation:2"])
    assert synthesis._parse_result(
        json.dumps({"answer": "OK", "evidence_ids": [identifier]}), frozenset(choices)
    )[1] == (identifier,)


@pytest.mark.parametrize("invalid", ["~3", "query:1", "foreign:query:1"])
def test_transport_tokens_suffixes_and_foreign_ids_are_never_resolved(invalid):
    eligible = frozenset(["a:query:1", "b:query:1"])
    with pytest.raises(synthesis._InvalidSynthesisResponseError, match="ineligible"):
        synthesis._parse_result(
            json.dumps({"answer": "OK", "evidence_ids": [invalid]}), eligible
        )


def test_literal_token_like_id_stays_literal_and_cannot_choose_another_record():
    source = messages_for("~17", False)
    wire = codec.compact_messages(source)
    raw = json.loads(wire[-1].content.split("=", 1)[1])
    logical = json.loads(source[-1].content.split("=", 1)[1])
    assert raw["required_json_schema"] == logical["required_json_schema"]
    assert codec.logical_messages(wire) == source
    assert synthesis._parse_result(
        '{"answer":"A","evidence_ids":["~17"]}', frozenset(["~17", "another"])
    )[1] == ("~17",)


def test_structured_dispatch_sees_the_same_contract_as_the_text_adapter():
    import asyncio
    from general_manager.chat.planned.provider_calls import complete_provider_round
    from general_manager.chat.providers.base import (
        DoneEvent,
        TextChunkEvent,
        TokenUsage,
    )

    source = messages_for("t:query:1", False)
    expected = json.loads(source[-1].content.split("=", 1)[1])["required_json_schema"]
    checked = []

    class Provider:
        async def complete_structured(self, messages, tools, *, response_schema):
            sent = json.loads(messages[-1].content.split("=", 1)[1])
            assert sent["required_json_schema"] == response_schema == expected
            checked.append(True)
            yield TextChunkEvent('{"answer":"ok","evidence_ids":["t:query:1"]}')
            yield DoneEvent(TokenUsage())

    asyncio.run(
        complete_provider_round(Provider(), source, [], 5, response_schema=expected)
    )
    assert checked == [True]


@pytest.mark.parametrize("retry", [False, True])
def test_text_provider_gets_the_answer_prefix_before_generating_prose(retry):
    identifier = "source:query:1"
    messages = messages_for(identifier, retry)
    sent = payload("test", codec.compact_messages(messages), [])
    instructions = " ".join(
        line["content"] for line in sent["input"] if line["role"] == "developer"
    )
    assert '{"answer":"' in instructions
    assert "evidence_ids" in instructions and "clarification" in instructions
    assert identifier not in instructions
    malformed = 'Some unquoted prose.","evidence_ids":["source:query:1"]}'
    with pytest.raises(json.JSONDecodeError):
        synthesis._parse_result(malformed, frozenset([identifier]))
    text = 'A "quoted" response.' + chr(10) + "Second line."
    response = json.dumps({"answer": text, "evidence_ids": [identifier]})
    assert synthesis._parse_result(response, frozenset([identifier]))[0] == text


def test_clarification_without_evidence_keeps_the_base_output_contract():
    messages = synthesis._messages("Which period?", (), {})
    data = json.loads(messages[-1].content.split("=", 1)[1])
    assert not data["resolved_evidence"]
    assert "clarification" in messages[0].content
    assert '{"answer":"' not in messages[0].content


@pytest.mark.parametrize("data", [[], [{"value": 0}]])
def test_data_format_instruction_uses_current_rows(data):
    record = EvidenceRecord.create(
        "r:query:1",
        "r",
        "query",
        "read",
        {"tool": "query"},
        {"data": data, "complete": True},
    )
    messages = synthesis._messages("Which period?", (record,), {})
    assert ('{"answer":"' in messages[0].content) is bool(data)
