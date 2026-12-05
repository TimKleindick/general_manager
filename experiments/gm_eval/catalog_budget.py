"""Offline paired request-size measurement for catalog encodings.

This helper builds the real planner requests but does not execute them. The
read-only eval runner remains responsible for model quality and permissions.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from hashlib import sha256
import json
from typing import Any

from experiments.siwc_eval.provider import encode as encode_responses_input
from general_manager.chat.planned.planner import _request_messages
from general_manager.chat.planned.schema_projection import compact_messages
from general_manager.chat.providers.base import TOOL_RESULT_MISSING, Message

TokenCounter = Callable[[str], int]


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _fingerprint(value: Any) -> str:
    return sha256(_json(value).encode()).hexdigest()


def compact_catalog(summary: Mapping[str, Any]) -> dict[str, Any]:
    """Keep the caller's exact exposed roots and domain metadata in fewer bytes."""
    if summary.get("contract_version") != 2 or not isinstance(
        index := summary.get("schema"), Mapping
    ):
        message = "Expected a version 2 planner catalog"
        raise ValueError(message)
    directory = [[name, list(entry["roots"])] for name, entry in sorted(index.items())]
    return {
        "contract_version": 2,
        "catalog": deepcopy(summary["catalog"]),
        "schema_encoding": "rows of [manager name, GraphQL root names]",
        "schema": directory,
    }


def _bound_history(history: Sequence[Message]) -> list[dict[str, Any]]:
    return [
        {
            "role": m.role,
            "content": m.content,
            "tool_call_id": m.tool_call_id,
            "tool_name": m.tool_name,
            "tool_result_sha256": (
                None
                if m.tool_result is TOOL_RESULT_MISSING
                else _fingerprint(m.tool_result)
            ),
            "tool_calls": [(call.id, call.name, call.args) for call in m.tool_calls],
            "schema_origin": m.historical_schema.binding
            if m.historical_schema
            else None,
        }
        for m in history
    ]


def compare_planner_catalogs(
    *,
    summary: Mapping[str, Any],
    scenarios: Mapping[str, tuple[str, Sequence[Message]]],
    token_counter: TokenCounter | None = None,
    tokenizer_name: str | None = None,
    configured_context: str = "",
) -> dict[str, Any]:
    """Build paired requests without a provider, using the same scope and history."""
    if (token_counter is None) != (tokenizer_name is None):
        message = "A local token counter must identify its tokenizer"
        raise ValueError(message)
    if not scenarios:
        message = "No evaluation scenarios"
        raise ValueError(message)
    compact = compact_catalog(summary)

    def usage(text: str) -> dict[str, Any]:
        return {
            "bytes": len(text.encode()),
            "estimated_tokens": token_counter(text) if token_counter else None,
        }

    pairs = []
    for name, (question, history) in sorted(scenarios.items()):
        root = {
            "name": name,
            "question_and_history_sha256": _fingerprint(
                [question, configured_context, _bound_history(history)]
            ),
        }
        modes = {}
        for label, catalog in (("current", summary), ("compact", compact)):
            request = _request_messages(
                question,
                list(history),
                catalog,
                correction=False,
                configured_context=configured_context,
            )
            transport = compact_messages(request)
            content = "\n".join(message.content for message in transport)
            responses_input = _json(encode_responses_input(transport))
            modes[label] = {
                "message_count": len(request),
                "catalog": usage(_json(catalog)),
                "request_message_content": usage(content),
                "responses_input": usage(responses_input),
            }
        pairs.append({**root, "variants": modes})
    return {
        "comparison": "planner-catalog/1",
        "mode": "offline",
        "provider_requests": 0,
        "model_quality_measured": False,
        "provider_cache_measured": False,
        "tokenizer": tokenizer_name,
        "catalog_sha256": _fingerprint(summary),
        "compact_catalog_sha256": _fingerprint(compact),
        "pairs": pairs,
    }
