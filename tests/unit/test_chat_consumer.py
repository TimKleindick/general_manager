from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
import unittest
import pytest
from unittest.mock import AsyncMock, patch

from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.test import TransactionTestCase
from django.test.utils import override_settings
from django.utils import timezone

from general_manager.chat.consumer import (
    ChatConsumer,
    _has_tool_after_last_user,
    _iter_provider_events,
)
from general_manager.chat.models import ChatConversation, ChatPendingConfirmation
from general_manager.chat.providers.base import (
    DoneEvent,
    Message,
    TextChunkEvent,
    TokenUsage,
    ToolCallEvent,
)
from general_manager.chat.rate_limits import enforce_chat_rate_limit


@pytest.fixture(autouse=True)
def _require_explicit_planned_test_provider(monkeypatch):
    """Keep migrated unit tests from contacting an unconfigured model endpoint."""
    from general_manager.chat.planned import config

    original = config.import_string

    required_message = "Use an explicit offline Planned provider in this test."

    def resolve(path):
        if path.startswith("general_manager.chat.providers"):
            raise AssertionError(required_message)
        return original(path)

    monkeypatch.setattr(config, "import_string", resolve)


async def _receive_prevalidated_mutation(consumer, payload):
    """Exercise retained write-loop behavior after an explicit mutation handoff.

    These tests pin write continuation mechanics, not read classification. The
    separate migration tests run genuine Planned reads through each transport.
    """
    with (
        patch(
            "general_manager.chat.consumer.prepare_planned_turn",
            new=AsyncMock(return_value=SimpleNamespace(mutation_plan=object())),
        ),
        patch.object(consumer, "_planned_catalog_summary", return_value={}),
    ):
        await consumer.receive_json(payload)
        pending = getattr(consumer, "_provider_task", None)
        if pending is not None:
            await pending


EXECUTE_TOOL_EVENT_LOOP_ERROR = "execute_chat_tool ran in the event loop"


def _execute_tool_off_event_loop(result: Any) -> Any:
    def _execute(*_args: object, **_kwargs: object) -> Any:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return result
        raise AssertionError(EXECUTE_TOOL_EVENT_LOOP_ERROR)

    return _execute


class _Session:
    def __init__(self, session_key: str | None = None) -> None:
        self.session_key = session_key
        self.saved = False

    def save(self) -> None:
        self.saved = True
        if self.session_key is None:
            self.session_key = "generated-session-key"


class _Provider:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        self.calls.append({"messages": messages, "tools": tools})
        del tools
        yield TextChunkEvent(content=f"echo:{messages[-1].content}")
        yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=2))


class _ExplodingProvider:
    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        raise RuntimeError("secret provider stack detail")  # noqa: TRY003
        yield  # pragma: no cover


class _TimeoutProvider:
    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        raise TimeoutError("provider timed out")  # noqa: TRY003
        yield  # pragma: no cover


class _ClosableDoneProvider:
    def __init__(self) -> None:
        self.closed = False

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        try:
            yield DoneEvent(usage=TokenUsage())
            await asyncio.sleep(1)
        finally:
            self.closed = True


class _ToolLoopProvider:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []
        self._call_count = 0

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        self.calls.append({"messages": messages, "tools": tools})
        if self._call_count == 0:
            self._call_count += 1
            yield ToolCallEvent(
                id="tool-1",
                name="search_managers",
                args={"query": "parts"},
            )
            yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))
            return
        yield TextChunkEvent(content="final answer")
        yield DoneEvent(usage=TokenUsage(input_tokens=2, output_tokens=3))


class _TwoCallsInOneCompletionProvider:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        self.calls.append({"messages": list(messages), "tools": tools})
        if len(self.calls) == 1:
            yield ToolCallEvent(
                id="query-1",
                name="query",
                args={"manager": "Part", "fields": ["name"]},
            )
            yield ToolCallEvent(
                id="search-2",
                name="search_managers",
                args={"query": "parts", "limit": 2},
            )
            yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))
            return
        yield TextChunkEvent(content="Both calls completed.")
        yield DoneEvent(usage=TokenUsage(input_tokens=2, output_tokens=3))


class _MutationBatchProvider:
    def __init__(self, events: list[ToolCallEvent]) -> None:
        self.events = events

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        for event in self.events:
            yield event
        yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))


class _ConfirmResumeProvider:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        self.calls.append({"messages": messages, "tools": tools})
        yield TextChunkEvent(content=f"resume:{messages[-1].content}")
        yield DoneEvent(usage=TokenUsage(input_tokens=3, output_tokens=4))


class _InfiniteToolProvider:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        self.calls.append({"messages": messages, "tools": tools})
        yield ToolCallEvent(
            id=f"tool-loop-{len(self.calls)}",
            name="search_managers",
            args={"query": "parts"},
        )
        yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))


class _MissingToolRecoveryProvider:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        self.calls.append({"messages": messages, "tools": tools})
        if len(self.calls) == 1:
            yield TextChunkEvent(content="Steel and Cobalt.")
            yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))
            return
        yield TextChunkEvent(content="Steel and Cobalt from query results.")
        yield DoneEvent(usage=TokenUsage(input_tokens=2, output_tokens=2))


class _EmptyAfterToolRecoveryProvider:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        self.calls.append({"messages": messages, "tools": tools})
        if len(self.calls) == 1:
            yield ToolCallEvent(
                id="tool-1",
                name="find_path",
                args={"from_manager": "ProjectManager", "to_manager": "PartManager"},
            )
            yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))
            return
        if len(self.calls) == 2:
            yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))
            return
        yield TextChunkEvent(content="Apollo from query results.")
        yield DoneEvent(usage=TokenUsage(input_tokens=2, output_tokens=2))


class _PathOnlyRecordRecoveryProvider:
    def __init__(self) -> None:
        self.calls: list[list[object]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del tools
        self.calls.append(list(messages))
        if len(self.calls) == 1:
            yield ToolCallEvent(
                id="path-1",
                name="find_path",
                args={
                    "from_manager": "SyntheticManager01",
                    "to_manager": "SyntheticManager08",
                },
            )
            yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))
            return
        if len(self.calls) == 2:
            yield TextChunkEvent(content="I found a path, but no records yet.")
            yield DoneEvent(usage=TokenUsage(input_tokens=2, output_tokens=2))
            return
        if len(self.calls) == 3:
            yield ToolCallEvent(
                id="query-1",
                name="query",
                args={
                    "manager": "SyntheticManager08",
                    "query": {"fields": ["name"]},
                },
            )
            yield DoneEvent(usage=TokenUsage(input_tokens=3, output_tokens=3))
            return
        yield TextChunkEvent(content="Found record: Recovered Synthetic Row.")
        yield DoneEvent(usage=TokenUsage(input_tokens=4, output_tokens=4))


class _NoPathRecordProvider:
    def __init__(self) -> None:
        self.calls: list[list[object]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del tools
        self.calls.append(list(messages))
        if len(self.calls) == 1:
            yield ToolCallEvent(
                id="search-1",
                name="search_managers",
                args={"query": "TargetManager SourceManager"},
            )
            yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))
            return
        if len(self.calls) == 2:
            yield ToolCallEvent(
                id="path-1",
                name="find_path",
                args={
                    "from_manager": "SourceManager",
                    "to_manager": "TargetManager",
                },
            )
            yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))
            return
        if len(self.calls) == 3:
            yield TextChunkEvent(content="I cannot continue from that path result.")
            yield DoneEvent(usage=TokenUsage(input_tokens=2, output_tokens=2))
            return
        yield ToolCallEvent(
            id="query-1",
            name="query",
            args={"manager": "TargetManager", "query": {"fields": ["name"]}},
        )
        yield DoneEvent(usage=TokenUsage(input_tokens=3, output_tokens=3))


def _deny_permission(*_args: object, **_kwargs: object) -> bool:
    return False


