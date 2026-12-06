"""An opt-in Responses preset must not change existing provider settings."""

from __future__ import annotations

import pytest

from general_manager.chat.planned.config import (
    get_planned_chat_settings,
    profile_for_role,
)
from general_manager.chat.profiles import sol_terra_responses_profiles


def test_responses_profile_preset_uses_the_preferred_models() -> None:
    profiles, roles = sol_terra_responses_profiles(
        provider="project.ResponsesProvider", trust_group="local"
    )

    assert roles == {
        "planner": "planner",
        "executor": "executor",
        "synthesizer": "synthesizer",
        "fallback": "fallback",
    }
    assert profiles["planner"]["provider_config"] == {
        "model": "gpt-6.2-sol",
        "reasoning_effort": "high",
    }
    for role in ("executor", "synthesizer", "fallback"):
        assert profiles[role]["provider_config"] == {
            "model": "gpt-6.1-terra",
            "reasoning_effort": "medium",
        }


def test_responses_profile_preserves_explicit_deployment_aliases_and_config(
    settings,
) -> None:
    provider = "project.ResponsesProvider"
    base = {"model": "legacy", "timeout_seconds": 25, "custom": {"allow": ["read"]}}
    profiles, roles = sol_terra_responses_profiles(
        provider=provider,
        provider_config=base,
        trust_group="same-project",
        planner_model="verified-sol-deployment",
        downstream_model="verified-terra-deployment",
    )
    settings.GENERAL_MANAGER = {
        "CHAT": {
            "provider": provider,
            "provider_config": base,
            "provider_profiles": profiles,
            "planned": {"roles": roles},
        }
    }

    normalized = get_planned_chat_settings()
    for role in roles:
        entry = profile_for_role(normalized, role)
        assert entry.provider_path == provider
        assert entry.trust_group == "same-project"
        assert entry.provider_config == {
            "model": (
                "verified-sol-deployment"
                if role == "planner"
                else "verified-terra-deployment"
            ),
            "timeout_seconds": 25,
            "reasoning_effort": "high" if role == "planner" else "medium",
            "custom": {"allow": ["read"]},
        }

    profiles["executor"]["provider_config"]["custom"]["allow"].append("local-only")
    assert profiles["synthesizer"]["provider_config"]["custom"] == {"allow": ["read"]}
    assert base == {
        "model": "legacy",
        "timeout_seconds": 25,
        "custom": {"allow": ["read"]},
    }


@pytest.mark.parametrize("role_model", ["planner_model", "downstream_model"])
def test_responses_preset_rejects_missing_deployment_alias(role_model: str) -> None:
    with pytest.raises(ValueError, match=f"{role_model} must be a non-empty string"):
        sol_terra_responses_profiles(
            provider="project.ResponsesProvider",
            trust_group="local",
            **{role_model: " "},
        )
