"""A first occurrence has its own population even after a comparison."""

import json

import pytest

from general_manager.chat.planned import synthesis
from general_manager.chat.planned.evidence import EvidenceRecord
from general_manager.chat.planned.planner import _request_messages
from general_manager.chat.providers.base import Message


@pytest.mark.parametrize("correction", [False, True])
@pytest.mark.parametrize(
    "request_text",
    [
        "When did stock first drop below 16 pieces?",
        "Among just those two checks, which was the first below 16 pieces?",
    ],
)
def test_scope_and_order_for_a_first_occurrence(
    correction: bool, request_text: str
) -> None:
    history = [
        Message(
            "user",
            "Compare only the opening and closing stock checks for shop A last week.",
        ),
        Message("assistant", "Both figures refer to counted units."),
        Message("user", request_text),
    ]
    messages = _request_messages(request_text, history, {}, correction=correction)
    rule = messages[0].content
    ref = json.loads(messages[-1].content.split("=", 1)[1])
    assert ref["original_request"] == request_text
    assert ref["conversation_context"] == [
        dict(role=m.role, content=m.content) for m in history
    ]
    assert "first occurrence or threshold crossing" in rule
    assert "prior comparison pair" in rule
    assert "explicit continuing or renewed restrictions" in rule
    assert "full authorized sequence" in rule
    assert "intervening observations and all pages" in rule
    assert "retain ties" in rule and "exact comparator" in rule
    assert "earliest documented match" in rule
    assert "earliest observed" in rule and "missing measurements" in rule
    assert "actual transition" in rule
    assert "16 pieces" not in rule and "shop A" not in rule


def test_prior_comparison_is_not_a_current_source() -> None:
    records = tuple(
        EvidenceRecord.create(task + ":query", task, "query", "read", {}, payload)
        for task, payload in [
            ("pair", {"data": [{"count": 4}], "complete": True}),
            (
                "sequence",
                {
                    "data": [{"count": 16}, {"count": None}, {"count": 0}],
                    "complete": True,
                    "total_count": 3,
                    "has_more": False,
                },
            ),
        ]
    )
    eligible = synthesis._eligible_records(records, {"resolved_task_ids": ["sequence"]})
    assert eligible == (records[1],)

    def parse(source: str) -> tuple[str, tuple[str, ...]]:
        return synthesis._parse_result(
            json.dumps(
                {
                    "answer": "The last check recorded zero pieces.",
                    "evidence_ids": [source],
                }
            ),
            frozenset([records[1].evidence_id]),
            records=eligible,
        )

    assert parse(records[1].evidence_id)[1] == (records[1].evidence_id,)
    with pytest.raises(synthesis._InvalidSynthesisResponseError, match="ineligible"):
        parse(records[0].evidence_id)
