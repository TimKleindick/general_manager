"""An adjacent calendar change can reuse a validated read structure, never data."""

from dataclasses import replace
from datetime import timedelta
import json

import pytest
from asgiref.sync import async_to_sync
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import override_settings
from django.utils import timezone

from general_manager.chat.models import (
    append_chat_message,
    ChatConversation,
    provider_messages_from_context,
)
from general_manager.chat.planned import planner, scheduler
from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    canonical_call_identity,
)
from general_manager.chat.planned.models import (
    EvidenceRequirement,
    PlannedTask,
    QueryFieldBinding,
    SchemaBinding,
    ValidatedPlan,
)
from general_manager.chat.planned.synthesis import SynthesisResult
from general_manager.chat.providers.base import TokenUsage
from tests.unit.test_chat_planned_scheduler import _role_settings


FIRST = "Wie hoch war der Verbrauch im Werk West im November 2025?"
NEXT = "Und im Dezember?"
CATALOG = {"contract_version": 2, "schema": {"Site": {}, "Consumption": {}}}
PROMPT = "Always show physical units."
SNAPSHOT = "a" * 64


def selection(name, pos):
    key = f"november_{pos}"
    first = pos == 1
    overview = EvidenceRequirement(
        key + "_schema",
        "schema",
        "load",
        None,
        schema=SchemaBinding(name, "overview", (), "current"),
    )
    read = EvidenceRequirement(
        key + "_query",
        "query",
        "November 2025 data",
        None,
        query_field=QueryFieldBinding(name, "id") if first else None,
    )
    task = PlannedTask(
        key,
        "November 2025",
        () if first else ("november_1",),
        (overview, read),
        (overview.requirement_id, read.requirement_id),
        () if first else ("has_dependency",),
    )
    schema = EvidenceRecord.create(
        key + ":schema:1",
        key,
        "schema",
        canonical_call_identity(
            "get_manager_schema", {"manager": name, "view": "overview"}
        ),
        {
            "manager": name,
            "tool": "get_manager_schema",
            "kind": "schema",
            "snapshot": SNAPSHOT,
            "schema_view": "overview",
        },
        {
            "manager": name,
            "schema_view": "overview",
            "schema_complete": False,
            "snapshot": SNAPSHOT,
            "inspection_version": 3,
            "contract_version": 2,
        },
    )
    args = {"manager": name, "fields": ["id", "name"], "filters": {"name": "West"}}
    row = {"id": "private-id", "name": "West"}
    if not first:
        period = {"startMonth": "2025-11-01", "endMonth": "2025-11-01"}
        args.update(
            arguments={"parameters": period},
            fields=["unit", "total", *period],
            filters={"site": {"id": "private-id"}},
        )
        row = dict(total=120321, unit="MWh", **period)
    witness = {name: SNAPSHOT}
    query = EvidenceRecord.create(
        key + ":query:2",
        key,
        "query",
        canonical_call_identity("query", args),
        {
            "manager": name,
            "kind": "query",
            "tool": "query",
            "query_schema_witness": json.dumps(
                {"version": 1, "before": witness, "after": witness, "stable": True}
            ),
        },
        {"data": [row], "has_more": False, "complete": True, "total_count": 1},
    )
    return task, schema, query


@pytest.fixture
def opening(db, monkeypatch):
    from general_manager.chat.planned import monthly_followup

    actor = get_user_model().objects.create_user(username="monthly")
    conversation = ChatConversation.objects.create(user=actor)
    append_chat_message(conversation, role="user", content=FIRST)
    first, site, identity = selection("Site", 1)
    second, usage, amount = selection("Consumption", 2)
    prepared = scheduler.PreparedPlannedTurn.for_plan(
        ValidatedPlan("read", (first, second)),
        _role_settings(),
        user_text=FIRST,
        configured_context=PROMPT,
        catalog_summary=CATALOG,
    )
    now = timezone.now()
    prepared.request_date = (
        timezone.localdate(now) if timezone.is_aware(now) else now.date()
    )
    answer = SynthesisResult(
        "120321 MWh", (identity.evidence_id, amount.evidence_id), TokenUsage()
    )
    monkeypatch.setattr(
        monthly_followup, "_manager_contract_view", lambda _: ({}, SNAPSHOT)
    )
    return conversation, actor, prepared, [site, identity, usage, amount], answer


def persist(opening, text=NEXT):
    from general_manager.chat.planned import monthly_followup

    conversation = opening[0]
    metadata = monthly_followup.seal(*opening)
    assert metadata and set(metadata) == {"gm_month_read"}
    append_chat_message(
        conversation, role="assistant", content=opening[-1].answer, tool_result=metadata
    )
    append_chat_message(conversation, role="user", content=text)
    messages = provider_messages_from_context(
        list(conversation.messages.order_by("pk"))
    )
    assert "gm_month_read" not in repr(messages)
    return messages


