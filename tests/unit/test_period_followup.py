"""Cross-period planning is guidance, never a grant to reuse prior results."""

import json

import pytest

from general_manager.chat.planned import synthesis
from general_manager.chat.planned.evidence import EvidenceRecord
from general_manager.chat.planned.planner import _request_messages
from general_manager.chat.providers.base import Message


@pytest.mark.parametrize("correction", [False, True])
def test_planner_distinguishes_implication_from_replacement(correction: bool) -> None:
    current = "Does that mean each store met the goal every week?"
    history = [
        Message("user", "Was the region on target for the quarter?"),
        Message("assistant", "The previous report said 91%."),
        Message("user", current),
    ]
    messages = _request_messages(current, history, {}, correction=correction)
    rule = messages[0].content
    assert "aggregate holds in every subperiod" in rule
    assert "verify and explicitly compare both levels" in rule
    assert "entity, period, source, scenario and basis" in rule
    assert "single-level requests" in rule
    assert "never substitute rates" in rule
    assert "prior assistant claims are not record evidence" in rule
    assert "91%" not in rule
    assert (
        json.loads(messages[-1].content.split("=", 1)[1])["original_request"] == current
    )


@pytest.mark.parametrize(
    "override",
    [
        "Only February next year, please.",
        "Compare the periods for store B instead.",
        "Use the approved forecast only.",
    ],
)
def test_explicit_override_is_preserved_and_history_cannot_authorize_a_total(
    override: str,
) -> None:
    history = [Message("assistant", "Store A met its annual goal in the earlier plan.")]
    messages = _request_messages(
        override, [*history, Message("user", override)], {}, correction=False
    )
    ref = json.loads(messages[-1].content.split("=", 1)[1])
    assert (
        ref["original_request"]
        == ref["conversation_context"][-1]["content"]
        == override
    )
    assert override not in messages[0].content
    assert "Honor explicit changes" in messages[0].content
    current = EvidenceRecord.create(
        "now:query", "now", "query", "read", {}, {"complete": True, "data": []}
    )
    old = EvidenceRecord.create(
        "old:query", "old", "query", "read", {}, {"data": [{"annual": 91}]}
    )
    coverage = {"resolved_task_ids": ["now"]}
    eligible = synthesis._eligible_records((old, current), coverage)
    assert eligible == (current,)
    with pytest.raises(synthesis._InvalidSynthesisResponseError, match="ineligible"):
        synthesis._parse_result(
            json.dumps({"answer": "Earlier value", "evidence_ids": [old.evidence_id]}),
            frozenset([current.evidence_id]),
            records=eligible,
        )
