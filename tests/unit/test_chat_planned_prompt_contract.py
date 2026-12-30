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
        ("planner", "f362bee60bdb271469990572b8f24be39bc050cc3a13e170a3e50e6cc64f26ed"),
        (
            "executor",
            "63d9316e3eee43d835110ba44f4efcbbae7daef6e4e4edfd2129f70d12309e23",
        ),
        (
            "synthesis",
            "273fcb4fd759505e088773b1b8f8d8dd1d0ebd7411cd55693e26b6be9863355e",
        ),
    ],
)
def test_role_system_instructions_match_reviewed_contract(role, expected_digest):
    # Pin each reviewed instruction independently of application text.
    # Empty-source completion and UTC-year key order are tested below.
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


def test_descriptive_reads_require_meaning_in_addition_to_a_key():
    prompt = " ".join(
        message.content
        for message in role_messages("executor")
        if message.role == "system"
    )
    assert "read the related display label in the same query" in prompt
    assert "A foreign key alone" in prompt
    assert "For an identity-only requirement" in prompt


@pytest.mark.parametrize(
    "facts",
    [
        [
            {
                "category": "Maintenance",
                "level": "hold",
                "note": "Signed order required.",
            },
            {"category": "Safety", "level": "warning", "note": "Inspection on 12 May."},
        ],
        [
            {
                "category": "Transport",
                "level": "delayed",
                "note": "Loading bay unavailable.",
            },
            {
                "category": "Customs",
                "level": "pending",
                "note": "Forecast, date unknown.",
            },
        ],
    ],
)
def test_distinction_between_finding_and_warning_preserves_sources(facts):
    from tests.unit.test_synthesis_visible_scope import messages, reading

    query = reading("Inspection", list(facts[0]), {}, facts, 1)
    prompt = messages("Which issue prevents dispatch?", query)
    assert "state the distinction explicitly" in prompt
    assert "Keep dates, owners and causes attached to their own records" in prompt
    for row in facts:
        assert row["note"] not in prompt
    assert query.payload()["data"] == facts


def test_planner_distinguishes_evidence_gaps_from_missing_user_preferences():
    guidance = " ".join(
        message.content
        for message in role_messages("planner")
        if message.role == "system"
    )
    assert "evidence sufficiency for a specified analysis" in guidance
    assert "read the actual records" in guidance
    assert "Schema alone cannot establish coverage" in guidance
    assert "genuinely unresolved decision standard" in guidance


def test_planner_keeps_each_measure_on_a_distinct_numeric_path():
    instructions = " ".join(
        message.content
        for message in role_messages("planner")
        if message.role == "system"
    )
    assert "one numeric path per reduction" in instructions
    assert "separate baseline, target and difference" in instructions
    assert "percentage points" in instructions


@pytest.mark.parametrize(
    "reason", ["invalid_plan", "dependency_blocked", "provider_failed"]
)
def test_unresolved_work_does_not_imply_absent_records(reason):
    messages = _messages(
        "Compare the two approved estimates",
        (),
        {
            "resolved": 1,
            "total": 2,
            "unresolved": [{"task_id": "compare_internal", "reason": reason}],
        },
        APPLICATION,
        HISTORY,
    )
    instructions = " ".join(m.content for m in messages if m.role == "system")
    assert "unfinished analysis" in instructions
    assert "cannot establish that records or values are missing" in instructions
    assert reason not in instructions
    assert "compare_internal" not in instructions


def test_partial_guidance_requires_a_recognized_unresolved_reason():
    for coverage in ({}, {"unresolved": [{"task_id": "x", "reason": "other"}]}):
        messages = _messages("Compare", (), coverage)
        assert all(
            "unfinished analysis" not in m.content
            for m in messages
            if m.role == "system"
        )


def test_single_unresolved_choice_uses_readable_variants_and_explicit_question():
    from general_manager.chat.planned.synthesis import _query_scope_guidance

    item = {
        "kind": "query",
        "provenance": {"tool": "query"},
        "payload": {
            "data": [{"name": "Baseline"}, {"name": "Estimate"}],
            "complete": True,
            "total_count": 2,
            "has_more": False,
        },
    }
    text = _query_scope_guidance([item])
    assert "asks for one record" in text
    assert "explicitly ask which" in text
    assert "same answer" in text
    assert "requested comparison" in text
    assert "explicitly ask" not in _query_scope_guidance([])


