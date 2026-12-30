"""Reuse the shape of one adjacent calendar read, never an old result or filter."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from hashlib import sha256
import json
import re
from typing import Any, TYPE_CHECKING

from django.core import signing

from general_manager.chat.graphql_contract import _manager_contract_view
from general_manager.chat.planned.choice_context import (
    choice_questions,
    validate_choices,
)
from general_manager.chat.planned.evidence import EvidenceRecord, _schema_compatible
from general_manager.chat.planned.models import PlannedTask
from general_manager.chat.planned.planner import PlanningResult
from general_manager.chat.planned.read_context import complete_read
from general_manager.chat.planned.validation import validate_plan
from general_manager.chat.providers.base import Message, TokenUsage

if TYPE_CHECKING:
    from general_manager.chat.planned.scheduler import PreparedPlannedTurn
    from general_manager.chat.planned.synthesis import SynthesisResult


_MONTHS = (
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
)
_MONTH = "(" + "|".join(_MONTHS) + ")"
_OPENING = re.compile(r"\bim\s+" + _MONTH + r"\s+([1-9][0-9]{3})\s*\??", re.I)
_CHANGE = re.compile(r"(?:und\s+)?im\s+" + _MONTH + r"\s*\??", re.I)
_AMBIGUOUS = re.compile(
    r"\b(?:und|oder|mehr|weniger|als|seit|bis|zwischen|vergleich|gegenüber|vorjahr|vormonat|"
    + "|".join(_MONTHS)
    + r"|[0-9]{4})\b|[?;!]",
    re.I,
)
_SALT = "general_manager.chat.month_read.v1"


def month_change(text: str) -> str | None:
    match = _CHANGE.fullmatch(text.strip())
    return match[1].capitalize() if match else None


def _opening(text: str) -> re.Match[str] | None:
    match = _OPENING.search(text)
    if (
        match is None
        or match.end() != len(text.rstrip())
        or not text[: match.start()].strip()
        or _AMBIGUOUS.search(text[: match.start()])
    ):
        return None
    return match


def can_start(text: str) -> bool:
    return _opening(text) is not None


def _date(month: str, year: str) -> str:
    return date(int(year), 1 + _MONTHS.index(month.capitalize()), 1).isoformat()


def _fields(value: object) -> bool:
    """Retain only a validated selection tree, excluding arguments and literals."""
    return (
        isinstance(value, list)
        and bool(value)
        and all(
            bool(re.fullmatch(r"[_A-Za-z][_0-9A-Za-z]*", item))
            if isinstance(item, str)
            else isinstance(item, dict)
            and len(item) == 1
            and _fields(list(item))
            and _fields(next(iter(item.values())))
            for item in value
        )
    )


def _step(
    task: PlannedTask,
    sources: Sequence[EvidenceRecord],
    cited: tuple[str, ...],
    period: str | None,
) -> dict[str, Any] | None:
    if task.parent_id or len(task.requirements) < 2:
        return None
    overview, *details, query = task.requirements
    binding = overview.schema
    if (
        overview.kind != "schema"
        or not binding
        or binding.view != "overview"
        or binding.snapshot != "current"
        or query.kind != "query"
        or set(task.completion_criteria)
        != {r.requirement_id for r in task.requirements}
    ):
        return None
    own = [r for r in sources if r.task_id == task.task_id]
    if len(own) != len(task.requirements) or own[-1].evidence_id not in cited:
        return None
    source = own[-1]
    manager = binding.manager
    snapshot = _manager_contract_view(manager)[1]
    if not snapshot:
        return None
    selectors = []
    for req, record in zip((overview, *details), own[:-1], strict=True):
        if (
            req.kind != "schema"
            or req.schema is None
            or req.schema.manager != manager
            or (req is not overview and req.schema.view != "detail")
            or record.kind != "schema"
            or record.provenance.get("manager") != manager
            or record.provenance.get("schema_view") != req.schema.view
            or record.provenance.get("snapshot") != snapshot
            or not _schema_compatible(req, record)
        ):
            return None
        selectors.append(dict(req.schema.as_mapping(), snapshot="current"))
    read = complete_read(source, manager, snapshot)
    if read is None or len(read[1]) != 1:
        return None
    args, (row,) = read
    fields = args.get("fields")
    if not _fields(fields) or not args.get("filters"):
        return None
    if period is not None:
        bounds = {"startMonth": period, "endMonth": period}
        if (
            args.get("arguments") != {"parameters": bounds}
            or any(row.get(k, period) != period for k in bounds)
            or not any(v is not None for k, v in row.items() if k not in bounds)
            or any(
                len(series) != 1
                or not isinstance(series[0], dict)
                or series[0].get("month") != period
                for series in row.values()
                if isinstance(series, list)
            )
        ):
            return None
    elif args.get("arguments") or not query.query_field:
        return None
    return {
        "manager": manager,
        "snapshot": snapshot,
        "fields": fields,
        "selectors": selectors,
        "query_field": query.query_field.as_mapping() if query.query_field else None,
        "routing_features": list(task.routing_features),
    }


def _binding(
    conversation: Any,
    user: Any,
    origin: Any,
    answer: str,
    day: date | None,
    context: str,
    catalog: object,
) -> str | None:
    """Membership changes invalidate the hint. GraphQL still authorizes each read."""
    if (
        day is None
        or not getattr(user, "is_authenticated", False)
        or not getattr(user, "pk", None)
        or conversation.user_id != user.pk
        or not user.is_active
    ):
        return None
    # Compare membership state only; no permission decision is cached here.
    state = [
        conversation.pk,
        origin.pk,
        origin.content,
        answer,
        day.isoformat(),
        context,
        catalog,
        str(user.pk),
        user.is_staff,
        user.is_superuser,
        list(
            user.groups.order_by("pk", "permissions__pk").values_list(
                "pk", "name", "permissions__pk"
            )
        ),
        list(user.user_permissions.order_by("pk").values_list("pk", flat=True)),
    ]
    return sha256(
        json.dumps(state, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def seal(
    conversation: Any,
    user: Any,
    prepared: PreparedPlannedTurn,
    records: Sequence[EvidenceRecord],
    synthesis: SynthesisResult,
) -> dict[str, str] | None:
    """Store only the verified schema/field shape of a complete standalone read."""
    match = _opening(prepared.user_text)
    plan = prepared.plan
    if (
        match is None
        or plan.intent != "read"
        or len(plan.tasks) not in (1, 2)
        or synthesis.clarification_metadata is not None
    ):
        return None
    if prepared.choice_context:
        choices = prepared.choice_context.as_mapping()
        if any(
            choices.get(k)
            for k in (
                "questions",
                "choices",
                "definition_bindings",
                "clarification_requests",
            )
        ):
            return None
    steps = []
    for index, task in enumerate(plan.tasks):
        if task.depends_on != ((plan.tasks[0].task_id,) if index else ()):
            return None
        period = _date(match[1], match[2]) if index == len(plan.tasks) - 1 else None
        step = _step(task, records, synthesis.evidence_ids, period)
        if step is None:
            return None
        steps.append(step)
    prior = list(
        conversation.messages.filter(role__in=("user", "assistant")).order_by("-pk")[:2]
    )
    if (
        len(prior) != 1
        or prior[0].role != "user"
        or prior[0].content != prepared.user_text
    ):
        return None
    bound = _binding(
        conversation,
        user,
        prior[0],
        synthesis.answer,
        prepared.request_date,
        prepared.configured_context,
        prepared.catalog_summary,
    )
    if bound is None:
        return None
    return {
        "gm_month_read": signing.dumps({"source": bound, "steps": steps}, salt=_SALT)
    }


def _rebind(steps: list[dict[str, Any]], requested: str, period: str) -> dict[str, Any]:
    # Use neutral identifiers. Even a task ID can contain the previous month.
    tasks: list[dict[str, Any]] = []
    for index, step in enumerate(steps, 1):
        key = f"read_{index}"
        manager = step["manager"]
        aim = (
            f"Read startMonth = endMonth = {period} for the current subject."
            if index == len(steps)
            else "Identify the subject again from current data."
        )
        if index > 1:
            aim += " Use only the freshly established identity."
        read = {
            "kind": "query",
            "requirement_id": key + "_query",
            "operation": None,
            "description": aim
            + " Check the full visible scope. Consider the fields "
            + json.dumps(step["fields"], separators=(",", ":"))
            + ". Never substitute an earlier value.",
        }
        if step["query_field"] is not None:
            read["query_field"] = step["query_field"]
        inspections = [
            {
                "requirement_id": key + ("_schema" if ix == 0 else f"_detail_{ix}"),
                "kind": "schema",
                "operation": None,
                "description": f"Inspect the current {manager} schema.",
                "schema": selector,
            }
            for ix, selector in enumerate(step["selectors"])
        ]
        tasks.append(
            {
                "task_id": key,
                "objective": aim + " Updated request: " + requested,
                "depends_on": [tasks[0]["task_id"]] if tasks else [],
                "requirements": [*inspections, read],
                "completion_criteria": [
                    r["requirement_id"] for r in (*inspections, read)
                ],
                "routing_features": step["routing_features"],
            }
        )
    return {"intent": "read", "tasks": tasks}


def restore(
    conversation: Any,
    user: Any,
    messages: list[Message],
    text: str,
    day: date,
    context: str,
    catalog: object,
) -> PlanningResult | None:
    """Only trust a server-signed predecessor in this exact durable dialogue."""
    month = month_change(text)
    if not month or conversation is None or choice_questions(messages):
        return None
    turns = list(
        conversation.messages.filter(role__in=("user", "assistant")).order_by("-pk")[:4]
    )
    if len(turns) != 3 or [r.role for r in turns] != ["user", "assistant", "user"]:
        return None
    latest, assistant, origin = turns
    if (
        latest.content != text
        or [m.content for m in messages if m.role == "user"] != [origin.content, text]
        or len(messages) < 3
        or messages[-2].role != "assistant"
        or messages[-2].content != assistant.content
        or messages[-1].role != "user"
        or not isinstance(assistant.tool_result, dict)
        or set(assistant.tool_result) != {"gm_month_read"}
        or not isinstance(assistant.tool_result["gm_month_read"], str)
    ):
        return None
    match = _opening(origin.content)
    # Going back across December could also mean the next calendar year.
    if not match or _MONTHS.index(month) <= _MONTHS.index(match[1].capitalize()):
        return None
    try:
        data = signing.loads(assistant.tool_result["gm_month_read"], salt=_SALT)
    except (signing.BadSignature, TypeError, ValueError):
        return None
    bound = _binding(
        conversation, user, origin, assistant.content, day, context, catalog
    )
    if (
        not bound
        or data["source"] != bound
        or any(
            _manager_contract_view(step["manager"])[1] != step["snapshot"]
            for step in data["steps"]
        )
    ):
        return None
    request = origin.content[: match.start(1)] + month + origin.content[match.end(1) :]
    payload = _rebind(data["steps"], request, _date(month, match[2]))
    plan = validate_plan(payload)
    choices = None
    if context:
        choices = validate_choices(
            {
                "plan": payload,
                "choices": [],
                "clarification_requests": [],
                "definition_bindings": [],
            },
            messages,
            user_text=text,
            configured_context=context,
        )
    return PlanningResult(plan, TokenUsage(), choice_context=choices)
