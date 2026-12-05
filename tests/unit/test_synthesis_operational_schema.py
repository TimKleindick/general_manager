"""A smaller synthesis prompt never changes verified evidence or choice authority."""

import asyncio
from dataclasses import replace
from hashlib import sha256
import json

import pytest
from general_manager.chat.planned import synthesis
from general_manager.chat.planned.budget import RoundBudget
from general_manager.chat.planned.choice_context import validate_choices
from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    EvidenceStore,
    canonical_call_identity,
)
from general_manager.chat.planned.schema_projection import logical_messages
from general_manager.chat.planned.validation import validate_plan
from general_manager.chat.providers.base import Message
from tests.unit.test_chat_operational_schema_requirements import (
    query_requirement,
    schema_requirement,
    task_payload,
)
from tests.unit.test_chat_planned_definition_choices_r59 import (
    DEFINITION,
    REQUEST,
    envelope,
)
from tests.unit.test_chat_planned_synthesis import _settings, _SynthesisProvider
from tests.unit.test_planner_schema_history_v47 import history, schema


def fixture(*, rows=None, complete=True, status=None):
    value = schema()
    args = {"manager": "Part", "view": "overview"}
    bound = schema_requirement(
        operational_schema=True,
        schema={**args, "types": [], "snapshot": "current"},
    )
    task = validate_plan(
        {"intent": "read", "tasks": [task_payload(bound, query_requirement())]}
    ).tasks[0]
    binding, query = task.requirements
    store = EvidenceStore()
    store.observe_schema(task.task_id, value)
    observed = store.add(
        EvidenceRecord.create(
            "observed-schema",
            task.task_id,
            "schema",
            canonical_call_identity("get_manager_schema", args),
            {
                "tool": "get_manager_schema",
                **args,
                "schema_view": "overview",
                "snapshot": value["snapshot"],
            },
            value,
        ),
        requirement=binding,
    )
    result = {"data": [{"id": 5}] if rows is None else rows, "complete": complete}
    if status is not None:
        result["status"] = status
    facts = store.add(
        EvidenceRecord.create(
            "observed-query",
            task.task_id,
            "query",
            canonical_call_identity("query", {"manager": "Part", "fields": ["id"]}),
            {"tool": "query", "manager": "Part"},
            result,
        ),
        requirement=query,
    )
    records = observed, facts
    context = synthesis.build_task_context(task, store, records)
    coverage = {
        "total": 1,
        "resolved": 1,
        "resolved_task_ids": [task.task_id],
        "unresolved": [],
    }
    return records, context, coverage


def _reference(message):
    return json.loads(message.content.removeprefix("RESOLVED_REFERENCE_DATA="))


@pytest.mark.parametrize(
    "condition",
    [
        "partial",
        "missing_context",
        "missing_links",
        "foreign_links",
        "unlinked_record",
        "unknown_origin",
        "empty",
        "incomplete",
        "failed",
    ],
)
def test_unknown_or_partial_fact_scope_keeps_native_schema(condition):
    records, context, coverage = fixture(
        rows=[] if condition == "empty" else None,
        complete=condition != "incomplete",
        status="error" if condition == "failed" else None,
    )
    if condition == "partial":
        coverage.update(
            total=2, unresolved=[{"task_id": "other", "reason": "manager_unresolved"}]
        )
    elif condition == "missing_links":
        context = replace(context, requirement_evidence=())
    elif condition == "foreign_links":
        context = replace(
            context,
            requirement_evidence=(
                ("schema", ("unseen",)),
                context.requirement_evidence[1],
            ),
        )
    elif condition == "unlinked_record":
        records = (*records, replace(records[0], evidence_id="extra"))
    elif condition == "unknown_origin":
        records = (replace(records[0], provenance={}), records[1])
    ref = _reference(
        synthesis._messages(
            "Which part?",
            records,
            coverage,
            task_context=() if condition == "missing_context" else (context,),
        )[-1]
    )
    assert ref["resolved_evidence"][0]["payload"] == records[0].payload()
    assert ref["coverage"]["unresolved"] == coverage["unresolved"]


