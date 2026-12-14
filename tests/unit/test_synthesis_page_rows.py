"""Synthesis may compress authorized schemas, without changing citation scope."""

from copy import deepcopy
import json

import pytest

from experiments.siwc_eval.provider import payload
from general_manager.chat.planned import schema_projection as codec, synthesis
from general_manager.chat.planned.evidence import EvidenceRecord
from general_manager.chat.providers.base import Message
from tests.unit.test_executor_page_rows import overview


def messages(current, old=None, *, origin="conversation", provenance=None, data=None):
    history = []
    if old is not None:
        text = "Historical tool data (get_manager_schema): " + json.dumps(
            old, sort_keys=True
        )
        history.append(
            codec.with_historical_schema(
                Message("assistant", text),
                tool_name="get_manager_schema",
                tool_result=old,
                binding={
                    "conversation_id": origin,
                    "message_id": "7",
                    "tool_args": {"manager": old["manager"]},
                },
            )
        )
    source = {
        "manager": current["manager"],
        "snapshot": current.get("snapshot") or "d" * 64,
        "kind": "schema",
        "tool": "get_manager_schema",
        "schema_view": "overview",
    }
    records = (
        EvidenceRecord.create(
            "current:schema:3",
            "current",
            "schema",
            "schema-read",
            source if provenance is None else provenance,
            current,
        ),
        EvidenceRecord.create(
            "current:query:9",
            "current",
            "query",
            "visible-page",
            {"manager": current["manager"]},
            {
                "complete": True,
                "data": [
                    {"area": None, "measured": 0, "unit": "m²"}
                    if data is None
                    else data
                ],
            },
        ),
    )
    return synthesis._messages(
        "Available areas?",
        records,
        {"resolved_task_ids": ["current"]},
        conversation_context=history,
    )


@pytest.mark.parametrize("current_large", [False, True])
def test_synthesis_page_rows_preserve_scope_and_literal_citations(current_large):
    current = overview(280 if current_large else 3)
    previous = overview(3 if current_large else 280)
    previous["snapshot"] = "e" * 64
    previous["output_fields"]["bookedArea0001List"]["description"] = (
        "Previous units were acres"
    )
    source = messages(current, previous)
    wire = codec.compact_messages(source)
    assert wire[0] == source[0]
    original = json.loads(source[1].content.split("=", 1)[1])
    encoded = json.loads(wire[1].content.split("=", 1)[1])
    assert codec.logical_messages(wire) == source
    assert codec._dump(original["required_json_schema"]) == codec._dump(
        encoded["required_json_schema"]
    )
    assert encoded["required_json_schema"]["oneOf"][0]["properties"]["evidence_ids"][
        "items"
    ]["enum"] == ["current:query:9", "current:schema:3"]
    assert len(json.dumps(payload("fake", wire, []))) < 200000
    proj = codec.transport_projection(wire[1].content)
    assert proj["format"] == "gm.reference-data/6"
    assert [v["source"] for v in proj["occurrences"]] == [
        "synthesis_reference",
        "synthesis_schema",
        "history_schema",
    ]
    other = messages(current, previous, origin="other")[1]
    assert source[1].content == other.content
    with pytest.raises(ValueError, match="invalid_schema_projection"):
        codec.expand_reference(
            proj,
            original,
            other.schema_slots,
            reference_binding=other.reference_binding,
        )
    for key in ("id", "role", "source", "instruction", "shape"):
        bad = deepcopy(proj)
        if key == "id":
            bad["reference"]["required_json_schema"]["oneOf"][0]["properties"][
                "evidence_ids"
            ]["items"]["enum"][0] = "old:query:9"
        if key == "role":
            bad["format"] = codec.HISTORY_PAGE_VERSION
        if key == "source":
            bad["occurrences"][1]["binding"] = bad["occurrences"][2]["binding"]
        if key == "instruction":
            bad["instruction"] = "different"
        if key == "shape":
            bad = json.loads(
                json.dumps(proj).replace("Previous units were acres", "Changed", 1)
            )
        assert bad != proj
        with pytest.raises(ValueError, match="invalid_schema_projection"):
            codec.expand_reference(
                bad,
                original,
                source[1].schema_slots,
                reference_binding=source[1].reference_binding,
            )


@pytest.mark.parametrize(
    "case", ["small", "query", "version", "field", "origin", "snapshot", "ambiguous"]
)
def test_synthesis_page_fallback_never_promotes_other_data(case):
    current = overview(3 if case in {"small", "query"} else 280)
    if case == "version":
        current["inspection_version"] = 11
    if case == "field":
        current["output_fields"].popitem()
    if case == "snapshot":
        current["snapshot"] = None
    if case == "ambiguous":
        current["relations"] = {"$gm_pages": []}
    source = messages(
        current,
        provenance={"manager": "unrelated"} if case == "origin" else None,
        data=overview(280) if case == "query" else None,
    )
    wire = codec.compact_messages(source)
    assert codec.logical_messages(wire) == source
    assert "gm.reference-data/6" not in wire[-1].content
    if case not in {"small", "ambiguous"}:
        assert len(json.dumps(payload("fake", wire, []))) > 200000


def test_synthesis_obeys_provider_and_validator_contract():
    import asyncio
    from general_manager.chat.providers.base import (
        TextChunkEvent,
        DoneEvent,
        TokenUsage,
    )
    from general_manager.chat.planned.provider_calls import complete_provider_round

    source = messages(overview(280))
    schema = json.loads(source[-1].content.split("=", 1)[1])["required_json_schema"]
    seen = []

    class Provider:
        async def complete_structured(self, messages, tools, *, response_schema):
            encoded = json.loads(messages[-1].content.split("=", 1)[1])
            assert response_schema == encoded["required_json_schema"] == schema
            assert encoded["schema_transport"]["format"] == "gm.reference-data/6"
            seen.append(True)
            yield TextChunkEvent('{"answer":"ok","evidence_ids":["current:query:9"]}')
            yield DoneEvent(TokenUsage())

    asyncio.run(
        complete_provider_round(Provider(), source, [], 15, response_schema=schema)
    )
    assert seen == [True]
    allowed = frozenset(
        schema["oneOf"][0]["properties"]["evidence_ids"]["items"]["enum"]
    )
    for ids in (["old:query:9"], ["query:9"], ["current:query:9"] * 2, []):
        with pytest.raises(ValueError):
            synthesis._parse_result(
                json.dumps({"answer": "ok", "evidence_ids": ids}), allowed
            )
