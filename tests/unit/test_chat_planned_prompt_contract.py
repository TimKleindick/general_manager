"""Preserve the reviewed role instructions and verbatim application context."""

from dataclasses import replace
from hashlib import sha256

import pytest

from general_manager.chat.planned.evidence import EvidenceStore
from general_manager.chat.planned.models import EvidenceRequirement, SchemaBinding
from general_manager.chat.planned.planner import _request_messages
from general_manager.chat.planned.scheduler import _executor_messages
from general_manager.chat.planned.synthesis import _messages
from general_manager.chat.providers.base import Message
from tests.unit.test_chat_planned_scheduler import _task


APPLICATION = "Application calendar and business definitions must remain verbatim."
HISTORY = [
    Message("user", "Assess the selected records."),
    Message("assistant", "Which metric should I use?"),
    Message("user", "Use the observed shipment quantities."),
]


def role_messages(role):
    request = HISTORY[-1].content
    if role == "planner":
        return _request_messages(
            request, HISTORY, {}, correction=False, configured_context=APPLICATION
        )
    if role == "synthesis":
        return _messages(request, (), {}, APPLICATION, HISTORY)
    task = replace(
        _task("read"),
        requirements=(
            EvidenceRequirement(
                "schema",
                "schema",
                "Observe selected definitions",
                None,
                schema=SchemaBinding("Shipment", "detail", (), "current"),
            ),
            EvidenceRequirement("rows", "query", "Read complete quantities", None),
            EvidenceRequirement(
                "total", "calculation", "Sum quantities", "sum", binding_required=True
            ),
        ),
        completion_criteria=("schema", "rows", "total"),
    )
    return _executor_messages(
        request,
        task,
        EvidenceStore(),
        configured_context=APPLICATION,
        conversation_context=HISTORY,
    )


@pytest.mark.parametrize(
    "role,expected_digest",
    [
        ("planner", "fad6ef5e3553472f5aa1117cd1cb47610503e275dd0f8a86a91acc98c6e2b4fe"),
        (
            "executor",
            "fdea114765270dcc204246159437b201dbf17571b059543e48edd6399c9597ac",
        ),
        (
            "synthesis",
            "18adc2d8f1246671cfd45a6c1cff635070e88b256ab6c58251aa2d4753cceda3",
        ),
    ],
)
def test_role_system_instructions_match_reviewed_contract(role, expected_digest):
    # The scalar-schema A/B at b75c0ab7 predates the readable-label policy.
    # Pin readable labels and targeted guidance for schema parameter and filter
    # descriptions. This does not substitute for a live evaluation.
    messages = role_messages(role)
    systems = [message.content for message in messages if message.role == "system"]
    assert systems.count(APPLICATION) == 1
    instructions = [text for text in systems if text != APPLICATION]
    assert sha256("\n".join(instructions).encode()).hexdigest() == expected_digest


def test_executor_mentions_local_filter_descriptions():
    instructions = " ".join(
        message.content
        for message in role_messages("executor")
        if message.role == "system"
    )
    assert "follow any filter_descriptions for their argument values" in instructions


def test_synthesis_keeps_source_scope_and_cutoff_in_the_user_facing_answer():
    instructions = " ".join(
        message.content
        for message in role_messages("synthesis")
        if message.role == "system"
    )
    assert "lead with the requested result" in instructions
    assert "the covered date range when it matters" in instructions
    assert "Ask before substituting a narrower interval" in instructions
    assert "do not invent links or expose internal evidence IDs" in instructions


def test_synthesis_withholds_alternate_period_numbers_until_consented():
    instructions = " ".join(
        message.content
        for message in role_messages("synthesis")
        if message.role == "system"
    )
    assert "Until the user agrees, withhold all metric values" in instructions
    assert "even as an alternative or inside the question" in instructions
    assert "name the verified interval or cutoff rather than the value" in instructions


def test_unidentified_source_edition_has_a_question_without_metric_claims():
    from general_manager.chat.planned.clarification import render_clarification
    from general_manager.chat.planned.choice_context import clarification_metadata

    question = render_clarification(
        {"language": "de", "requirements": ["source_edition"]}
    )
    assert (
        question
        == "Welche Ausgabe soll ich verwenden? Bitte nenne den Monat oder das Veröffentlichungsdatum."
    )
    metadata = clarification_metadata(question, "Bitte nutze eine ältere Ausgabe.")
    assert metadata is not None
    assert metadata["gm_clarification"]["topics"] == ["source_edition"]
    instructions = " ".join(
        message.content
        for message in role_messages("planner")
        if message.role == "system"
    )
    assert "Do not plan metric reads across candidate editions" in instructions


def test_unproved_comparison_preserves_independent_source_answers():
    planner = " ".join(
        message.content
        for message in role_messages("planner")
        if message.role == "system"
    )
    synthesis = " ".join(
        message.content
        for message in role_messages("synthesis")
        if message.role == "system"
    )
    assert "give each independently useful operand its own root task" in planner
    assert "report the grounded source measures separately" in synthesis
    assert (
        "Never subtract, divide, convert or calculate a comparison in prose"
        in synthesis
    )


def test_explicit_native_unit_conflict_does_not_require_speculative_conversion_work():
    planner = " ".join(
        message.content
        for message in role_messages("planner")
        if message.role == "system"
    )
    assert "do not add a generic conversion-discovery root" in planner
    assert "unless you can name a documented, applicable conversion route" in planner
    assert (
        "different units do not prove that a suitable conversion is impossible"
        in planner
    )