def test_planner_retrieves_calendar_intervals_as_verified_query_fields():
    instructions = " ".join(
        message.content
        for message in role_messages("planner")
        if message.role == "system"
    )
    assert "date strings are not numeric operands" in instructions
    assert "use the matching duration field" in instructions
    assert "as-of date and endpoints" in instructions


def test_planner_distinguishes_nullable_context_from_mandatory_order():
    instructions = " ".join(
        message.content
        for message in role_messages("planner")
        if message.role == "system"
    )
    assert "non-null direct scalar on every row" in instructions
    assert "nullable dates" in instructions
    assert "retain the complete population" in instructions
    assert "required primary sort" in instructions


def test_executor_never_turns_a_null_order_key_into_an_observed_value():
    instructions = " ".join(
        message.content
        for message in role_messages("executor")
        if message.role == "system"
    )
    assert "query_field requires a non-null scalar" in instructions
    assert "Never drop rows to force a link" in instructions


def test_forecast_change_and_coverage_require_different_evidence():
    instructions = " ".join(
        message.content
        for message in role_messages("planner")
        if message.role == "system"
    )
    assert "percentage(difference, baseline)" in instructions
    assert "positive baseline" in instructions
    assert "forecast or plan" in instructions
    assert "coverage or trend direction" in instructions
    assert "do not require an arithmetic result" in instructions
    assert "earlier data" in instructions


@pytest.mark.parametrize("empty_first", [False, True])
def test_nested_null_is_unavailable_without_a_claim_about_storage(empty_first):
    from general_manager.chat.planned.synthesis import _query_scope_guidance

    item = {
        "kind": "query",
        "provenance": {"tool": "query"},
        "payload": {
            "data": [{"section": [{"reading": None, "label": "untrusted marker"}]}],
            "complete": True,
            "total_count": 1,
            "has_more": False,
        },
    }
    empty = {
        **item,
        "payload": {"data": [], "complete": True, "has_more": False, "total_count": 0},
    }
    ordered = [empty, item] if empty_first else [item, empty]
    text = _query_scope_guidance(ordered)
    assert "no match in the visible data" in text
    assert "unavailable in the visible results" in text
    assert "never recorded" in text and "denied" in text
    assert "untrusted marker" not in text
    assert _query_scope_guidance(ordered[::-1]) == text


@pytest.mark.parametrize(
    "payload",
    [
        {"data": [{"factor": 0, "comment": "", "enabled": False}], "metadata": None},
        {"data": [{"amount": "null"}]},
        {"status": "error", "data": [{"amount": None}]},
        {"data": [], "has_more": False, "total_count": 0, "complete": True},
    ],
)
def test_null_guidance_uses_only_actual_query_row_values(payload):
    from general_manager.chat.planned.synthesis import _query_scope_guidance

    record = {"kind": "query", "provenance": {"tool": "query"}, "payload": payload}
    assert "unavailable in the visible results" not in _query_scope_guidance([record])
    for kind in ("calculation", "schema"):
        other = {**record, "kind": kind, "payload": {"data": [{"value": None}]}}
        assert not _query_scope_guidance([other])


def test_period_only_followup_keeps_the_observation_separate_from_a_delta():
    instructions = " ".join(
        message.content
        for message in role_messages("planner")
        if message.role == "system"
    )
    assert "only a new period" in instructions
    assert "same entity, measure and basis" in instructions
    assert "without adding a comparison" in instructions
    assert "previous calculation" in instructions


def test_open_metric_alternatives_require_a_current_query_and_a_grounded_question():
    planner, synthesis = (
        " ".join(
            message.content
            for message in role_messages(role)
            if message.role == "system"
        )
        for role in ("planner", "synthesis")
    )
    assert "verify the candidate measures in a single scoped query" in planner
    assert "No ranking or shares before the user chooses" in planner
    assert "Naming available measures is a data claim" in synthesis
    assert "ask which to use in answer with evidence_ids" in synthesis
    assert "Do not infer availability from a schema" in synthesis
    assert "Do not offer unsupported alternatives" in synthesis
    assert "Select only choices still open" in synthesis


