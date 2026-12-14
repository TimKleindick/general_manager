"""A known observation can answer part of a crossing question independently of event time."""

import json

import pytest

from general_manager.chat.planned import synthesis
from general_manager.chat.planned.evidence import EvidenceRecord


@pytest.mark.parametrize(
    ("operator", "readings", "complete"),
    [
        ("<", [12, None, 7], True),
        (">", [12, 17, 0], True),
        ("<", [None, 0], False),
        (">", [None, 12], False),
        ("<=", [12, None], True),
        (">=", [None, 12], False),
    ],
)
def test_first_match_preserves_observations_and_requires_separate_event_proof(
    operator, readings, complete
):
    question = f"When did the reading first satisfy {operator} 12 volts?"
    payload = {
        "complete": complete,
        "has_more": not complete,
        "data": [
            {"day": day, "value": value, "unit": "volt"}
            for day, value in enumerate(readings, 1)
        ],
    }
    evidence = EvidenceRecord.create(
        "trace:query:2", "trace", "query", "read", {}, payload
    )
    rule, data = synthesis._messages(question, (evidence,), {})
    reference = json.loads(data.content.split("=", 1)[1])
    assert reference["original_request"] == question
    (record,) = reference["resolved_evidence"]
    assert record["payload"] == payload
    assert record["evidence_id"] == evidence.evidence_id
    assert "earliest documented match" in rule.content
    assert "date or period, value and unit" in rule.content
    assert "exact operator" in rule.content and "comparable" in rule.content
    assert "missing is not zero" in rule.content
    assert "no match observed" in rule.content
    assert "actual first crossing only" in rule.content
    assert "12 volts" not in rule.content
