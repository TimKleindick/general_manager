"""Preserve the reviewed role instructions and verbatim application context."""

from dataclasses import replace
from hashlib import sha256
import json

import pytest

from general_manager.chat.planned.evidence import EvidenceStore
from general_manager.chat.planned.models import (
    CalculationBinding,
    EvidenceRequirement,
    SchemaBinding,
)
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
            "490cd19063722e4415001a36953bee9cf77cf747a28826c1870e60c88918bc81",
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


@pytest.mark.parametrize("complete", [False, True])
def test_deferred_group_binding_renders_only_compatible_action_paths(complete):
    from general_manager.chat.planned.evidence import EvidenceRecord

    task = replace(
        _task("read"),
        requirements=(
            EvidenceRequirement("rows", "query", "Read complete quantities", None),
            EvidenceRequirement(
                "total", "calculation", "Sum quantities", "sum", binding_required=True
            ),
            EvidenceRequirement(
                "other",
                "calculation",
                "Compare earlier results",
                "difference",
                binding_required=True,
            ),
        ),
        completion_criteria=("rows", "total", "other"),
    )
    store = EvidenceStore()
    store.add(
        EvidenceRecord.create(
            "q",
            "read",
            "query",
            "query",
            {},
            {
                "data": [{"entity": "West", "quantity": 3}],
                "complete": complete,
                "has_more": not complete,
                "total_count": 1 if complete else 2,
            },
        ),
        requirement=task.requirements[0],
    )
    messages = _executor_messages("Compare these figures", task, store)
    wire = "\n".join(message.content for message in messages)
    assert '"required_action":"bind_calculation"' not in wire.replace(" ", "")
    assert "use bind_calculation before calculate or complete" not in wire
    assert "assign bindings or infer units" not in wire
    encoded = wire.replace(" ", "")
    combined = '"binding_actions":["bind_calculation","calculate_groups"]'
    assert encoded.count(combined) == int(complete)
    assert (
        "Other deferred operations use bind_calculation first." in wire
        if complete
        else combined not in encoded
    )


@pytest.mark.parametrize("already_bound", [False, True])
def test_direct_sum_action_contract_includes_one_ungrouped_total(already_bound):
    from general_manager.chat.planned.evidence import EvidenceRecord

    task = replace(
        _task("read"),
        requirements=(
            EvidenceRequirement("query", "query", "Read batches", None),
            EvidenceRequirement(
                "sum",
                "calculation",
                "Total the nested values",
                "sum",
                (
                    CalculationBinding(("query",), ("batches", "*", "weight"))
                    if already_bound
                    else None
                ),
                binding_required=True,
            ),
        ),
        completion_criteria=("query", "sum"),
    )
    store = EvidenceStore()
    store.add(
        EvidenceRecord.create(
            "q",
            "read",
            "query",
            "query",
            {},
            {
                "data": [{"batches": [{"weight": 4}, {"weight": 8}]}],
                "complete": True,
                "has_more": False,
                "total_count": 1,
            },
        ),
        requirement=task.requirements[0],
    )
    messages = _executor_messages("Sum the weights", task, store)
    payload = json.loads(messages[-1].content.removeprefix("REFERENCE_DATA="))
    actions = {
        branch["properties"]["action"]["const"]: branch["properties"]
        for branch in payload["required_action_schema"]["oneOf"]
    }
    requests = actions["calculate_groups"]["requests"]
    assert "group_by=[] means one ungrouped total" in requests["description"]
    assert "The runtime expands the bound value_path" in requests["description"]
    assert "Do not enumerate query rows as operands" in requests["description"]
    assert ("binding" in requests["items"]["properties"]) is not already_bound
    assert "Omit binding once it is assigned." in requests["description"]
    assert (
        '"action":"calculate","requirement_id":"id","operation":"sum"'
        not in messages[0].content
    )


def test_executor_explains_unit_evidence_once_and_keeps_conversion_checks():
    wire = "\n".join(message.content for message in role_messages("executor"))
    assert (
        wire.count("Numeric field names and raw unit strings do not prove dimensions.")
        == 1
    )
    assert "explicit conversion binding" in wire
    assert "No scalar broadcasting or invented factors." in wire
