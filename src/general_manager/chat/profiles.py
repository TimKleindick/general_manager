"""Opt-in profile presets for planned chat providers."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, TypedDict

DEFAULT_RESPONSES_PLANNER_MODEL = "gpt-6.2-sol"
DEFAULT_RESPONSES_PLANNER_REASONING = "high"
DEFAULT_RESPONSES_DOWNSTREAM_MODEL = "gpt-6.1-terra"
DEFAULT_RESPONSES_DOWNSTREAM_REASONING = "medium"


class PlannedProviderProfileConfig(TypedDict):
    """One named entry accepted by the planned-chat provider settings."""

    provider: str
    provider_config: dict[str, Any]
    trust_group: str


def sol_terra_responses_profiles(
    *,
    provider: str,
    trust_group: str,
    provider_config: Mapping[str, Any] | None = None,
    planner_model: str = DEFAULT_RESPONSES_PLANNER_MODEL,
    downstream_model: str = DEFAULT_RESPONSES_DOWNSTREAM_MODEL,
) -> tuple[dict[str, PlannedProviderProfileConfig], dict[str, str]]:
    """Build Sol High and Terra Medium profiles for a Responses-capable provider.

    Pass deployment aliases if the endpoint uses them. Verify that both models
    and reasoning levels are available before enabling this opt-in preset. The
    provider must handle Responses tool calls and forward `reasoning_effort`.
    This helper does not construct a provider or change installed settings.
    """
    for key, value in (
        ("provider", provider),
        ("trust_group", trust_group),
        ("planner_model", planner_model),
        ("downstream_model", downstream_model),
    ):
        if not value.strip():
            message = f"{key} must be a non-empty string."
            raise ValueError(message)

    profiles: dict[str, PlannedProviderProfileConfig] = {}
    for role, model, effort in (
        ("planner", planner_model, DEFAULT_RESPONSES_PLANNER_REASONING),
        ("executor", downstream_model, DEFAULT_RESPONSES_DOWNSTREAM_REASONING),
        ("synthesizer", downstream_model, DEFAULT_RESPONSES_DOWNSTREAM_REASONING),
        ("fallback", downstream_model, DEFAULT_RESPONSES_DOWNSTREAM_REASONING),
    ):
        config = deepcopy(dict(provider_config or {}))
        config.update(model=model, reasoning_effort=effort)
        profiles[role] = {
            "provider": provider,
            "provider_config": config,
            "trust_group": trust_group,
        }
    return profiles, {role: role for role in profiles}