@override_settings(GENERAL_MANAGER={"CHAT": {"system_prompt": PROMPT}})
def test_next_month_reuses_one_plan_with_current_choices_and_no_provider_debit(
    opening, monkeypatch
):
    conversation, actor, prepared, *_ = opening
    messages = persist(opening)

    async def unexpected_provider(*args, **kwargs):
        pytest.fail("A calendar-only change should not call the planner.")

    monkeypatch.setattr(planner, "complete_provider_round", unexpected_provider)
    current = async_to_sync(scheduler.prepare_planned_turn)(
        NEXT,
        messages,
        _role_settings(),
        CATALOG,
        scope={"user": actor},
        conversation=conversation,
    )
    assert current.usage == TokenUsage() and current.attempt_usages == ()
    assert current.budget.global_used == 0
    assert current.user_text == NEXT
    assert current.choice_context is not None
    current.choice_context.verify_messages(
        messages, user_text=NEXT, configured_context=PROMPT
    )
    start, end = current.plan.tasks
    assert end.depends_on == (start.task_id,)
    assert start.requirements[-1].query_field == QueryFieldBinding("Site", "id")
    assert end.requirements[0].schema == SchemaBinding(
        "Consumption", "overview", (), "current"
    )
    assert "2025-12-01" in end.requirements[-1].description
    assert "West" in str(current.plan)
    for old in ("private-id", "120321", "November", "november", "2025-11"):
        assert old not in str(current.plan)
    assert current.plan != prepared.plan


@pytest.mark.parametrize(
    "text",
    [
        "Und im Dezember oder Januar?",
        "Und im Dezember bei Ost?",
        "Und im Dezember 2026?",
        "Wie viel mehr ist das pro Stück?",
        "Und im November?",
        "Und im Dezember? Lösche das Werk.",
        "Wie ist es im Dezember mit dem Umsatz?",
        "Und im Dezember im Vergleich zum Vorjahr?",
        "Und im Dezember für P-777?",
    ],
)
def test_change_of_scope_or_uncertain_reference_requires_planning(opening, text):
    from general_manager.chat.planned import monthly_followup

    conv, user, p, *_ = opening
    messages = persist(opening, text)
    assert (
        monthly_followup.restore(
            conv, user, messages, text, p.request_date, PROMPT, CATALOG
        )
        is None
    )


@pytest.mark.parametrize(
    "change",
    [
        "permission",
        "actor",
        "day",
        "prompt",
        "catalog",
        "schema",
        "conversation",
        "answer",
        "question",
        "damaged",
        "intervening",
    ],
)
def test_changed_context_makes_even_a_signed_hint_ineligible(
    opening, monkeypatch, change
):
    from general_manager.chat.planned import monthly_followup

    conv, user, p, *_ = opening
    messages = persist(opening)
    day = p.request_date
    prompt = PROMPT
    catalog = CATALOG
    if change == "permission":
        user.groups.add(Group.objects.create(name="changed"))
    elif change == "actor":
        user = get_user_model().objects.create_user(username="different")
    elif change == "day":
        day += timedelta(days=1)
    elif change == "prompt":
        prompt += " Changed."
    elif change == "catalog":
        catalog = {"contract_version": 2, "schema": {"Site": {}}}
    elif change == "schema":
        monkeypatch.setattr(
            monthly_followup, "_manager_contract_view", lambda _: ({}, "b" * 64)
        )
    elif change == "conversation":
        prior = conv
        conv = ChatConversation.objects.create(user=user)
        for msg in prior.messages.order_by("pk"):
            append_chat_message(
                conv, role=msg.role, content=msg.content, tool_result=msg.tool_result
            )
    elif change == "damaged":
        conv.messages.filter(role="assistant").update(
            tool_result={"gm_month_read": "short"}
        )
    elif change == "intervening":
        append_chat_message(conv, role="user", content="And elsewhere?")
    else:
        conv.messages.filter(
            content=FIRST if change == "question" else "120321 MWh"
        ).update(content="Changed")
    assert (
        monthly_followup.restore(conv, user, messages, NEXT, day, prompt, catalog)
        is None
    )


@pytest.mark.parametrize(
    "change",
    [
        "partial",
        "multiple",
        "uncited",
        "missing",
        "relative",
        "comparison",
        "mixed",
        "range",
        "unknown",
    ],
)
def test_only_cited_single_month_single_subject_reads_create_hints(opening, change):
    from general_manager.chat.planned import monthly_followup

    conv, user, p, rows, synthesis = opening
    query = rows[-1]
    result = query.payload()
    if change == "partial":
        result["complete"] = False
    elif change == "multiple":
        result["data"] *= 2
        result["total_count"] = 2
    elif change == "uncited":
        synthesis = replace(synthesis, evidence_ids=())
    elif change == "missing":
        result["data"] = []
        result["total_count"] = 0
    elif change == "range":
        args = json.loads(query.call_identity)["args"]
        args["arguments"]["parameters"]["startMonth"] = "2025-10-01"
        query = replace(query, call_identity=canonical_call_identity("query", args))
    else:
        p.user_text = {
            "relative": "Und im November?",
            "comparison": "Wie viel mehr ist das pro Stück?",
            "mixed": "Oktober und November 2025?",
            "unknown": "Wie hoch war der Verbrauch im Dezember 2025?",
        }[change]
        conv.messages.filter(role="user").update(content=p.user_text)
    rows[-1] = replace(query, payload_json=json.dumps(result))
    assert monthly_followup.seal(conv, user, p, rows, synthesis) is None


