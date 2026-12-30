"""Synchronous processing cannot authorize a dispatch after the stage cutoff."""

import asyncio

import pytest

from general_manager.chat.planned import provider_calls, scheduler
from general_manager.chat.providers.base import DoneEvent, TextChunkEvent, TokenUsage
from tests.unit.test_chat_planned_action_feedback import _runner
from tests.unit.test_chat_planned_multi_tool import _BatchProvider


@pytest.mark.parametrize("delay", [1.0, 3.75])
def test_no_provider_request_when_compaction_consumed_the_round(monkeypatch, delay):
    async def run():
        loop = asyncio.get_running_loop()
        original_clock = loop.time
        provider = _BatchProvider(
            [[TextChunkEvent("response"), DoneEvent(TokenUsage())]]
        )

        def expensive_projection(messages):
            frozen = original_clock() + delay
            monkeypatch.setattr(loop, "time", lambda: frozen)
            return messages

        monkeypatch.setattr(provider_calls, "compact_messages", expensive_projection)
        try:
            with pytest.raises(provider_calls.ProviderRoundTimeoutError) as terminal:
                await provider_calls.complete_provider_round(provider, [], [], 1.0)
            assert terminal.value.usage_observed is False
            assert not provider.seen
        finally:
            monkeypatch.setattr(loop, "time", original_clock)

    asyncio.run(run())


def test_overdue_executor_preparation_cannot_send_a_new_request(monkeypatch):
    runner = _runner()
    runtime = runner.runtimes["root"]
    provider = _BatchProvider(
        [
            [
                TextChunkEvent('{"action":"complete","evidence_ids":[]}'),
                DoneEvent(TokenUsage()),
            ]
        ]
    )
    monkeypatch.setattr(scheduler, "build_profile_provider", lambda _: provider)
    original = scheduler._executor_messages

    def slow_messages(*args, **kwargs):
        result = original(*args, **kwargs)
        runner.clock = lambda: runner.deadline + 0.1
        return result

    monkeypatch.setattr(scheduler, "_executor_messages", slow_messages)
    asyncio.run(runner._execute_one_pass(runtime, ()))
    assert not provider.seen
    assert runtime.status == "blocked" and runtime.reason == "deadline_exceeded"
    assert runner.prepared.budget.global_count == 0


@pytest.mark.parametrize("role", ["executor", "fallback"])
def test_provider_boundary_counts_once_on_entry_even_for_invalid_response(
    monkeypatch, role
):
    runner = _runner()
    runtime = runner.runtimes["root"]
    runtime.role = role
    observed = []

    class CountingProvider:
        async def complete(self, messages, tools):
            observed.append((runtime.role, runner.prepared.budget.global_count))
            yield TextChunkEvent("not a JSON action")
            yield DoneEvent(TokenUsage(7, 3))

    monkeypatch.setattr(
        scheduler, "build_profile_provider", lambda _: CountingProvider()
    )
    assert runner.prepared.budget.global_count == 0
    asyncio.run(runner._execute_one_pass(runtime, ()))
    assert observed == [(role, 1)]
    assert runner.prepared.budget.global_count == 1
    assert runner.usage == TokenUsage(7, 3)
