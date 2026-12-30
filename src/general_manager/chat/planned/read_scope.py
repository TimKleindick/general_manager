"""Translate a catalog read into the regular, source-bound choice envelope."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from general_manager.chat.planned.choice_context import (
    ChoiceContext,
    ChoiceValidationError,
    choice_questions,
    validate_choices,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from general_manager.chat.planned.models import ValidatedPlan
    from general_manager.chat.planned.read_options import ReadOption
    from general_manager.chat.providers.base import Message


def read_scopes(options: Mapping[str, ReadOption]) -> dict[str, dict[str, object]]:
    result: dict[str, dict[str, object]] = {}
    for key, option in options.items():
        details: dict[str, object] = {}
        if option.analyze is not None:
            details["calculations"] = True
        if option.gate is not None:
            details["conditional_after"] = option.gate.after
        if option.clarification:
            details["clarification"] = option.clarification
            details["ask_before_read"] = bool(option.ask_language)
        if option.definition:
            topic, text = option.definition
            details["definition"] = {"topic": topic, "quote": text}
        if details:
            result[key] = details
    return result


def selection_schema(
    options: Mapping[str, ReadOption], messages: list[Message]
) -> dict[str, Any]:
    properties: dict[str, object] = {
        "read": {"type": "string", "enum": [*options, "other"]}
    }
    questions = choice_questions(messages)
    if questions:
        (question,) = questions
        properties["answer_index"] = {
            "type": "integer",
            "enum": [
                idx
                for idx, m in enumerate(messages)
                if m.role == "user" and idx > question["question_index"]
            ],
        }
        properties["scope"] = {
            "type": "string",
            "enum": ["same_scope", "changed_scope"],
        }
    return {
        "type": "object",
        "additionalProperties": False,
        "required": list(properties),
        "properties": properties,
    }


def selection_context(
    option: ReadOption,
    plan: ValidatedPlan,
    decision: Mapping[str, object],
    messages: list[Message],
    user_text: str,
    configured_context: str,
) -> ChoiceContext | None:
    """Copy verbatim USER text only at the original, unprojected positions."""
    questions = choice_questions(messages)
    if set(decision) != ({"read", "answer_index", "scope"} if questions else {"read"}):
        raise ChoiceValidationError()
    if not questions and not configured_context:
        if option.definition or (option.clarification and not option.ask_language):
            raise ChoiceValidationError()
        return None
    positions = [i for i, m in enumerate(messages) if m.role == "user"]
    if not positions:
        raise ChoiceValidationError()
    latest = positions[-1]

    def quote(index: int) -> dict[str, object]:
        return {"index": index, "quote": messages[index].content}

    answers = []
    if questions:
        (question,) = questions
        index = decision["answer_index"]
        applicability = decision["scope"]
        if (
            question["topic"] not in option.answers
            or type(index) is not int
            or index not in positions
            or index <= question["question_index"]
            or applicability not in ("same_scope", "changed_scope")
        ):
            raise ChoiceValidationError()
        quotes = [quote(index)]
        if applicability == "changed_scope" and index != latest:
            quotes.append(quote(latest))
        answers.append(
            {
                "question_id": question["question_id"],
                "state": "answered",
                "applicability": applicability,
                "user_quotes": quotes,
            }
        )
    payload: dict[str, Any] = {
        "plan": plan,
        "choices": answers,
        "clarification_requests": [],
    }
    if option.clarification:
        payload["clarification_requests"].append(
            {
                "topic": option.clarification,
                "question_id": None,
                "scope_quote": quote(latest),
            }
        )
    if configured_context:
        payload["definition_bindings"] = []
        if option.definition:
            topic, text = option.definition
            payload["definition_bindings"].append(
                {"topic": topic, "definition_quote": text, "scope_quote": quote(latest)}
            )
    elif option.definition:
        raise ChoiceValidationError()
    context = validate_choices(
        payload, messages, user_text=user_text, configured_context=configured_context
    )
    if plan.clarification_topic:
        context.check_clarification((plan.clarification_topic,))
    return context