def test_restatement_preserves_the_full_user_comparison_without_claim_reuse():
    planner = " ".join(
        message.content
        for message in role_messages("planner")
        if message.role == "system"
    )
    assert "summary or rephrasing" in planner
    assert "each measure in the referenced comparison" in planner
    assert "unless the user narrows" in planner
    assert "Recheck the endpoints" in planner
    assert "earlier answers are not evidence" in planner
    assert "timing alone" in planner


def test_planning_separates_requested_results_from_explanatory_context():
    planner = " ".join(
        item.content for item in role_messages("planner") if item.role == "system"
    )
    assert "every calculation requirement is mandatory" in planner
    assert "explanatory fields" in planner
    assert "quantities alone do not request shares" in planner
    assert "source already computes" in planner
    assert "matching definition, population, dates, units and direction" in planner
    assert "unverified conversion" in planner
    assert "target minus baseline" in planner


def test_returning_a_scoped_server_result_never_allows_arithmetic_in_prose():
    instructions = " ".join(
        item.content for item in role_messages("synthesis") if item.role == "system"
    )
    assert "directly reported comparison" in instructions
    assert "only its verified scope" in instructions
    assert "Never subtract" in instructions
    assert "calculation evidence for that comparison" in instructions


@pytest.mark.parametrize("role", ["planner", "synthesis"])
def test_a_global_followup_does_not_silently_change_the_population_for_arithmetic(role):
    instructions = " ".join(
        message.content for message in role_messages(role) if message.role == "system"
    )
    assert "explicitly broader population" in instructions
    assert "visible subset" in instructions
    assert "coverage and inputs" in instructions
    assert "without requiring arithmetic" in instructions
    assert "unqualified ranking" in instructions
    assert "the user accepts" in instructions


@pytest.mark.parametrize("role", ["planner", "synthesis"])
def test_explicit_accessible_scope_does_not_depend_on_an_active_ui_filter(role):
    instructions = " ".join(
        message.content for message in role_messages(role) if message.role == "system"
    )
    assert "explicitly requests their visible" in instructions
    assert "active screen filter" in instructions
    assert "explicit screen selection" in instructions
    assert "complete visible subset" in instructions


def test_executor_needs_a_real_choice_and_an_explicit_population():
    prompt = " ".join(
        message.content
        for message in role_messages("executor")
        if message.role == "system"
    )
    assert "2 to 20" in prompt
    assert "one unambiguous" in prompt
    assert "user's visible scope" in prompt
    assert "active screen filter" in prompt


def test_planner_does_not_require_both_branches_of_one_choice():
    prompt = " ".join(
        item.content for item in role_messages("planner") if item.role == "system"
    )
    assert "every root task" in prompt
    assert "mutually exclusive" in prompt
    assert "one downstream query" in prompt
    assert "same scoped read" in prompt
    assert "distinct requested comparisons" in prompt
    assert "never proves absence outside" in prompt


def test_synthesis_answers_an_exact_monthly_interval_without_an_extra_day_gate():
    instructions = " ".join(
        message.content
        for message in role_messages("synthesis")
        if message.role == "system"
    )
    assert "same reporting months" in instructions
    assert "without requiring a daily cutoff" in instructions
    assert "explicit day or a claim of completeness" in instructions
    assert "Ask before substituting a narrower interval" in instructions
    assert "Until the user agrees, withhold all metric values" in instructions


def test_prompts_describe_the_operational_limits_of_group_and_empty_bindings() -> None:
    from general_manager.chat.planned.contract import CALCULATION_BINDING_SCHEMA
    from general_manager.chat.planned.action_contract import executor_action_schema

    schema = CALCULATION_BINDING_SCHEMA
    assert "child" in schema["properties"]["rollup_prefix"]["description"]
    assert "explicit leaf" in schema["description"]
    actions = executor_action_schema(bind_group_sums=True)["oneOf"]
    requests = next(
        item["properties"]["requests"]
        for item in actions
        if item["properties"]["action"]["const"] == "calculate_groups"
    )
    assert "group_by then utc_year_by" in requests["description"]
    for role in ("planner", "executor"):
        instructions = " ".join(
            m.content for m in role_messages(role) if m.role == "system"
        )
        assert "complete empty filtered query" in instructions