class ChatConsumerDurableTimeoutPersistenceTests(TransactionTestCase):
    def test_expired_durable_timeout_claims_row_before_cancellation_resume(
        self,
    ) -> None:
        conversation = ChatConversation.objects.create(session_key="timeout-real")
        expired = ChatPendingConfirmation.objects.create(
            conversation=conversation,
            confirmation_id="tool-timeout-real",
            mutation_name="createPart",
            payload={"input": {"name": "Bolt"}},
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.conversation = conversation
        pending = {
            "id": "tool-timeout-real",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": expired.expires_at,
            "durable": True,
        }
        consumer._pending_confirmation = pending

        async def run() -> None:
            consumer._confirmation_waiter = asyncio.get_running_loop().create_future()
            with patch.object(
                consumer,
                "_resolve_pending_confirmation",
                new_callable=AsyncMock,
            ) as resolve:
                await consumer._await_confirmation_timeout(
                    confirmation_id="tool-timeout-real",
                    timeout_seconds=0,
                )

            resolve.assert_awaited_once_with(
                pending=pending,
                confirmed=False,
                cancellation_reason="confirmation_timed_out",
            )

        asyncio.run(run())
        expired.refresh_from_db()
        assert expired.resolved_at is not None


class ChatConsumerConnectTests(unittest.TestCase):
    def test_connect_rejects_when_permission_denied(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }

        async def run() -> None:
            with (
                patch(
                    "general_manager.chat.consumer.get_chat_permission",
                    return_value=_deny_permission,
                ),
                patch.object(consumer, "close", new_callable=AsyncMock) as mock_close,
                patch.object(consumer, "accept", new_callable=AsyncMock) as mock_accept,
            ):
                await consumer.connect()
                mock_close.assert_called_once_with(code=4403)
                mock_accept.assert_not_called()

        asyncio.run(run())

    def test_connect_closes_and_emits_error_when_permission_raises(self) -> None:
        consumer = ChatConsumer()
        user = AnonymousUser()
        consumer.scope = {
            "user": user,
            "session": _Session("existing-key"),
        }
        original_error = RuntimeError("secret permission detail")

        def raise_permission(*_args: object, **_kwargs: object) -> bool:
            raise original_error

        async def run() -> None:
            with (
                patch(
                    "general_manager.chat.consumer.get_chat_permission",
                    return_value=raise_permission,
                ),
                patch.object(consumer, "close", new_callable=AsyncMock) as mock_close,
                patch.object(consumer, "accept", new_callable=AsyncMock) as mock_accept,
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch("general_manager.chat.consumer.emit_chat_error") as chat_error,
            ):
                await consumer.connect()

            mock_close.assert_called_once_with(code=1011)
            mock_accept.assert_not_called()
            mock_send_json.assert_not_called()
            chat_error.assert_called_once_with(
                user=user,
                error=original_error,
                context={"transport": "websocket", "phase": "connect"},
            )

        asyncio.run(run())

    def test_connect_does_not_construct_unused_mutation_provider(self) -> None:
        consumer = ChatConsumer()
        user = AnonymousUser()
        consumer.scope = {
            "user": user,
            "session": _Session("existing-key"),
        }
        original_error = RuntimeError("secret provider setup detail")

        async def run() -> None:
            with (
                patch(
                    "general_manager.chat.consumer.get_chat_permission",
                    return_value=None,
                ),
                patch(
                    "general_manager.chat.consumer.import_provider",
                    side_effect=original_error,
                ) as unused_provider,
                patch.object(consumer, "close", new_callable=AsyncMock) as mock_close,
                patch.object(consumer, "accept", new_callable=AsyncMock) as mock_accept,
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch("general_manager.chat.consumer.emit_chat_error") as chat_error,
            ):
                with patch.object(
                    consumer,
                    "_get_persistent_conversation",
                    new=AsyncMock(return_value=object()),
                ):
                    await consumer.connect()

            mock_close.assert_not_called()
            mock_accept.assert_called_once_with()
            mock_send_json.assert_not_called()
            chat_error.assert_not_called()
            unused_provider.assert_not_called()
            assert consumer.provider is None

        asyncio.run(run())

    def test_connect_closes_and_emits_error_when_conversation_setup_fails(
        self,
    ) -> None:
        consumer = ChatConsumer()
        user = AnonymousUser()
        consumer.scope = {
            "user": user,
            "session": _Session("existing-key"),
        }
        original_error = RuntimeError("secret persistence detail")

        async def run() -> None:
            with (
                patch(
                    "general_manager.chat.consumer.get_chat_permission",
                    return_value=None,
                ),
                patch(
                    "general_manager.chat.consumer.import_provider",
                    return_value=_Provider,
                ),
                patch(
                    "general_manager.chat.models.ChatConversation.for_actor",
                    side_effect=original_error,
                ),
                patch.object(consumer, "close", new_callable=AsyncMock) as mock_close,
                patch.object(consumer, "accept", new_callable=AsyncMock) as mock_accept,
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch("general_manager.chat.consumer.emit_chat_error") as chat_error,
            ):
                await consumer.connect()

            mock_close.assert_called_once_with(code=1011)
            mock_accept.assert_not_called()
            mock_send_json.assert_not_called()
            chat_error.assert_called_once_with(
                user=user,
                error=original_error,
                context={"transport": "websocket", "phase": "connect"},
            )

        asyncio.run(run())

    def test_connect_creates_session_key_before_accepting(self) -> None:
        consumer = ChatConsumer()
        session = _Session()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": session,
        }

        async def run() -> None:
            with (
                patch(
                    "general_manager.chat.consumer.get_chat_permission",
                    return_value=None,
                ),
                patch(
                    "general_manager.chat.consumer.import_provider",
                    return_value=_Provider,
                ),
                patch.object(
                    consumer,
                    "_get_persistent_conversation",
                    new_callable=AsyncMock,
                    return_value=None,
                ) as setup_conversation,
                patch.object(consumer, "accept", new_callable=AsyncMock) as mock_accept,
            ):
                await consumer.connect()
                mock_accept.assert_called_once_with()
                setup_conversation.assert_awaited_once_with(suppress_errors=False)
                assert consumer.session_key == "generated-session-key"
                assert session.saved is True

        asyncio.run(run())


@pytest.mark.parametrize("message_type", ["message", "confirm"])
@pytest.mark.parametrize("decision", ["allow", "deny", "error"])
def test_websocket_renews_chat_admission_before_new_work(message_type, decision):
    consumer = ChatConsumer()
    consumer.scope = {
        "user": AnonymousUser(),
        "session": _Session("existing-key"),
    }
    permission_calls = []
    current_decision = "allow"
    original_error = RuntimeError("private admission failure")

    def permission(user, scope):
        assert user is consumer.scope["user"]
        assert scope is consumer.scope
        permission_calls.append(current_decision)
        if current_decision == "error":
            raise original_error
        return current_decision == "allow"

    async def run():
        nonlocal current_decision
        with (
            patch(
                "general_manager.chat.consumer.get_chat_permission",
                return_value=permission,
            ),
            patch.object(consumer, "accept", new=AsyncMock()),
            patch.object(consumer, "close", new=AsyncMock()) as close,
            patch.object(consumer, "send_json", new=AsyncMock()) as send,
            patch.object(
                consumer,
                "_get_persistent_conversation",
                new=AsyncMock(return_value=None),
            ),
            patch.object(consumer, "_record_message", new=AsyncMock()) as record,
            patch.object(consumer, "_load_history", new=AsyncMock(return_value=[])),
            patch.object(
                consumer, "_stream_message_turn", new=AsyncMock(return_value=False)
            ) as message_turn,
            patch.object(
                consumer, "_stream_provider_turn", new=AsyncMock()
            ) as continuation,
            patch.object(
                consumer,
                "_claim_durable_pending_confirmation",
                new=AsyncMock(return_value=True),
            ) as claim,
            patch(
                "general_manager.chat.consumer.execute_confirmed_chat_mutation",
                return_value={"status": "executed", "data": {}},
            ) as mutate,
            patch(
                "general_manager.chat.consumer.enforce_chat_rate_limit",
                return_value=None,
            ) as rate_limit,
            patch("general_manager.chat.consumer.emit_chat_error") as chat_error,
        ):
            await consumer.connect()
            current_decision = decision
            payload = {"type": "message", "text": "Read data after connection"}
            if message_type == "confirm":
                consumer._pending_confirmation = {
                    "id": "confirm-admission",
                    "mutation": "createPart",
                    "input": {"name": "Bolt"},
                    "messages": [],
                    "history": [],
                    "durable": True,
                    "expires_at": timezone.now() + timedelta(seconds=30),
                }
                payload = {
                    "type": "confirm",
                    "confirmation_id": "confirm-admission",
                    "confirmed": True,
                }
            await consumer.receive_json(payload)

            assert permission_calls == ["allow", decision]
            if decision == "allow":
                close.assert_not_awaited()
                if message_type == "message":
                    message_turn.assert_awaited_once()
                    mutate.assert_not_called()
                else:
                    claim.assert_awaited_once()
                    mutate.assert_called_once()
                    continuation.assert_awaited_once()
            else:
                rate_limit.assert_not_called()
                record.assert_not_awaited()
                message_turn.assert_not_awaited()
                claim.assert_not_awaited()
                mutate.assert_not_called()
                continuation.assert_not_awaited()
                if decision == "deny":
                    close.assert_awaited_once_with(code=4403)
                else:
                    assert chat_error.call_args.kwargs["error"] is original_error
                    send.assert_awaited_once_with(
                        {
                            "type": "error",
                            "message": "Chat request failed.",
                            "code": "chat_error",
                        }
                    )

    asyncio.run(run())


@pytest.mark.parametrize("action", ["reject", "timeout"])
def test_revoked_websocket_cancels_confirmation_without_provider_resume(action):
    consumer = ChatConsumer()
    consumer.scope = {
        "user": AnonymousUser(),
        "session": _Session("existing-key"),
    }
    allowed = True
    permission_calls = []

    def permission(_user, _scope):
        permission_calls.append(allowed)
        return allowed

    async def run():
        nonlocal allowed
        with (
            patch(
                "general_manager.chat.consumer.get_chat_permission",
                return_value=permission,
            ),
            patch.object(consumer, "accept", new=AsyncMock()),
            patch.object(consumer, "close", new=AsyncMock()) as close,
            patch.object(consumer, "send_json", new=AsyncMock()) as send,
            patch.object(
                consumer,
                "_get_persistent_conversation",
                new=AsyncMock(return_value=None),
            ),
            patch.object(consumer, "_record_message", new=AsyncMock()) as record,
            patch.object(
                consumer,
                "_claim_durable_pending_confirmation",
                new=AsyncMock(return_value=True),
            ) as claim,
            patch(
                "general_manager.chat.consumer.execute_confirmed_chat_mutation"
            ) as mutate,
        ):
            await consumer.connect()
            allowed = False
            consumer.provider = _ConfirmResumeProvider()
            consumer._pending_confirmation = {
                "id": "cancel-admission",
                "mutation": "createPart",
                "input": {"name": "Bolt"},
                "messages": [],
                "history": [],
                "durable": True,
                "expires_at": timezone.now() + timedelta(seconds=30),
            }
            consumer._confirmation_waiter = asyncio.get_running_loop().create_future()
            if action == "reject":
                await consumer.receive_json(
                    {
                        "type": "confirm",
                        "confirmation_id": "cancel-admission",
                        "confirmed": False,
                    }
                )
            else:
                await consumer._await_confirmation_timeout(
                    confirmation_id="cancel-admission", timeout_seconds=0
                )

            assert permission_calls == [True, False]
            assert consumer.provider.calls == []
            mutate.assert_not_called()
            claim.assert_awaited_once()
            assert consumer._pending_confirmation is None
            assert consumer._confirmation_waiter is None
            assert consumer._confirmation_timeout_task is None
            result = {
                "status": "cancelled",
                "reason": "user_rejected"
                if action == "reject"
                else "confirmation_timed_out",
            }
            assert record.await_args.kwargs["tool_result"] == result
            send.assert_awaited_once_with(
                {
                    "type": "tool_result",
                    "id": "cancel-admission",
                    "name": "mutate",
                    "result": result,
                }
            )
            close.assert_awaited_once_with(code=4403)

    asyncio.run(run())


