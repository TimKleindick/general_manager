"""Keep the identifiers a reviewer has to copy literal without changing evidence."""

from copy import deepcopy
from dataclasses import replace
import json

import pytest

from general_manager.chat.planned import schema_projection as codec


def review(key="daily_report_from_verified_project_rows"):
    ids = [f"{key}:query:1"] + [f"{key}:calculation:{i}" for i in range(2, 8)]
    return {
        "task": {"task_id": key},
        "task_evidence": [
            {
                "evidence_id": record,
                "dependent_ids": ids[:1],
                "payload": {"data": ["repeated value " * 18, n]},
            }
            for n, record in enumerate(ids)
        ],
        "read_review": {"evidence_ids": ids},
    }


@pytest.mark.parametrize("key", ["daily_report_from_verified_project_rows", "x" * 91])
def test_review_id_list_stays_literal_in_the_executor_message(key):
    reference = review(key)
    expected = deepcopy(reference)
    message = codec.reference_message(reference, (), reference_scope="executor")
    projection = codec.project_reference(
        reference, (), reference_binding=message.reference_binding
    )
    assert projection["reference"]["read_review"] == expected["read_review"]
    assert reference == expected
    (sent,) = codec.compact_messages([message])
    assert (
        json.loads(sent.content.split("=", 1)[1])["read_review"]
        == expected["read_review"]
    )
    assert codec.logical_messages([sent]) == [message]
    assert len(sent.content) < len(message.content)
    assert (
        codec.expand_reference(
            codec.transport_projection(sent.content),
            reference,
            (),
            reference_binding=message.reference_binding,
        )
        == expected
    )


@pytest.mark.parametrize("sentinel", ["~0", {"$gm_ref": 0}, {"$gm_shape": [0, []]}])
def test_marker_shaped_literal_never_turns_into_a_different_evidence_id(sentinel):
    reference = review()
    reference["read_review"]["evidence_ids"].append(sentinel)
    message = codec.reference_message(reference, (), reference_scope="executor")
    (sent,) = codec.compact_messages([message])
    assert codec.logical_messages([sent]) == [message]
    assert (
        json.loads(sent.content.split("=", 1)[1])["read_review"]
        == reference["read_review"]
    )


def test_a_changed_review_does_not_pass_the_original_binding():
    reference = review()
    message = codec.reference_message(reference, (), reference_scope="executor")
    modified = replace(message, content=message.content.replace(":query:1", ":query:9"))
    with pytest.raises(ValueError):
        codec.compact_messages([modified])
    reference["read_review"]["evidence_ids"].reverse()
    with pytest.raises(ValueError):
        codec.project_reference(
            reference, (), reference_binding=message.reference_binding
        )
