"""Check dispatch and grounding separately from the model's wording."""

import json

import pytest

from general_manager.chat.planned import synthesis
from general_manager.chat.planned.evidence import EvidenceRecord
from general_manager.chat.planned.schema_projection import (
    compact_messages,
    logical_messages,
)
from general_manager.chat.providers.base import Message


def record(task, kind, data):
    return EvidenceRecord.create(
        f"{task}:{kind}", task, kind, "read", {"origin": "test"}, data
    )


@pytest.mark.parametrize("retry", [False, True])
def test_explanation_uses_only_the_current_basis_and_respects_output_scope(retry):
    current = record("now", "calculation", {"value": 31, "unit": "%"})
    stale = record("past", "calculation", {"value": 997, "unit": "kg"})
    coverage = {"resolved_task_ids": ["now"]}
    eligible = synthesis._eligible_records((current, stale), coverage)
    source = synthesis._messages(
        "And the share?",
        eligible,
        coverage,
        conversation_context=(Message("assistant", "Previous amount 997 kg"),),
        previous_rejection={"code": "invalid_synthesis_response"} if retry else None,
    )
    sent = compact_messages(source)
    assert logical_messages(sent) == source
    assert len(sent) == 2
    assert sent[0].role == "system"
    rule = sent[0].content.removeprefix(synthesis._SYNTHESIS_INSTRUCTION)
    assert "rate or share" in rule
    assert "same scope" in rule
    assert "result alone" in rule
    assert "missing" in rule and "zero" in rule
    assert "997" not in rule
    ref = json.loads(source[-1].content.split("=", 1)[1])
    assert ref["required_json_schema"] == synthesis._response_schema((current,))
    assert ref["resolved_evidence"] == synthesis._evidence_data((current,))
    assert ref["conversation_context"][-1]["content"] == "Previous amount 997 kg"


def test_history_cannot_activate_guidance_or_make_old_values_citable():
    current = record("now", "query", {"data": [], "complete": True})
    stale = record("past", "calculation", {"value": 997})
    coverage = {"resolved_task_ids": ["now"]}
    eligible = synthesis._eligible_records((current, stale), coverage)
    messages = synthesis._messages(
        "And the share?",
        eligible,
        coverage,
        conversation_context=(Message("assistant", "Historical total 997"),),
    )
    assert messages[0].content == synthesis._SYNTHESIS_INSTRUCTION
    with pytest.raises(synthesis._InvalidSynthesisResponseError, match="ineligible"):
        synthesis._parse_result(
            json.dumps({"answer": "old", "evidence_ids": [stale.evidence_id]}),
            frozenset(r.evidence_id for r in eligible),
            records=eligible,
        )


@pytest.mark.parametrize(
    "answer", ["31%", "31%. The amounts are unavailable for this scope."]
)
def test_result_only_and_valid_partial_are_still_allowed(answer):
    current = record("now", "calculation", {"value": 31, "unit": "%"})
    ids = (current.evidence_id,)
    assert synthesis._parse_result(
        json.dumps({"answer": answer, "evidence_ids": ids}),
        frozenset(ids),
        records=(current,),
    ) == (answer, ids)