class ChatConsumerMessageTests(unittest.TestCase):
    def test_provider_iterator_closes_a_stream_after_done(self) -> None:
        provider = _ClosableDoneProvider()

        async def run() -> None:
            events = [
                event
                async for event in _iter_provider_events(
                    provider, [Message(role="user", content="hello")], []
                )
            ]
            assert events == [DoneEvent(usage=TokenUsage())]
            assert provider.closed is True

        asyncio.run(run())

    def test_has_tool_after_last_user_returns_false_without_user_or_tool(self) -> None:
        assert _has_tool_after_last_user([]) is False
        assert (
            _has_tool_after_last_user(
                [SimpleNamespace(role="assistant", content="hello")]
            )
            is False
        )

    def test_mutation_continuation_streams_text_and_done_events(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.test"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
            ):
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "hello"}
                )
                assert mock_send_json.await_args_list[0].args[0] == {
                    "type": "text_chunk",
                    "content": "echo:hello",
                }
                assert mock_send_json.await_args_list[1].args[0] == {
                    "type": "done",
                    "usage": {"input_tokens": 1, "output_tokens": 2},
                }
                assert consumer._history_cache is not None
                assert consumer._history_cache[-1]["content"] == "echo:hello"
                provider_messages = consumer.provider.calls[0]["messages"]
                assert provider_messages[0].role == "system"
                assert provider_messages[0].content == "system prompt text"
                assert provider_messages[-1].content == "hello"

        asyncio.run(run())

    @override_settings(GENERAL_MANAGER={"CHAT": {"ttl_hours": 1}})
    def test_open_socket_does_not_refresh_an_expired_conversation(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {"user": AnonymousUser(), "session": _Session("existing-key")}
        consumer.session_key = "existing-key"
        consumer._history_cache = [{"role": "user", "content": "expired"}]
        consumer.conversation = ChatConversation(
            updated_at=timezone.now() - timedelta(hours=2)
        )
        with (
            patch.object(
                consumer, "_get_persistent_conversation", return_value=None
            ) as resume,
            patch.object(consumer, "send_json", new=AsyncMock()),
            patch(
                "general_manager.chat.consumer.enforce_chat_rate_limit", return_value=1
            ),
        ):
            asyncio.run(consumer.receive_json({"type": "message", "text": "hello"}))
            resume.assert_awaited_once()
            assert not consumer._history_cache

    def test_default_websocket_read_cannot_use_legacy_loop(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {"user": AnonymousUser(), "session": _Session("existing-key")}
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.test"

        async def read(*args, **kwargs):
            yield {"type": "text_chunk", "content": "planned"}
            yield {"type": "done", "orchestration": {"status": "complete"}}

        async def run():
            with (
                patch.object(consumer, "send_json", new=AsyncMock()) as send,
                patch(
                    "general_manager.chat.consumer.prepare_planned_turn",
                    new=AsyncMock(return_value=SimpleNamespace(mutation_plan=None)),
                ) as prepare,
                patch.object(consumer, "_planned_catalog_summary", return_value={}),
                patch(
                    "general_manager.chat.consumer.iter_planned_read_events", new=read
                ),
                patch.object(
                    consumer,
                    "_stream_provider_turn",
                    new=AsyncMock(side_effect=AssertionError("legacy read")),
                ),
            ):
                await consumer.receive_json({"type": "message", "text": "hello"})
                await consumer._provider_task
                prepare.assert_awaited_once()
                assert [call.args[0]["type"] for call in send.await_args_list] == [
                    "text_chunk",
                    "done",
                ]
                assert consumer.provider.calls == []

        asyncio.run(run())

    def test_receive_json_streams_planned_read_events(self) -> None:
        """Calling the legacy loop for a read plan would hide planned task IDs."""
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.test"
        planned_turn = SimpleNamespace(
            mutation_plan=None,
            completed_task_context={
                "objective": "private-context-marker",
                "completion_criteria": ["private-evidence-id"],
            },
        )

        async def planned_events(*_args: object, **_kwargs: object):
            yield {"type": "tool_call", "task_id": "task_1", "id": "call_1"}
            yield {"type": "tool_result", "task_id": "task_1", "id": "call_1"}
            yield {"type": "text_chunk", "content": "planned synthesis"}
            yield {
                "type": "done",
                "usage": {"input_tokens": 3, "output_tokens": 4},
                "orchestration": {"status": "complete"},
            }

        async def fail_legacy(*_args: object, **_kwargs: object) -> None:
            raise AssertionError

        async def run() -> None:
            with (
                patch.object(consumer, "send_json", new_callable=AsyncMock) as send,
                patch(
                    "general_manager.chat.consumer.get_planned_chat_settings",
                    return_value=SimpleNamespace(enabled=True),
                ),
                patch(
                    "general_manager.chat.consumer.prepare_planned_turn",
                    new=AsyncMock(return_value=planned_turn),
                ),
                patch(
                    "general_manager.chat.consumer.iter_planned_read_events",
                    new=planned_events,
                ),
                patch.object(consumer, "_stream_provider_turn", new=fail_legacy),
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ) as legacy,
            ):
                await consumer.receive_json({"type": "message", "text": "hello"})
                provider_task = consumer._provider_task
                assert provider_task is not None
                await provider_task

            legacy.assert_not_called()
            events = [call.args[0] for call in send.await_args_list]
            assert [event["type"] for event in events] == [
                "tool_call",
                "tool_result",
                "text_chunk",
                "done",
            ]
            assert all("task_id" in event for event in events[:2])
            assert "private-context-marker" not in json.dumps(events)
            assert "private-evidence-id" not in json.dumps(events)
            assert "completed_task_context" not in json.dumps(events)
            assert events[2] == {"type": "text_chunk", "content": "planned synthesis"}
            assert events[-1]["orchestration"]["status"] == "complete"

        asyncio.run(run())

    def test_disconnect_cancels_active_planned_scheduler_turn(self) -> None:
        """Leaving the scheduler task alive would continue provider work after disconnect."""
        consumer = ChatConsumer()
        consumer.scope = {"user": AnonymousUser(), "session": _Session("key")}
        consumer.conversation = None
        entered = asyncio.Event()
        cancelled = asyncio.Event()

        async def prepare(*_args: object, **_kwargs: object) -> object:
            return SimpleNamespace(mutation_plan=None)

        async def stream(*_args: object, **_kwargs: object):
            entered.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.set()
                raise
            yield {"type": "done"}

        async def run() -> None:
            with (
                patch(
                    "general_manager.chat.consumer.get_planned_chat_settings",
                    return_value=SimpleNamespace(enabled=True),
                ),
                patch(
                    "general_manager.chat.consumer.prepare_planned_turn", new=prepare
                ),
                patch(
                    "general_manager.chat.consumer.iter_planned_read_events",
                    new=stream,
                ),
                patch(
                    "general_manager.chat.consumer.AsyncJsonWebsocketConsumer.disconnect",
                    new_callable=AsyncMock,
                ),
            ):
                task = asyncio.create_task(
                    consumer._stream_message_turn(
                        "show parts",
                        [Message(role="user", content="show parts")],
                        [],
                    )
                )
                await asyncio.wait_for(entered.wait(), timeout=1)
                provider_task = consumer._provider_task
                assert provider_task is not None
                assert provider_task is not task
                await consumer.disconnect(1000)
                await asyncio.gather(task, return_exceptions=True)

            assert cancelled.is_set()
            assert consumer._provider_task is None

        asyncio.run(run())

    def test_disconnect_cancels_planning_before_a_scheduler_task_exists(self) -> None:
        """A disconnect must cancel an in-progress planner, not only its iterator."""
        consumer = ChatConsumer()
        consumer.scope = {"user": AnonymousUser(), "session": _Session("key")}
        consumer.session_key = "key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.planner-cancel"
        entered = asyncio.Event()
        cancelled = asyncio.Event()

        async def prepare(*_args: object, **_kwargs: object) -> object:
            entered.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.set()
                raise
            return SimpleNamespace(mutation_plan=None)

        async def run() -> None:
            receive_task: asyncio.Task[None] | None = None
            try:
                with (
                    patch.object(consumer, "send_json", new_callable=AsyncMock),
                    patch.object(
                        consumer,
                        "_get_persistent_conversation",
                        new_callable=AsyncMock,
                        return_value=None,
                    ),
                    patch(
                        "general_manager.chat.consumer.get_planned_chat_settings",
                        return_value=SimpleNamespace(enabled=True),
                    ),
                    patch(
                        "general_manager.chat.consumer.prepare_planned_turn",
                        new=prepare,
                    ),
                    patch(
                        "general_manager.chat.consumer.build_system_prompt",
                        return_value="system prompt text",
                    ),
                    patch(
                        "general_manager.chat.consumer.AsyncJsonWebsocketConsumer.disconnect",
                        new_callable=AsyncMock,
                    ),
                ):
                    receive_task = asyncio.create_task(
                        consumer.receive_json({"type": "message", "text": "show parts"})
                    )
                    await asyncio.wait_for(entered.wait(), timeout=1)
                    await consumer.disconnect(1000)
                    await asyncio.wait_for(cancelled.wait(), timeout=1)
                    await asyncio.wait_for(receive_task, timeout=1)

                assert consumer._provider_task is None
                assert consumer._active_turn is not None
                assert consumer._active_turn.done()
            finally:
                if receive_task is not None and not receive_task.done():
                    receive_task.cancel()
                    await asyncio.gather(receive_task, return_exceptions=True)

        asyncio.run(run())

    def test_disconnect_cleans_up_a_planned_task_cancelled_before_its_first_step(
        self,
    ) -> None:
        """Task-finally cleanup cannot run when disconnect cancels before scheduling."""
        consumer = ChatConsumer()
        consumer.scope = {"user": AnonymousUser(), "session": _Session("key")}
        consumer.session_key = "key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.prestart-cancel"

        async def run() -> None:
            with (
                patch(
                    "general_manager.chat.consumer.get_planned_chat_settings",
                    return_value=SimpleNamespace(enabled=True),
                ),
                patch(
                    "general_manager.chat.consumer.AsyncJsonWebsocketConsumer.disconnect",
                    new_callable=AsyncMock,
                ),
            ):
                consumer._active_turn = asyncio.get_running_loop().create_future()
                started = await consumer._stream_message_turn(
                    "show parts", [Message(role="user", content="show parts")], []
                )
                provider_task = consumer._provider_task
                assert started is True
                assert provider_task is not None
                assert provider_task.done() is False

                await consumer.disconnect(1000)

            assert provider_task.cancelled()
            assert consumer._provider_task is None
            assert consumer._active_turn is not None
            assert consumer._active_turn.done()

        asyncio.run(run())

    def test_receive_json_rejects_non_object_payload(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.bad-payload"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch("general_manager.chat.consumer.emit_chat_error") as chat_error,
            ):
                await consumer.receive_json([])

            mock_send_json.assert_awaited_once_with(
                {"type": "error", "message": "Unknown chat event.", "code": "bad_event"}
            )
            chat_error.assert_not_called()
            assert consumer.provider.calls == []

        asyncio.run(run())

    def test_receive_json_rejects_unknown_event_type(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.unknown-event"

        async def run() -> None:
            with patch.object(
                consumer, "send_json", new_callable=AsyncMock
            ) as mock_send_json:
                await consumer.receive_json({"type": "unknown"})

            mock_send_json.assert_awaited_once_with(
                {"type": "error", "message": "Unknown chat event.", "code": "bad_event"}
            )
            assert consumer.provider.calls == []

        asyncio.run(run())

    def test_receive_json_rejects_message_while_confirmation_pending(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer._pending_confirmation = {"id": "tool-1"}

        async def run() -> None:
            with patch.object(
                consumer, "send_json", new_callable=AsyncMock
            ) as mock_send_json:
                await consumer.receive_json({"type": "message", "text": "hello"})

            mock_send_json.assert_awaited_once_with(
                {
                    "type": "error",
                    "message": "A mutation confirmation is still pending.",
                    "code": "confirmation_pending",
                }
            )
            assert consumer.provider.calls == []

        asyncio.run(run())

    def test_receive_json_rejects_blank_message_text(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()

        async def run() -> None:
            with patch.object(
                consumer, "send_json", new_callable=AsyncMock
            ) as mock_send_json:
                await consumer.receive_json({"type": "message", "text": "  "})

            mock_send_json.assert_awaited_once_with(
                {
                    "type": "error",
                    "message": "Message text is required.",
                    "code": "bad_message",
                }
            )
            assert consumer.provider.calls == []

        asyncio.run(run())

    def test_mutation_continuation_errors_use_public_message(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ExplodingProvider()
        consumer.channel_name = "chat.public-error"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
            ):
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "hello"}
                )

            assert mock_send_json.await_args_list[-1].args[0] == {
                "type": "error",
                "message": "Chat request failed.",
                "code": "chat_error",
            }

        asyncio.run(run())

    def test_mutation_continuation_timeout_errors_report_the_deadline_public_reason(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _TimeoutProvider()
        consumer.channel_name = "chat.timeout-error"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
            ):
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "hello"}
                )

            assert mock_send_json.await_args_list[-1].args[0] == {
                "type": "error",
                "message": "The request reached its time limit.",
                "code": "deadline_exceeded",
            }

        asyncio.run(run())

    def test_receive_json_setup_errors_use_public_message_and_emit_signal(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.setup-error"
        original_error = RuntimeError("secret setup detail")

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch.object(
                    consumer,
                    "_load_history",
                    side_effect=original_error,
                ),
                patch("general_manager.chat.consumer.emit_chat_error") as chat_error,
            ):
                await consumer.receive_json({"type": "message", "text": "hello"})

            error_event = mock_send_json.await_args_list[-1].args[0]
            assert error_event == {
                "type": "error",
                "message": "Chat request failed.",
                "code": "chat_error",
            }
            assert "secret setup detail" not in str(error_event)
            chat_error.assert_called_once()
            assert chat_error.call_args.kwargs["error"] is original_error
            assert chat_error.call_args.kwargs["context"] == {
                "transport": "websocket",
                "session_key": "existing-key",
            }

        asyncio.run(run())

    def test_receive_json_rejects_concurrent_messages(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.test"

        async def run() -> None:
            loop = asyncio.get_running_loop()
            consumer._active_turn = loop.create_future()
            with patch.object(
                consumer, "send_json", new_callable=AsyncMock
            ) as mock_send_json:
                await consumer.receive_json({"type": "message", "text": "hello"})
                mock_send_json.assert_awaited_once_with(
                    {
                        "type": "error",
                        "message": "A chat turn is already in progress.",
                        "code": "turn_in_progress",
                    }
                )
            consumer._active_turn.cancel()

        asyncio.run(run())

    def test_receive_json_rejects_message_when_rate_limit_exceeded(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
            "client": ("127.0.0.1", 80),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.rate-limit"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.enforce_chat_rate_limit",
                    return_value={
                        "scope": "session:existing-key",
                        "retry_after_seconds": 60,
                    },
                ),
            ):
                await consumer.receive_json({"type": "message", "text": "hello"})
                assert mock_send_json.await_args_list[0].args[0] == {
                    "type": "error",
                    "message": "Chat rate limit exceeded. Try again later.",
                    "code": "rate_limited",
                    "retry_after_seconds": 60,
                }
                assert consumer.provider.calls == []

        asyncio.run(run())

    def test_mutation_continuation_records_token_usage_without_double_counting_request(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.rate-limit-tokens"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.consumer.enforce_chat_rate_limit",
                    return_value=None,
                ) as limit,
            ):
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "hello"}
                )

            assert limit.call_count == 3
            assert limit.call_args_list[0].kwargs == {}
            assert limit.call_args_list[1].kwargs == {
                "count_request": False,
            }
            assert limit.call_args_list[2].kwargs == {
                "input_tokens": 1,
                "output_tokens": 2,
                "count_request": False,
            }
            assert mock_send_json.await_args_list[-1].args[0] == {
                "type": "done",
                "usage": {"input_tokens": 1, "output_tokens": 2},
            }

        asyncio.run(run())

    def test_mutation_continuation_rejects_next_message_after_token_budget_reached(
        self,
    ) -> None:
        cache.clear()
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
            "client": ("127.0.0.1", 80),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _Provider()
        consumer.channel_name = "chat.rate-limit-token-admission"

        async def run() -> None:
            with (
                override_settings(
                    GENERAL_MANAGER={
                        "CHAT": {
                            "rate_limit": {
                                "requests": 100,
                                "tokens": 3,
                                "window_seconds": 30,
                            }
                        }
                    }
                ),
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
            ):
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "hello"}
                )
                assert len(consumer.provider.calls) == 1
                first_call_messages = consumer.provider.calls[0]["messages"]
                assert first_call_messages[-1].content == "hello"
                assert mock_send_json.await_args_list[-1].args[0] == {
                    "type": "done",
                    "usage": {"input_tokens": 1, "output_tokens": 2},
                }

                mock_send_json.reset_mock()
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "again"}
                )

                mock_send_json.assert_awaited_once_with(
                    {
                        "type": "error",
                        "message": "Chat rate limit exceeded. Try again later.",
                        "code": "rate_limited",
                        "retry_after_seconds": 30,
                    }
                )
                assert len(consumer.provider.calls) == 1
                assert consumer._history_cache is not None
                assert [
                    item for item in consumer._history_cache if item["role"] == "user"
                ] == [{"role": "user", "content": "hello"}]

        try:
            asyncio.run(run())
        finally:
            cache.clear()

    def test_rate_limit_admission_checks_existing_token_counters(self) -> None:
        try:
            cases = [
                ("tokens", {"input_tokens": 1, "output_tokens": 0}),
                ("input_tokens", {"input_tokens": 1, "output_tokens": 0}),
                ("output_tokens", {"input_tokens": 0, "output_tokens": 1}),
            ]
            for budget_name, usage in cases:
                with self.subTest(budget_name=budget_name):
                    cache.clear()
                    scope = {
                        "user": AnonymousUser(),
                        "session": _Session(f"{budget_name}-session"),
                        "client": ("127.0.0.1", 80),
                    }
                    with override_settings(
                        GENERAL_MANAGER={
                            "CHAT": {
                                "rate_limit": {
                                    "requests": 100,
                                    budget_name: 1,
                                    "window_seconds": 30,
                                }
                            }
                        }
                    ):
                        assert (
                            enforce_chat_rate_limit(
                                scope,
                                **usage,
                                count_request=False,
                            )
                            is None
                        )
                        assert enforce_chat_rate_limit(scope) == {
                            "scope": f"session:{budget_name}-session",
                            "retry_after_seconds": 30,
                        }
        finally:
            cache.clear()

    def test_load_history_returns_cache_when_database_read_fails(self) -> None:
        consumer = ChatConsumer()
        consumer.conversation = SimpleNamespace(pk=1)
        consumer._history_cache = [{"role": "assistant", "content": "cached"}]

        async def run() -> None:
            with patch(
                "general_manager.chat.models.get_conversation_messages",
                side_effect=RuntimeError("db unavailable"),
            ):
                history = await consumer._load_history()

            assert history == [{"role": "assistant", "content": "cached"}]

        asyncio.run(run())

    def test_record_message_persists_and_updates_cache(self) -> None:
        consumer = ChatConsumer()
        consumer.conversation = SimpleNamespace(pk=1)
        consumer._history_cache = None

        async def run() -> None:
            with patch(
                "general_manager.chat.models.append_chat_message",
                return_value=None,
            ) as append_message:
                await consumer._record_message(
                    role="assistant",
                    content="Saved answer",
                    tool_name="query",
                    tool_args={"manager": "PartManager"},
                    tool_result={"data": []},
                )

            append_message.assert_called_once_with(
                consumer.conversation,
                role="assistant",
                content="Saved answer",
                tool_name="query",
                tool_args={"manager": "PartManager"},
                tool_result={"data": []},
            )
            assert consumer._history_cache == [
                {"role": "assistant", "content": "Saved answer"}
            ]

        asyncio.run(run())

    def test_mutation_continuation_executes_tool_calls_and_resumes_provider(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ToolLoopProvider()
        consumer.channel_name = "chat.tools"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.consumer.execute_chat_tool",
                    return_value=[{"manager": "PartManager"}],
                ) as execute_chat_tool,
            ):
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "hello"}
                )

                assert mock_send_json.await_args_list[0].args[0] == {
                    "type": "tool_call",
                    "id": "tool-1",
                    "name": "search_managers",
                    "args": {"query": "parts"},
                }
                assert mock_send_json.await_args_list[1].args[0] == {
                    "type": "tool_result",
                    "id": "tool-1",
                    "name": "search_managers",
                    "result": [{"manager": "PartManager"}],
                }
                assert mock_send_json.await_args_list[2].args[0] == {
                    "type": "text_chunk",
                    "content": "final answer",
                }
                assert mock_send_json.await_args_list[3].args[0] == {
                    "type": "done",
                    "usage": {"input_tokens": 3, "output_tokens": 4},
                }
                called_name, called_args, called_context = (
                    execute_chat_tool.call_args.args
                )
                assert called_name == "search_managers"
                assert called_args == {"query": "parts"}
                assert called_context.user is consumer.scope["user"]
                second_call_messages = consumer.provider.calls[1]["messages"]
                assert second_call_messages[-1].role == "tool"
                assert "PartManager" in second_call_messages[-1].content
                assert second_call_messages[-1].tool_call_id == "tool-1"
                assert second_call_messages[-1].tool_name == "search_managers"
                assert second_call_messages[-1].tool_result == [
                    {"manager": "PartManager"}
                ]
                assert second_call_messages[-2].role == "assistant"
                assert second_call_messages[-2].content == ""
                assert second_call_messages[-2].tool_calls == (
                    ToolCallEvent(
                        id="tool-1",
                        name="search_managers",
                        args={"query": "parts"},
                    ),
                )

        asyncio.run(run())

    def test_mutation_continuation_retains_every_call_from_one_completion(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _TwoCallsInOneCompletionProvider()
        consumer.channel_name = "chat.tools.batch"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.consumer.execute_chat_tool",
                    side_effect=[
                        {"status": "success", "rows": [{"name": "A"}]},
                        {"status": "success", "matches": ["PartManager"]},
                    ],
                ) as execute_tool,
            ):
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "hello"}
                )

            assert execute_tool.call_count == 2
            provider_messages = consumer.provider.calls[1]["messages"]
            assert provider_messages[-3] == Message(
                role="assistant",
                content="",
                tool_calls=(
                    ToolCallEvent(
                        id="query-1",
                        name="query",
                        args={"manager": "Part", "fields": ["name"]},
                    ),
                    ToolCallEvent(
                        id="search-2",
                        name="search_managers",
                        args={"query": "parts", "limit": 2},
                    ),
                ),
            )
            assert provider_messages[-2].tool_call_id == "query-1"
            assert provider_messages[-2].tool_result == {
                "status": "success",
                "rows": [{"name": "A"}],
            }
            assert provider_messages[-1].tool_call_id == "search-2"
            assert provider_messages[-1].tool_result == {
                "status": "success",
                "matches": ["PartManager"],
            }
            assert [
                call.args[0]["id"]
                for call in mock_send_json.await_args_list
                if call.args[0]["type"] == "tool_result"
            ] == ["query-1", "search-2"]

        asyncio.run(run())

    def test_mutation_continuation_rejects_mutation_batches_before_any_action(
        self,
    ) -> None:
        batches = [
            [
                ToolCallEvent(
                    id="mutate-1",
                    name="mutate",
                    args={"mutation": "createPart", "input": {"name": "A"}},
                ),
                ToolCallEvent(
                    id="mutate-2",
                    name="mutate",
                    args={"mutation": "createPart", "input": {"name": "B"}},
                ),
            ],
            [
                ToolCallEvent(
                    id="query-1",
                    name="query",
                    args={"manager": "Part", "fields": ["name"]},
                ),
                ToolCallEvent(
                    id="mutate-1",
                    name="mutate",
                    args={"mutation": "createPart", "input": {"name": "A"}},
                ),
            ],
        ]

        async def run(batch: list[ToolCallEvent]) -> None:
            consumer = ChatConsumer()
            consumer.scope = {
                "user": AnonymousUser(),
                "session": _Session("existing-key"),
            }
            consumer.session_key = "existing-key"
            consumer.provider = _MutationBatchProvider(batch)
            consumer.channel_name = "chat.tools.mutation-batch"
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.consumer.execute_chat_tool"
                ) as execute_tool,
                patch(
                    "general_manager.chat.models.create_pending_confirmation"
                ) as create_pending,
            ):
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "update"}
                )

            assert [call.args[0] for call in send_json.await_args_list] == [
                {
                    "type": "error",
                    "message": "Request mutations one at a time.",
                    "code": "mutation_batch_unsupported",
                }
            ]
            execute_tool.assert_not_called()
            create_pending.assert_not_called()

        for batch in batches:
            with self.subTest(batch=[event.id for event in batch]):
                asyncio.run(run(batch))

    def test_mutation_continuation_rejects_batch_exceeding_retry_budget_before_actions(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _TwoCallsInOneCompletionProvider()
        consumer.channel_name = "chat.tools.batch-budget"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.consumer.get_chat_settings",
                    return_value={
                        "max_retries_per_message": 1,
                        "recover_missing_tool_calls": False,
                    },
                ),
                patch(
                    "general_manager.chat.consumer.execute_chat_tool"
                ) as execute_tool,
                patch(
                    "general_manager.chat.consumer.enforce_chat_rate_limit",
                    side_effect=[None, None, None],
                ) as rate_limit,
            ):
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "hello"}
                )

            assert [call.args[0] for call in send_json.await_args_list] == [
                {
                    "type": "error",
                    "message": "Chat tool retry limit exceeded.",
                    "code": "tool_retry_limit",
                }
            ]
            execute_tool.assert_not_called()
            rate_limit.assert_any_call(
                consumer.scope,
                input_tokens=1,
                output_tokens=1,
                count_request=False,
            )

        asyncio.run(run())

    def test_handle_tool_call_executes_tool_off_event_loop(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ToolLoopProvider()
        consumer.channel_name = "chat.tools.async"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.execute_chat_tool",
                    side_effect=_execute_tool_off_event_loop(
                        [{"manager": "PartManager"}]
                    ),
                ) as execute_chat_tool,
                patch.object(
                    consumer,
                    "_stream_provider_turn",
                    new_callable=AsyncMock,
                ) as stream_turn,
            ):
                should_resume = await consumer._handle_tool_call(
                    ToolCallEvent(
                        id="tool-async",
                        name="search_managers",
                        args={"query": "parts"},
                    ),
                    [SimpleNamespace(role="user", content="hello")],
                    [],
                    tool_retries=0,
                )

            assert should_resume is True
            execute_chat_tool.assert_called_once()
            assert mock_send_json.await_args_list[1].args[0] == {
                "type": "tool_result",
                "id": "tool-async",
                "name": "search_managers",
                "result": [{"manager": "PartManager"}],
            }
            stream_turn.assert_awaited_once()

        asyncio.run(run())

    def test_stream_provider_turn_stops_when_retry_limit_already_reached(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _InfiniteToolProvider()

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.get_chat_settings",
                    return_value={"max_retries_per_message": 1},
                ),
            ):
                await consumer._stream_provider_turn(
                    [SimpleNamespace(role="user", content="List parts")],
                    [],
                    tool_retries=1,
                )

            mock_send_json.assert_awaited_once_with(
                {
                    "type": "error",
                    "message": "Chat tool retry limit exceeded.",
                    "code": "tool_retry_limit",
                }
            )

    def test_mutation_continuation_stops_after_maximum_tool_retries(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _InfiniteToolProvider()
        consumer.channel_name = "chat.retry-cap"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.consumer.execute_chat_tool",
                    return_value=[{"manager": "PartManager"}],
                ),
                patch(
                    "general_manager.chat.consumer.get_chat_settings",
                    return_value={"max_retries_per_message": 2},
                ),
            ):
                await _receive_prevalidated_mutation(
                    consumer, {"type": "message", "text": "hello"}
                )
                assert mock_send_json.await_args_list[-1].args[0] == {
                    "type": "error",
                    "message": "Chat tool retry limit exceeded.",
                    "code": "tool_retry_limit",
                }
                assert len(consumer.provider.calls) == 3

        asyncio.run(run())

    def test_mutation_continuation_recovers_missing_tool_answer_when_setting_enabled(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _MissingToolRecoveryProvider()
        consumer.channel_name = "chat.grounding"

        async def run() -> None:
            with (
                override_settings(
                    GENERAL_MANAGER={
                        "CHAT": {
                            "recover_missing_tool_calls": True,
                        }
                    }
                ),
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
            ):
                await _receive_prevalidated_mutation(
                    consumer,
                    {
                        "type": "message",
                        "text": "Which materials have density above 7?",
                    },
                )

            sent_messages = [call.args[0] for call in mock_send_json.await_args_list]
            assert {
                "type": "text_chunk",
                "content": "Steel and Cobalt.",
            } not in sent_messages
            assert sent_messages[-2] == {
                "type": "text_chunk",
                "content": "Steel and Cobalt from query results.",
            }
            assert sent_messages[-1] == {
                "type": "done",
                "usage": {"input_tokens": 3, "output_tokens": 3},
            }
            assert consumer._history_cache is not None
            assert consumer._history_cache[-1]["content"] == (
                "Steel and Cobalt from query results."
            )
            assert len(consumer.provider.calls) == 2
            recovery_messages = consumer.provider.calls[1]["messages"]
            assert recovery_messages[-1].role == "system"
            assert "Do not answer from memory" in recovery_messages[-1].content

        asyncio.run(run())

    def test_mutation_continuation_recovers_empty_response_after_tool_result(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _EmptyAfterToolRecoveryProvider()
        consumer.channel_name = "chat.empty-grounding"

        async def run() -> None:
            with (
                override_settings(
                    GENERAL_MANAGER={
                        "CHAT": {
                            "recover_missing_tool_calls": True,
                        }
                    }
                ),
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.consumer.execute_chat_tool",
                    return_value=["parts"],
                ),
            ):
                await _receive_prevalidated_mutation(
                    consumer,
                    {
                        "type": "message",
                        "text": "What projects contain parts with cobalt?",
                    },
                )

            sent_messages = [call.args[0] for call in mock_send_json.await_args_list]
            assert sent_messages[-2] == {
                "type": "text_chunk",
                "content": "Apollo from query results.",
            }
            assert sent_messages[-1] == {
                "type": "done",
                "usage": {"input_tokens": 4, "output_tokens": 4},
            }
            assert len(consumer.provider.calls) == 3
            recovery_messages = consumer.provider.calls[2]["messages"]
            assert any(
                message.role == "system"
                and "previous tool result is not a final answer" in message.content
                for message in recovery_messages
            )

        asyncio.run(run())

    def test_mutation_continuation_recovers_path_only_record_answer_by_requiring_query(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        provider = _PathOnlyRecordRecoveryProvider()
        consumer.provider = provider
        consumer.channel_name = "chat.path-query-grounding"

        def execute_tool(name, args, context):  # type: ignore[no-untyped-def]
            del args, context
            if name == "find_path":
                return {
                    "path": ["synthetic01", "synthetic08"],
                    "from_manager": "SyntheticManager01",
                    "to_manager": "SyntheticManager08",
                }
            if name == "query":
                return {"rows": [{"name": "Recovered Synthetic Row"}]}
            raise AssertionError(name)

        async def run() -> None:
            with (
                override_settings(
                    GENERAL_MANAGER={
                        "CHAT": {
                            "recover_missing_tool_calls": True,
                        }
                    }
                ),
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.consumer.execute_chat_tool",
                    side_effect=execute_tool,
                ),
            ):
                await _receive_prevalidated_mutation(
                    consumer,
                    {
                        "type": "message",
                        "text": (
                            "Find records in SyntheticManager08 related to the first "
                            "SyntheticManager01 item."
                        ),
                    },
                )

            sent_messages = [call.args[0] for call in mock_send_json.await_args_list]
            assert {
                "type": "text_chunk",
                "content": "I found a path, but no records yet.",
            } not in sent_messages
            assert sent_messages[-2] == {
                "type": "text_chunk",
                "content": "Found record: Recovered Synthetic Row.",
            }
            assert sent_messages[-1] == {
                "type": "done",
                "usage": {"input_tokens": 10, "output_tokens": 10},
            }
            assert provider.calls[2][-1].content
            assert (
                "Schema and path tools are not data queries"
                in provider.calls[2][-1].content
            )

        asyncio.run(run())

    def test_mutation_continuation_does_not_recover_after_empty_find_path_result(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        provider = _NoPathRecordProvider()
        consumer.provider = provider
        consumer.channel_name = "chat.no-path-grounding"
        tool_names: list[str] = []

        def execute_tool(name, args, context):  # type: ignore[no-untyped-def]
            del args, context
            tool_names.append(name)
            if name == "search_managers":
                return [{"manager": "TargetManager"}, {"manager": "SourceManager"}]
            if name == "find_path":
                return {"path": []}
            if name == "query":
                return {"rows": [{"name": "Unexpected Row"}]}
            raise AssertionError(name)

        async def run() -> None:
            with (
                override_settings(
                    GENERAL_MANAGER={
                        "CHAT": {
                            "recover_missing_tool_calls": True,
                        }
                    }
                ),
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.consumer.execute_chat_tool",
                    side_effect=execute_tool,
                ),
            ):
                await _receive_prevalidated_mutation(
                    consumer,
                    {
                        "type": "message",
                        "text": (
                            "Find records in TargetManager related to SourceManager."
                        ),
                    },
                )

            sent_messages = [call.args[0] for call in mock_send_json.await_args_list]
            assert {
                "type": "text_chunk",
                "content": "I cannot continue from that path result.",
            } in sent_messages
            assert tool_names == ["search_managers", "find_path"]
            assert len(provider.calls) == 3
            assert not any(
                message.role == "system"
                and "Schema and path tools are not data queries" in message.content
                for call_messages in provider.calls
                for message in call_messages
            )

        asyncio.run(run())

    def test_receive_json_emits_confirmation_event_for_confirmed_mutation_tool(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ToolLoopProvider()
        consumer.channel_name = "chat.confirm"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.consumer.execute_chat_tool",
                    return_value={
                        "status": "confirmation_required",
                        "mutation": "createPart",
                        "input": {"name": "Bolt"},
                    },
                ),
                patch.object(
                    consumer,
                    "_stream_provider_turn",
                    new_callable=AsyncMock,
                ) as stream_turn,
            ):
                await consumer._handle_tool_call(
                    ToolCallEvent(
                        id="tool-2",
                        name="mutate",
                        args={"mutation": "createPart", "input": {"name": "Bolt"}},
                    ),
                    [SimpleNamespace(role="system", content="system prompt text")],
                    [],
                    tool_retries=0,
                )
                assert mock_send_json.await_args_list[0].args[0]["type"] == "tool_call"
                assert mock_send_json.await_args_list[1].args[0] == {
                    "type": "confirm_mutation",
                    "id": "tool-2",
                    "mutation": "createPart",
                    "input": {"name": "Bolt"},
                }
                stream_turn.assert_not_awaited()

        asyncio.run(run())

    def test_receive_json_fails_closed_when_confirmation_persist_fails(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ToolLoopProvider()
        consumer.channel_name = "chat.confirm.persistence-failed"
        consumer.conversation = SimpleNamespace(pk=1)
        original_error = RuntimeError("db unavailable")

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.execute_chat_tool",
                    return_value={
                        "status": "confirmation_required",
                        "mutation": "createPart",
                        "input": {"name": "Bolt"},
                    },
                ),
                patch(
                    "general_manager.chat.models.create_pending_confirmation",
                    side_effect=original_error,
                ),
                patch("general_manager.chat.consumer.emit_chat_error") as chat_error,
            ):
                should_resume = await consumer._handle_tool_call(
                    ToolCallEvent(
                        id="tool-non-durable",
                        name="mutate",
                        args={"mutation": "createPart", "input": {"name": "Bolt"}},
                    ),
                    [SimpleNamespace(role="system", content="system prompt text")],
                    [],
                    tool_retries=0,
                )

            assert should_resume is True
            assert consumer._pending_confirmation is None
            assert consumer._confirmation_waiter is None
            assert consumer._confirmation_timeout_task is None
            chat_error.assert_called_once_with(
                user=consumer.scope["user"],
                error=original_error,
                context={
                    "transport": "websocket",
                    "phase": "create_pending_confirmation",
                    "confirmation_id": "tool-non-durable",
                    "conversation_id": 1,
                    "session_key": "existing-key",
                },
            )
            sent_payloads = [call.args[0] for call in mock_send_json.await_args_list]
            assert all(
                payload["type"] != "confirm_mutation" for payload in sent_payloads
            )
            assert sent_payloads[-1] == {
                "type": "error",
                "message": "Chat request failed.",
                "code": "chat_error",
            }
            assert "db unavailable" not in str(sent_payloads)

        asyncio.run(run())

    def test_receive_json_confirm_executes_pending_mutation_and_resumes(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.resume"
        consumer._pending_confirmation = {
            "id": "tool-9",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
        }
        pending_state_at_execution: list[dict[str, object] | None] = []

        def execute_confirmed_mutation(**_kwargs: object) -> dict[str, object]:
            pending_state_at_execution.append(consumer._pending_confirmation)
            return {"status": "executed", "data": {"success": True}}

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.execute_confirmed_chat_mutation",
                    side_effect=execute_confirmed_mutation,
                ) as execute_chat_tool,
            ):
                await consumer.receive_json(
                    {"type": "confirm", "confirmation_id": "tool-9", "confirmed": True}
                )
                called_args = execute_chat_tool.call_args.kwargs
                assert called_args["mutation"] == "createPart"
                assert called_args["input"] == {"name": "Bolt"}
                assert set(called_args) == {"mutation", "input", "context"}
                assert pending_state_at_execution == [None]
                assert called_args["context"].user is consumer.scope["user"]
                assert mock_send_json.await_args_list[0].args[0] == {
                    "type": "tool_result",
                    "id": "tool-9",
                    "name": "mutate",
                    "result": {"status": "executed", "data": {"success": True}},
                }
                assert mock_send_json.await_args_list[1].args[0] == {
                    "type": "text_chunk",
                    "content": 'resume:{"data": {"success": true}, "status": "executed"}',
                }
                assert consumer._pending_confirmation is None
                assert consumer._confirmation_timeout_task is None

        asyncio.run(run())

    def test_resolve_pending_confirmation_executes_mutation_off_event_loop(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.resume.async"
        pending = {
            "id": "tool-async",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
        }

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.execute_confirmed_chat_mutation",
                    side_effect=_execute_tool_off_event_loop({"status": "executed"}),
                ) as execute_chat_tool,
                patch.object(
                    consumer,
                    "_stream_provider_turn",
                    new_callable=AsyncMock,
                ) as stream_turn,
            ):
                await consumer._resolve_pending_confirmation(
                    pending=pending,
                    confirmed=True,
                    cancellation_reason="user_rejected",
                )

            execute_chat_tool.assert_called_once()
            assert mock_send_json.await_args_list[0].args[0] == {
                "type": "tool_result",
                "id": "tool-async",
                "name": "mutate",
                "result": {"status": "executed"},
            }
            stream_turn.assert_awaited_once()

        asyncio.run(run())

    def test_receive_json_rejects_message_during_confirmation_followup_stream(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.resume.exclusive"
        consumer._pending_confirmation = {
            "id": "tool-exclusive",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
        }

        async def run() -> None:
            stream_entered = asyncio.Event()
            release_stream = asyncio.Event()
            second_stream_started = asyncio.Event()
            stream_calls = 0

            async def stream_turn(*_args: object, **_kwargs: object) -> None:
                nonlocal stream_calls
                stream_calls += 1
                if stream_calls == 1:
                    stream_entered.set()
                    await release_stream.wait()
                    return
                second_stream_started.set()

            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.execute_confirmed_chat_mutation",
                    return_value={"status": "executed"},
                ),
                patch(
                    "general_manager.chat.consumer.enforce_chat_rate_limit",
                    return_value=None,
                ),
                patch.object(
                    consumer,
                    "_stream_provider_turn",
                    side_effect=stream_turn,
                ),
            ):
                confirm_task = asyncio.create_task(
                    consumer.receive_json(
                        {
                            "type": "confirm",
                            "confirmation_id": "tool-exclusive",
                            "confirmed": True,
                        }
                    )
                )
                try:
                    await asyncio.wait_for(stream_entered.wait(), timeout=1)
                    await consumer.receive_json({"type": "message", "text": "second"})

                    assert {
                        "type": "error",
                        "message": "A chat turn is already in progress.",
                        "code": "turn_in_progress",
                    } in [call.args[0] for call in mock_send_json.await_args_list]
                    assert second_stream_started.is_set() is False
                finally:
                    release_stream.set()
                    await confirm_task

        asyncio.run(run())

    def test_receive_json_confirm_claims_in_memory_durable_pending_before_execution(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.resume.durable-claim"
        consumer.conversation = SimpleNamespace(pk=1)
        consumer._pending_confirmation = {
            "id": "tool-durable",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
            "durable": True,
        }
        calls: list[str] = []

        def claim_pending(**_kwargs: object) -> object:
            calls.append("claim")
            return object()

        def execute_confirmed_mutation(**_kwargs: object) -> dict[str, object]:
            calls.append("execute")
            return {"status": "executed"}

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.claim_for_conversation",
                    side_effect=claim_pending,
                ) as claim_for_conversation,
                patch(
                    "general_manager.chat.consumer.execute_confirmed_chat_mutation",
                    side_effect=execute_confirmed_mutation,
                ) as execute_chat_tool,
            ):
                await consumer.receive_json(
                    {
                        "type": "confirm",
                        "confirmation_id": "tool-durable",
                        "confirmed": True,
                    }
                )

            claim_for_conversation.assert_called_once_with(
                conversation=consumer.conversation,
                confirmation_id="tool-durable",
            )
            execute_chat_tool.assert_called_once()
            assert calls == ["claim", "execute"]
            assert mock_send_json.await_args_list[0].args[0] == {
                "type": "tool_result",
                "id": "tool-durable",
                "name": "mutate",
                "result": {"status": "executed"},
            }

        asyncio.run(run())

    def test_receive_json_confirm_rejects_durable_pending_when_claim_missing(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.resume.durable-claimed-elsewhere"
        consumer.conversation = SimpleNamespace(pk=1)
        consumer._pending_confirmation = {
            "id": "tool-claimed",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
            "durable": True,
        }

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.claim_for_conversation",
                    return_value=None,
                ) as claim_for_conversation,
                patch(
                    "general_manager.chat.consumer.execute_confirmed_chat_mutation",
                ) as execute_chat_tool,
            ):
                await consumer.receive_json(
                    {
                        "type": "confirm",
                        "confirmation_id": "tool-claimed",
                        "confirmed": True,
                    }
                )

            claim_for_conversation.assert_called_once_with(
                conversation=consumer.conversation,
                confirmation_id="tool-claimed",
            )
            execute_chat_tool.assert_not_called()
            mock_send_json.assert_awaited_once_with(
                {
                    "type": "error",
                    "message": "Pending confirmation is no longer available.",
                    "code": "confirmation_unavailable",
                }
            )

        asyncio.run(run())

    def test_receive_json_rejects_in_memory_durable_pending_after_claim(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.resume.durable-reject"
        consumer.conversation = SimpleNamespace(pk=1)
        pending = {
            "id": "tool-reject",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
            "durable": True,
        }
        consumer._pending_confirmation = pending
        calls: list[str] = []

        def claim_pending(**_kwargs: object) -> object:
            calls.append("claim")
            return object()

        async def resolve_pending(**_kwargs: object) -> None:
            calls.append("resolve")

        async def run() -> None:
            with (
                patch.object(consumer, "send_json", new_callable=AsyncMock),
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.claim_for_conversation",
                    side_effect=claim_pending,
                ) as claim_for_conversation,
                patch.object(
                    consumer,
                    "_resolve_pending_confirmation",
                    new_callable=AsyncMock,
                    side_effect=resolve_pending,
                ) as resolve,
            ):
                await consumer.receive_json(
                    {
                        "type": "confirm",
                        "confirmation_id": "tool-reject",
                        "confirmed": False,
                    }
                )

            claim_for_conversation.assert_called_once_with(
                conversation=consumer.conversation,
                confirmation_id="tool-reject",
            )
            resolve.assert_awaited_once_with(
                pending=pending,
                confirmed=False,
                cancellation_reason="user_rejected",
            )
            assert calls == ["claim", "resolve"]

        asyncio.run(run())

    def test_receive_json_rejects_in_memory_durable_rejection_when_claim_missing(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.resume.durable-reject-missing"
        consumer.conversation = SimpleNamespace(pk=1)
        consumer._pending_confirmation = {
            "id": "tool-reject-missing",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
            "durable": True,
        }

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.claim_for_conversation",
                    return_value=None,
                ) as claim_for_conversation,
                patch.object(
                    consumer,
                    "_resolve_pending_confirmation",
                    new_callable=AsyncMock,
                ) as resolve,
            ):
                await consumer.receive_json(
                    {
                        "type": "confirm",
                        "confirmation_id": "tool-reject-missing",
                        "confirmed": False,
                    }
                )

            claim_for_conversation.assert_called_once_with(
                conversation=consumer.conversation,
                confirmation_id="tool-reject-missing",
            )
            resolve.assert_not_awaited()
            mock_send_json.assert_awaited_once_with(
                {
                    "type": "error",
                    "message": "Pending confirmation is no longer available.",
                    "code": "confirmation_unavailable",
                }
            )

        asyncio.run(run())

    def test_receive_json_confirm_keeps_non_durable_in_memory_fallback(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.resume.non-durable"
        consumer.conversation = SimpleNamespace(pk=1)
        consumer._pending_confirmation = {
            "id": "tool-memory",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
            "durable": False,
        }

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.claim_for_conversation",
                ) as claim_for_conversation,
                patch(
                    "general_manager.chat.consumer.execute_confirmed_chat_mutation",
                    return_value={"status": "executed"},
                ) as execute_chat_tool,
            ):
                await consumer.receive_json(
                    {
                        "type": "confirm",
                        "confirmation_id": "tool-memory",
                        "confirmed": True,
                    }
                )

            claim_for_conversation.assert_not_called()
            execute_chat_tool.assert_called_once()
            assert mock_send_json.await_args_list[0].args[0] == {
                "type": "tool_result",
                "id": "tool-memory",
                "name": "mutate",
                "result": {"status": "executed"},
            }

        asyncio.run(run())

    def test_receive_json_confirm_errors_use_public_message(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.resume.error"
        consumer._pending_confirmation = {
            "id": "tool-err",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
        }
        original_error = RuntimeError("secret confirm detail")

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.execute_confirmed_chat_mutation",
                    side_effect=original_error,
                ),
                patch("general_manager.chat.consumer.emit_chat_error") as chat_error,
            ):
                await consumer.receive_json(
                    {
                        "type": "confirm",
                        "confirmation_id": "tool-err",
                        "confirmed": True,
                    }
                )

            error_event = mock_send_json.await_args_list[-1].args[0]
            assert error_event == {
                "type": "error",
                "message": "Chat request failed.",
                "code": "chat_error",
            }
            assert "secret confirm detail" not in str(error_event)
            chat_error.assert_called_once()
            assert chat_error.call_args.kwargs["error"] is original_error

        asyncio.run(run())

    def test_receive_json_confirm_durable_lookup_errors_use_public_message(
        self,
    ) -> None:
        consumer = ChatConsumer()
        user = AnonymousUser()
        consumer.scope = {
            "user": user,
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.confirm.lookup-error"
        consumer.conversation = SimpleNamespace(pk=1)
        consumer._pending_confirmation = None
        original_error = RuntimeError("secret db detail")

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.claim_for_conversation",
                    side_effect=original_error,
                ) as claim_pending,
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.active_for_conversation",
                    side_effect=original_error,
                ),
                patch("general_manager.chat.consumer.emit_chat_error") as chat_error,
            ):
                await consumer.receive_json(
                    {"type": "confirm", "confirmation_id": "tool-1", "confirmed": True}
                )

            mock_send_json.assert_awaited_once_with(
                {
                    "type": "error",
                    "message": "Chat request failed.",
                    "code": "chat_error",
                }
            )
            error_event = mock_send_json.await_args.args[0]
            assert "secret db detail" not in str(error_event)
            chat_error.assert_called_once()
            assert chat_error.call_args.kwargs["error"] is original_error
            claim_pending.assert_called_once_with(
                conversation=consumer.conversation,
                confirmation_id="tool-1",
            )

        asyncio.run(run())

    def test_receive_json_confirm_durable_lookup_miss_returns_bad_event(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.confirm.lookup-miss"
        consumer.conversation = SimpleNamespace(pk=1)
        consumer._pending_confirmation = None

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.claim_for_conversation",
                    return_value=None,
                ) as claim_for_conversation,
                patch(
                    "general_manager.chat.consumer.execute_confirmed_chat_mutation",
                ) as execute_chat_tool,
                patch.object(
                    consumer,
                    "_resolve_pending_confirmation",
                    new_callable=AsyncMock,
                ) as resolve,
            ):
                await consumer.receive_json(
                    {"type": "confirm", "confirmation_id": "missing", "confirmed": True}
                )

            claim_for_conversation.assert_called_once_with(
                conversation=consumer.conversation,
                confirmation_id="missing",
            )
            execute_chat_tool.assert_not_called()
            resolve.assert_not_awaited()
            mock_send_json.assert_awaited_once_with(
                {"type": "error", "message": "Unknown chat event.", "code": "bad_event"}
            )

        asyncio.run(run())

    def test_receive_json_confirm_claims_durable_pending_before_execution(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.confirm.claim"
        consumer.conversation = SimpleNamespace(pk=1)
        consumer._pending_confirmation = None
        db_pending = SimpleNamespace(
            confirmation_id="tool-db",
            mutation_name="createPart",
            payload={"input": {"name": "Bolt"}},
            expires_at=timezone.now() + timedelta(seconds=30),
        )

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch.object(
                    consumer,
                    "_load_history",
                    new_callable=AsyncMock,
                    return_value=[],
                ),
                patch(
                    "general_manager.chat.consumer.build_system_prompt",
                    return_value="system prompt text",
                ),
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.claim_for_conversation",
                    return_value=db_pending,
                ) as claim_pending,
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.active_for_conversation",
                    return_value=db_pending,
                ),
                patch(
                    "general_manager.chat.consumer.execute_confirmed_chat_mutation",
                    return_value={"status": "executed"},
                ),
            ):
                await consumer.receive_json(
                    {"type": "confirm", "confirmation_id": "tool-db", "confirmed": True}
                )

            claim_pending.assert_called_once_with(
                conversation=consumer.conversation,
                confirmation_id="tool-db",
            )
            assert mock_send_json.await_args_list[0].args[0] == {
                "type": "tool_result",
                "id": "tool-db",
                "name": "mutate",
                "result": {"status": "executed"},
            }

        asyncio.run(run())

    def test_receive_json_confirm_rejects_pending_mutation_and_resumes_with_cancellation(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.resume.cancel"
        consumer._pending_confirmation = {
            "id": "tool-10",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
        }

        async def run() -> None:
            with patch.object(
                consumer, "send_json", new_callable=AsyncMock
            ) as mock_send_json:
                await consumer.receive_json(
                    {
                        "type": "confirm",
                        "confirmation_id": "tool-10",
                        "confirmed": False,
                    }
                )
                assert mock_send_json.await_args_list[0].args[0] == {
                    "type": "tool_result",
                    "id": "tool-10",
                    "name": "mutate",
                    "result": {"status": "cancelled", "reason": "user_rejected"},
                }
                assert mock_send_json.await_args_list[1].args[0]["type"] == "text_chunk"
                assert (
                    "user_rejected"
                    in mock_send_json.await_args_list[1].args[0]["content"]
                )
                assert consumer._pending_confirmation is None
                assert consumer._confirmation_timeout_task is None

        asyncio.run(run())

    def test_load_history_prefers_database_messages_over_stale_cache(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer._history_cache = [{"role": "assistant", "content": "stale-cache"}]
        consumer.conversation = SimpleNamespace(pk=1)

        async def run() -> None:
            with patch(
                "general_manager.chat.models.get_conversation_messages",
                return_value=[SimpleNamespace(role="user", content="from-db")],
            ):
                history = await consumer._load_history()

            assert history == [{"role": "user", "content": "from-db"}]
            assert consumer._history_cache == [{"role": "user", "content": "from-db"}]

        asyncio.run(run())

    def test_pending_confirmation_times_out_and_auto_cancels(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.provider = _ConfirmResumeProvider()
        consumer.channel_name = "chat.timeout"

        async def run() -> None:
            with (
                patch.object(
                    consumer, "send_json", new_callable=AsyncMock
                ) as mock_send_json,
                patch(
                    "general_manager.chat.consumer.execute_chat_tool",
                    return_value={
                        "status": "confirmation_required",
                        "mutation": "createPart",
                        "input": {"name": "Bolt"},
                    },
                ),
                patch(
                    "general_manager.chat.consumer.get_chat_settings",
                    return_value={
                        "confirm_timeout_seconds": 0.01,
                        "max_retries_per_message": 8,
                    },
                ),
            ):
                await consumer._handle_tool_call(
                    ToolCallEvent(
                        id="tool-timeout",
                        name="mutate",
                        args={"mutation": "createPart", "input": {"name": "Bolt"}},
                    ),
                    [SimpleNamespace(role="system", content="system prompt text")],
                    [],
                    tool_retries=0,
                )

                await asyncio.sleep(0.05)

                assert mock_send_json.await_args_list[1].args[0] == {
                    "type": "confirm_mutation",
                    "id": "tool-timeout",
                    "mutation": "createPart",
                    "input": {"name": "Bolt"},
                }
                assert mock_send_json.await_args_list[2].args[0] == {
                    "type": "tool_result",
                    "id": "tool-timeout",
                    "name": "mutate",
                    "result": {
                        "status": "cancelled",
                        "reason": "confirmation_timed_out",
                    },
                }
                assert mock_send_json.await_args_list[3].args[0]["type"] == "text_chunk"
                assert (
                    "confirmation_timed_out"
                    in mock_send_json.await_args_list[3].args[0]["content"]
                )
                assert consumer._pending_confirmation is None
                assert consumer._confirmation_timeout_task is None

        asyncio.run(run())

    def test_durable_pending_confirmation_timeout_claims_before_cancellation(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.conversation = SimpleNamespace(pk=1)
        pending = {
            "id": "tool-timeout-durable",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
            "durable": True,
        }
        consumer._pending_confirmation = pending
        calls: list[str] = []

        def claim_pending(**_kwargs: object) -> object:
            calls.append("claim")
            return object()

        async def resolve_pending(**_kwargs: object) -> None:
            calls.append("resolve")

        async def run() -> None:
            consumer._confirmation_waiter = asyncio.get_running_loop().create_future()
            with (
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.claim_for_conversation",
                    side_effect=claim_pending,
                ) as claim_for_conversation,
                patch.object(
                    consumer,
                    "_resolve_pending_confirmation",
                    new_callable=AsyncMock,
                    side_effect=resolve_pending,
                ) as resolve,
            ):
                await consumer._await_confirmation_timeout(
                    confirmation_id="tool-timeout-durable",
                    timeout_seconds=0,
                )

            claim_for_conversation.assert_called_once_with(
                conversation=consumer.conversation,
                confirmation_id="tool-timeout-durable",
                allow_expired=True,
            )
            resolve.assert_awaited_once_with(
                pending=pending,
                confirmed=False,
                cancellation_reason="confirmation_timed_out",
            )
            assert calls == ["claim", "resolve"]

        asyncio.run(run())

    def test_durable_pending_confirmation_timeout_skips_cancel_when_claim_missing(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer.conversation = SimpleNamespace(pk=1)
        pending = {
            "id": "tool-timeout-claimed",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() + timedelta(seconds=30),
            "durable": True,
        }
        consumer._pending_confirmation = pending
        order: list[tuple[str, object | None]] = []

        async def cancel_timeout() -> None:
            order.append(("cancel", consumer._pending_confirmation))
            consumer._confirmation_waiter = None
            consumer._confirmation_timeout_task = None

        async def send_json(payload: object) -> None:
            order.append(("send", consumer._pending_confirmation))
            assert payload == {
                "type": "error",
                "message": "Pending confirmation is no longer available.",
                "code": "confirmation_unavailable",
            }

        async def run() -> None:
            consumer._confirmation_waiter = asyncio.get_running_loop().create_future()
            with (
                patch(
                    "general_manager.chat.models.ChatPendingConfirmation.claim_for_conversation",
                    return_value=None,
                ) as claim_for_conversation,
                patch.object(
                    consumer,
                    "_resolve_pending_confirmation",
                    new_callable=AsyncMock,
                ) as resolve,
                patch.object(
                    consumer,
                    "_cancel_confirmation_timeout",
                    new_callable=AsyncMock,
                    side_effect=cancel_timeout,
                ) as cancel,
                patch.object(
                    consumer,
                    "send_json",
                    new_callable=AsyncMock,
                    side_effect=send_json,
                ) as send,
            ):
                await consumer._await_confirmation_timeout(
                    confirmation_id="tool-timeout-claimed",
                    timeout_seconds=0,
                )

            claim_for_conversation.assert_called_once_with(
                conversation=consumer.conversation,
                confirmation_id="tool-timeout-claimed",
                allow_expired=True,
            )
            resolve.assert_not_awaited()
            cancel.assert_awaited_once()
            send.assert_awaited_once()
            assert order == [("cancel", pending), ("send", pending)]
            assert consumer._pending_confirmation is None
            assert consumer._confirmation_waiter is None

        asyncio.run(run())

    def test_confirmation_request_with_expired_pending_forces_timeout_cancel(
        self,
    ) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"
        consumer._pending_confirmation = {
            "id": "tool-expired",
            "mutation": "createPart",
            "input": {"name": "Bolt"},
            "messages": [SimpleNamespace(role="system", content="system prompt text")],
            "history": [],
            "expires_at": timezone.now() - timedelta(seconds=1),
        }

        async def run() -> None:
            with patch.object(
                consumer, "_resolve_pending_confirmation", new_callable=AsyncMock
            ) as resolve:
                await consumer._handle_confirmation_response(
                    {
                        "type": "confirm",
                        "confirmation_id": "tool-expired",
                        "confirmed": True,
                    }
                )

            resolve.assert_awaited_once()
            assert resolve.await_args.kwargs["confirmed"] is False
            assert (
                resolve.await_args.kwargs["cancellation_reason"]
                == "confirmation_timed_out"
            )

        asyncio.run(run())

    def test_confirmation_request_rejects_unknown_pending_payload(self) -> None:
        consumer = ChatConsumer()
        consumer.scope = {
            "user": AnonymousUser(),
            "session": _Session("existing-key"),
        }
        consumer.session_key = "existing-key"

        async def run() -> None:
            with patch.object(
                consumer, "send_json", new_callable=AsyncMock
            ) as mock_send_json:
                await consumer._handle_confirmation_response(
                    {
                        "type": "confirm",
                        "confirmation_id": "missing",
                        "confirmed": True,
                    }
                )

            mock_send_json.assert_awaited_once_with(
                {"type": "error", "message": "Unknown chat event.", "code": "bad_event"}
            )

        asyncio.run(run())