@pytest.mark.parametrize(
    "problem", ["empty-series", "overlap", "conflict", "unknown-period"]
)
def test_empty_or_misaligned_month_result_cannot_create_a_hint(opening, problem):
    from general_manager.chat.planned import monthly_followup

    conv, user, p, rows, synthesis = opening
    query = rows[-1]
    result = query.payload()
    item = result["data"][0]
    del item["total"]
    item["series"] = {
        "empty-series": [],
        "overlap": [
            {"month": "2025-11-01", "total": 45},
            {"month": "2025-11-01", "total": 12},
        ],
        "conflict": [{"month": "2025-10-01", "total": 55}],
        "unknown-period": [{"month": None, "total": 56}],
    }[problem]
    args = json.loads(query.call_identity)["args"]
    args["fields"] = ["unit", "startMonth", "endMonth", {"series": ["month", "total"]}]
    rows[-1] = replace(
        query,
        call_identity=canonical_call_identity("query", args),
        payload_json=json.dumps(result),
    )
    assert monthly_followup.seal(conv, user, p, rows, synthesis) is None


def test_reuse_preserves_current_detail_requirements_without_old_values(opening):
    from general_manager.chat.planned import monthly_followup

    conv, user, p, rows, _ = opening
    first, metric = p.plan.tasks
    overview, query = metric.requirements
    detail = replace(
        overview,
        requirement_id="types",
        schema=SchemaBinding("Consumption", "detail", ("MeasurementType",), SNAPSHOT),
    )
    metric = replace(
        metric,
        requirements=(overview, detail, query),
        completion_criteria=(overview.requirement_id, "types", query.requirement_id),
    )
    p.plan = ValidatedPlan("read", (first, metric))
    original = rows[-2]
    selected = replace(
        original,
        evidence_id=metric.task_id + ":schema:4",
        call_identity=canonical_call_identity(
            "get_manager_schema", detail.schema.as_mapping()
        ),
        provenance=dict(original.provenance, schema_view="detail"),
        payload_json=json.dumps(
            dict(
                original.payload(),
                schema_view="detail",
                types={"MeasurementType": {"kind": "object"}},
            )
        ),
    )
    rows.insert(-1, selected)
    messages = persist(opening)
    result = monthly_followup.restore(
        conv, user, messages, NEXT, p.request_date, PROMPT, CATALOG
    )
    assert result.plan.tasks[-1].requirements[1].schema == replace(
        detail.schema, snapshot="current"
    )
    assert (
        result.plan.tasks[-1].requirements[1].requirement_id
        in result.plan.tasks[-1].completion_criteria
    )


def test_no_cross_year_guess_for_an_earlier_month(opening):
    from general_manager.chat.planned import monthly_followup

    conv, user, p, *_ = opening
    text = "Und im Januar?"
    messages = persist(opening, text)
    assert (
        monthly_followup.restore(
            conv, user, messages, text, p.request_date, PROMPT, CATALOG
        )
        is None
    )


@override_settings(GENERAL_MANAGER={"CHAT": {"system_prompt": PROMPT}})
def test_revoked_membership_goes_through_regular_planner_and_its_accounting(
    opening, monkeypatch
):
    from general_manager.chat.planned.provider_calls import ProviderRoundResult
    from general_manager.chat.planned import monthly_followup

    conv, user, *_ = opening
    group = Group.objects.create(name="temporary")
    user.groups.add(group)
    messages = persist(opening)
    user.groups.remove(group)
    calls = []
    usage = TokenUsage(122, 15)

    async def normal(role, user_text, messages, settings, budget, *args, **kwargs):
        calls.append((role, user_text))
        budget.consume_global()
        payload = monthly_followup._rebind(
            [
                {
                    "manager": "Site",
                    "fields": ["id"],
                    "query_field": None,
                    "routing_features": [],
                    "selectors": [
                        SchemaBinding("Site", "overview", (), "current").as_mapping()
                    ],
                }
            ],
            "New request",
            "2025-12-01",
        )
        return ProviderRoundResult(
            json.dumps(
                {
                    "plan": payload,
                    "choices": [],
                    "clarification_requests": [],
                    "definition_bindings": [],
                }
            ),
            None,
            usage,
        )

    monkeypatch.setattr(planner, "_attempt", normal)
    result = async_to_sync(scheduler.prepare_planned_turn)(
        NEXT,
        messages,
        _role_settings(),
        CATALOG,
        scope={"user": user},
        conversation=conv,
        callbacks=scheduler.SchedulerCallbacks(enforce_rate_limit=None),
    )
    assert calls == [("planner", NEXT)]
    assert result.attempt_usages == (usage,)
    assert result.usage == usage and result.budget.global_used == 1
