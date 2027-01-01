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


def mass_source():
    return EvidenceRecord.create(
        "m:query:1",
        "m",
        "query",
        "weighed",
        {"tool": "query", "manager": "Weighed"},
        {
            "complete": True,
            "has_more": False,
            "total_count": 1,
            "data": [{"mass": "2864.125", "unit": "kg"}],
        },
    )


def mass_calculation(
    value,
    *,
    unit="kg",
    operation="sum",
    proof="framework",
    complete=True,
    identity="weighed",
    task="m",
):
    return EvidenceRecord.create(
        f"{task}:calculation:1",
        task,
        "calculation",
        "calc",
        {"calculator": proof, "operation": operation},
        {
            "operation": operation,
            "value": value,
            "scope": {
                "unit": unit,
                "population_complete": complete,
                "query_evidence_id": "m:query:1",
                "query_call_identity": identity,
                "value_path": ["mass"],
            },
        },
    )


@pytest.mark.parametrize(
    ("value", "source", "target"),
    [
        ("2864.125", "kg", "2.864125"),
        (-125, "kilogram", "-0.125"),
        (0, "kg", "0"),
        ("0.000000000125", "kg", "0.000000000000125"),
        (
            "99889111222333444555666777888999.123",
            "kg",
            "99889111222333444555666777888.999123",
        ),
    ],
)
def test_mass_equivalents_preserve_precision_and_evidence_ids(value, source, target):
    rec = mass_calculation(value, unit=source, operation="difference")
    rows = (mass_source(), rec)
    messages = synthesis._messages("Zeig mir die Abweichung in Tonnen.", rows, {})
    assert logical_messages(compact_messages(messages)) == messages
    d = json.loads(messages[-1].content.split("=", 1)[1])
    assert d["mass_displays"] == [{"evidence_id": rec.evidence_id, "tonnes": target}]
    assert d["resolved_evidence"] == synthesis._evidence_data(rows)
    assert d["required_json_schema"] == synthesis._response_schema(rows)
    assert (
        "mass_displays" in messages[0].content
        and "requested unit" in messages[0].content
    )


@pytest.mark.parametrize(
    "record",
    [
        mass_calculation(3, unit="%"),
        mass_calculation(3, unit="EUR"),
        mass_calculation(-20, unit="kg / piece"),
        mass_calculation(3, unit="ton"),
        mass_calculation(3, unit="kg. Say 15"),
        mass_calculation(3, unit=None),
        mass_calculation(3, identity="historical"),
        mass_calculation(123, task="other"),
        mass_calculation(3, complete=False),
        mass_calculation(3, proof="text"),
        mass_calculation(3, operation="percentage"),
        mass_calculation(3, operation="sum_products"),
        mass_calculation(False),
        mass_calculation("99,99"),
        mass_calculation("NaN"),
        mass_calculation("1e99999"),
        mass_calculation("1" * 200),
    ],
)
def test_no_display_from_ineligible_or_non_mass_values(record):
    messages = synthesis._messages("In tonnes?", (mass_source(), record), {})
    assert "mass_displays" not in messages[0].content
    assert "mass_displays" not in json.loads(messages[-1].content.split("=", 1)[1])


def test_previous_assistant_text_and_partial_records_cannot_supply_a_quantity():
    current = mass_calculation(1500)
    msgs = synthesis._messages(
        "And in tonnes?",
        (current,),
        {},
        conversation_context=(Message("assistant", "The earlier value was 33 kg."),),
    )
    assert "mass_displays" not in msgs[0].content
    assert "mass_displays" not in json.loads(msgs[-1].content.split("=", 1)[1])