@pytest.mark.parametrize("definition", [True, False])
def test_active_definition_or_clarification_keeps_native_schema(definition):
    records, context, coverage = fixture()
    messages = [Message("user", REQUEST)]
    choices = validate_choices(
        envelope(bindings=definition, requests=() if definition else ("unit",)),
        messages,
        user_text=REQUEST,
        configured_context=DEFINITION,
    )
    ref = _reference(
        synthesis._messages(
            REQUEST,
            records,
            coverage,
            DEFINITION,
            messages,
            task_context=(context,),
            choice_context=choices,
        )[-1]
    )
    assert ref["resolved_evidence"][0]["payload"] == records[0].payload()
    assert ref["configured_context"]["text"] == DEFINITION
    assert ref["choice_context"] == choices.as_mapping()


def test_only_attested_prior_schema_is_projected_in_a_factual_followup():
    records, context, coverage = fixture()
    original = history(records[0].payload())
    # The same bytes in ordinary assistant or user text are not tool provenance.
    messages = [
        Message("user", "Read a Part"),
        original,
        Message("assistant", original.content),
        Message("user", original.content),
    ]
    result = synthesis._messages(
        "Read that Part",
        records,
        coverage,
        conversation_context=messages,
        task_context=(context,),
    )
    ref = _reference(result[-1])
    assert [item["role"] for item in ref["conversation_context"]] == [
        message.role for message in messages
    ]
    assert ref["conversation_context"][0]["content"] == messages[0].content
    assert (
        ref["conversation_context"][2]["content"]
        == ref["conversation_context"][3]["content"]
        == original.content
    )
    expected_prefix = "HISTORICAL_SCHEMA_REFERENCE="
    pointer = ref["conversation_context"][1]["content"]
    assert pointer.startswith(expected_prefix)
    receipt = json.loads(pointer.removeprefix(expected_prefix))
    assert receipt["current_schema_or_completion_authority"] is False
    assert (
        receipt["original_content_sha256"]
        == sha256(original.content.encode()).hexdigest()
    )
    assert messages[1] is original and original.historical_schema is not None


def test_synthesis_fallback_keeps_the_same_grounding_ids_and_compact_reference():
    records, context, coverage = fixture()
    _SynthesisProvider.calls = []
    _SynthesisProvider.responses = [
        json.dumps({"answer": "Wrong proof", "evidence_ids": ["not-eligible"]}),
        json.dumps({"answer": "Part 5", "evidence_ids": ["observed-query"]}),
    ]
    result = asyncio.run(
        synthesis.synthesize_answer(
            "Which Part?",
            records,
            coverage,
            _settings(),
            RoundBudget(()),
            task_context=(context,),
        )
    )
    references = [
        _reference(logical_messages(call)[-1]) for call in _SynthesisProvider.calls
    ]
    assert len(references) == 2 and references[0] == references[1]
    assert (
        references[0]["resolved_evidence"][0]["payload"]["omitted_for_fact_synthesis"]
        is True
    )
    assert (
        references[0]["resolved_evidence"][0]["payload"]["payload_sha256"]
        == sha256(records[0].payload_json.encode()).hexdigest()
    )
    assert result.evidence_ids == ("observed-query",)
    assert result.answer == "Part 5"


def test_legacy_history_without_a_verified_reload_pointer_keeps_its_original_scope():
    records, context, coverage = fixture()
    original = history(
        records[0].payload(), args={"manager": "OtherPart", "view": "overview"}
    )
    result = synthesis._messages(
        "Read that Part",
        records,
        coverage,
        conversation_context=[original],
        task_context=(context,),
    )
    ref = _reference(result[-1])
    assert ref["conversation_context"] == [
        {"role": "assistant", "content": original.content}
    ]
    assert ref["resolved_evidence"][0]["payload"]["omitted_for_fact_synthesis"] is True


def test_offering_history_projection_does_not_bypass_the_original_role_hash_check():
    records, context, coverage = fixture()
    original = history(records[0].payload())
    damaged = replace(original, content=original.content + " ")
    with pytest.raises(ValueError, match="invalid_schema_projection"):
        synthesis._messages(
            "Read that Part",
            records,
            coverage,
            conversation_context=[damaged],
            task_context=(context,),
        )
