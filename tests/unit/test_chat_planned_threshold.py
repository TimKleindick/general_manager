"""Threshold period and edition are distinct closed, evidence-free choices."""

import asyncio
from dataclasses import replace
from typing import Any
from unittest.mock import Mock

import pytest

from general_manager.chat.planned.models import ValidatedPlan
from general_manager.chat.planned.validation import validate_plan, PlanValidationError
from general_manager.chat.planned.scheduler import (
    PreparedPlannedTurn,
    SchedulerCallbacks,
    iter_planned_read_events,
)
from general_manager.chat.planned.choice_context import (
    ChoiceContext,
    clarification_metadata,
    ChoiceValidationError,
)
from tests.unit.test_chat_planned_scheduler import _settings


def _plan(topic: str | None, language: str = "de") -> ValidatedPlan:
    return validate_plan(
        {
            "intent": "clarification",
            "tasks": [],
            "clarification": {"language": language, "requirements": [topic]},
        }
    )


async def _run(
    plan: ValidatedPlan, choices: ChoiceContext | None = None
) -> list[dict[str, Any]]:
    execute = Mock(side_effect=AssertionError("unexpected tool"))
    prepared = PreparedPlannedTurn.for_plan(
        plan,
        _settings(),
        user_text="Above the limit this year?",
        choice_context=choices,
    )
    events = [
        event
        async for event in iter_planned_read_events(
            prepared,
            scope={},
            conversation=None,
            messages=[],
            callbacks=SchedulerCallbacks(execute_tool=execute),
        )
    ]
    execute.assert_not_called()
    return events


@pytest.mark.parametrize(
    "topic,language,words",
    [
        ("source_edition", "de", ("Ausgabe", "Veröffentlichungsdatum")),
        ("threshold_period", "de", ("Gesamtjahr", "mindestens einem Monat")),
        ("threshold_period", "en", ("whole year", "at least one month")),
        ("threshold_period", "fr", ("année", "au moins un mois")),
    ],
)
def test_closed_question_has_no_facts_or_tool_reads(
    topic: str, language: str, words: tuple[str, str]
) -> None:
    events = asyncio.run(_run(_plan(topic, language)))
    assert [e["type"] for e in events] == ["text_chunk", "done"]
    text = events[0]["content"]
    assert all(word in text for word in words)
    metadata = clarification_metadata(text, "Above the limit this year?")
    assert metadata["gm_clarification"]["topics"] == [topic]


@pytest.mark.parametrize("topic", ["criterion", "record_selector", "foreign", None])
def test_unrelated_topics_still_require_an_evidence_plan(topic: str | None) -> None:
    with pytest.raises(PlanValidationError):
        _plan(topic)


def test_runtime_rechecks_exact_topic_and_rejects_forged_selector() -> None:
    choices = Mock()
    choices.check_clarification.side_effect = ChoiceValidationError("answered")
    plan = _plan("threshold_period")
    assert asyncio.run(_run(plan, choices))[-1]["type"] == "error"
    choices.check_clarification.assert_called_once_with(("threshold_period",))
    invalid = replace(plan, clarification_topic="record_selector")
    assert asyncio.run(_run(invalid))[-1]["type"] == "error"


def test_contextual_planner_checks_threshold_topic_not_source_edition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json

    from general_manager.chat.planned import planner
    from general_manager.chat.planned.provider_calls import ProviderRoundResult
    from general_manager.chat.providers.base import TokenUsage

    context = Mock()
    monkeypatch.setattr(planner, "validate_choices", lambda *_a, **_kw: context)
    payload = {
        "plan": {
            "intent": "clarification",
            "tasks": [],
            "clarification": {"language": "en", "requirements": ["threshold_period"]},
        }
    }
    result = ProviderRoundResult(json.dumps(payload), None, TokenUsage())
    planner._validate_response(result, False, [], "Any above the limit?", "calendar")
    context.check_clarification.assert_called_once_with(("threshold_period",))
    with pytest.raises(ValueError):
        planner._validate_response(
            ProviderRoundResult(json.dumps(payload["plan"]), None, TokenUsage()),
            True,
            [],
            "Update all limits",
        )


@pytest.mark.parametrize(
    "change",
    [
        {"tasks": [{"task_id": "read"}]},
        {"clarification": {"language": "it", "requirements": ["source_edition"]}},
        {"clarification": {"language": "en", "requirements": []}},
        {
            "clarification": {
                "language": "en",
                "requirements": ["threshold_period", "source_edition"],
            }
        },
        {
            "clarification": {
                "language": "de",
                "requirements": ["source_edition"],
                "answer": "42",
            }
        },
    ],
)
def test_taskless_plan_accepts_only_one_closed_question(
    change: dict[str, object],
) -> None:
    with pytest.raises(PlanValidationError):
        validate_plan(
            {
                "intent": "clarification",
                "tasks": [],
                "clarification": {"language": "en", "requirements": ["source_edition"]},
                **change,
            }
        )
