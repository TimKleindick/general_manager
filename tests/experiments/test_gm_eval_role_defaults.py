"""Check that the Responses eval preset selects and sends the intended roles."""

from __future__ import annotations

import asyncio

import pytest

from experiments.gm_eval.cli import parser
from experiments.gm_eval.profiles import (
    bind_provider_factory,
    make_profile,
    siwc_factory,
)
from experiments.gm_eval.trace import TraceRecorder
from general_manager.chat.planned.config import (
    build_profile_provider,
    get_planned_chat_settings,
    profile_for_role,
)
from general_manager.chat.providers.base import Message

_EXPECTED = {
    "planner": ("gpt-6.2-sol", "high"),
    "executor": ("gpt-6.1-terra", "medium"),
    "synthesizer": ("gpt-6.1-terra", "medium"),
    "fallback": ("gpt-6.1-terra", "medium"),
}


def test_default_eval_profile_matches_the_offline_cli() -> None:
    assert (
        parser().parse_args(["harness"]).profile == make_profile().name == "sol-terra"
    )


def test_default_eval_roles_reach_the_responses_transport(settings) -> None:
    requests: list[tuple[str, str]] = []

    class Replay:
        async def stream(self, body):
            requests.append((body["model"], body["reasoning"]["effort"]))
            yield {"type": "response.output_text.delta", "delta": "answer"}
            yield {"type": "response.completed", "response": {"output": []}}

    settings.GENERAL_MANAGER = {"CHAT": make_profile().chat_settings()}
    trace = TraceRecorder()

    async def run() -> None:
        with bind_provider_factory(siwc_factory(Replay()), trace):
            planned = get_planned_chat_settings()
            for role in _EXPECTED:
                provider = build_profile_provider(profile_for_role(planned, role))
                assert [
                    event
                    async for event in provider.complete(
                        [Message("user", "question")], []
                    )
                ]

    asyncio.run(run())
    assert requests == list(_EXPECTED.values())
    assert [
        (call["role"], call["model"], call["reasoning"]) for call in trace.calls
    ] == [(role, *policy) for role, policy in _EXPECTED.items()]


@pytest.mark.parametrize(
    ("name", "expected_models"),
    [
        ("strong-only", ["strong"] * 4),
        ("weak-only", ["weak"] * 4),
        ("weak-fallback", ["weak", "weak", "weak", "strong"]),
    ],
)
def test_explicit_eval_profiles_keep_their_models_and_effort(name, expected_models):
    profile = make_profile(
        name, weak_model="weak", strong_model="strong", reasoning="low"
    )
    configured = [profile.role_config(role) for role in _EXPECTED]
    assert [role["model"] for role in configured] == expected_models
    assert {role["reasoning"] for role in configured} == {"low"}
