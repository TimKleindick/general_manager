from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any, ClassVar
from unittest.mock import ANY, AsyncMock, Mock, call, patch

from asgiref.sync import async_to_sync
from django.http import HttpRequest, JsonResponse
from django.test import RequestFactory, SimpleTestCase

from general_manager.chat.errors import public_chat_error
from general_manager.chat.providers.base import (
    DoneEvent,
    Message,
    TextChunkEvent,
    TokenUsage,
    ToolCallEvent,
)
from general_manager.chat.views import (
    _PreparedMessageRequest,
    _build_messages,
    _check_permission,
    _ensure_session_key,
    _execute_confirmation_request,
    _execute_message_request,
    _iter_prepared_message_events,
    _parse_json_body,
    _prepare_message_request,
    _render_summary_source,
    _run_provider_turn,
    _stream_message_events,
    _summarize_messages_with_provider,
    chat_confirm_view,
    chat_http_view,
    chat_sse_view,
)


EXECUTE_TOOL_EVENT_LOOP_ERROR = "execute_chat_tool ran in the event loop"


def _iter_events_from(events: list[dict[str, Any]]):
    async def _iterator(*_args: object, **_kwargs: object):
        for event in events:
            yield event

    return _iterator


def _unwrap_view(view):  # type: ignore[no-untyped-def]
    while hasattr(view, "__wrapped__"):
        view = view.__wrapped__
    return view


async def _collect_events(
    iterator: AsyncIterator[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [event async for event in iterator]


async def _first_streaming_chunk(response: Any) -> bytes:
    stream = response.streaming_content
    if hasattr(stream, "__aiter__"):
        return await anext(stream)
    return next(iter(stream))


async def _collect_streaming_content(response: Any) -> bytes:
    stream = response.streaming_content
    if hasattr(stream, "__aiter__"):
        return b"".join([chunk async for chunk in stream])
    return b"".join(stream)


def _execute_tool_off_event_loop(result: Any) -> Any:
    def _execute(*_args: object, **_kwargs: object) -> Any:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return result
        raise AssertionError(EXECUTE_TOOL_EVENT_LOOP_ERROR)

    return _execute


class _Session:
    session_key: str | None = None

    def __init__(self) -> None:
        self.saved = False

    def save(self) -> None:
        self.saved = True
        self.session_key = "saved-session"


class _SummaryProvider:
    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        yield TextChunkEvent(content=" brief")
        yield TextChunkEvent(content=" summary ")
        yield DoneEvent(TokenUsage())


class _NeverCompletingSummaryProvider:
    provider_config: ClassVar[dict[str, float]] = {"timeout_seconds": 0.03}

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        while True:
            await asyncio.sleep(0.001)
            yield TextChunkEvent(content="still streaming")


class _UsageSummaryProvider:
    provider_config: ClassVar[dict[str, float]] = {"timeout_seconds": 1}

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        yield TextChunkEvent(content="summary")
        yield DoneEvent(usage=TokenUsage(input_tokens=3, output_tokens=5))


class _DoneThenWaitSummaryProvider:
    closed = False
    provider_config: ClassVar[dict[str, float]] = {"timeout_seconds": 0.02}

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        try:
            yield DoneEvent(usage=TokenUsage())
            await asyncio.sleep(10)
        finally:
            self.closed = True


class _MutateSuccessProvider:
    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        self.calls += 1
        if self.calls == 1:
            yield ToolCallEvent(
                id="mutate-1",
                name="mutate",
                args={"mutation": "updatePart", "input": {"id": "1"}},
            )
            yield DoneEvent(TokenUsage())
            return
        yield TextChunkEvent(content="updated")
        yield DoneEvent(usage=TokenUsage(input_tokens=2, output_tokens=3))


class _RepeatedMutationProvider:
    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        self.calls += 1
        yield ToolCallEvent(
            id=f"mutate-{self.calls}",
            name="mutate",
            args={"mutation": "updatePart", "input": {"id": str(self.calls)}},
        )
        yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))


class _QueryLoopProvider:
    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        yield ToolCallEvent(
            id="query-1",
            name="query",
            args={"manager": "Part", "fields": ["name"]},
        )
        yield DoneEvent(TokenUsage())


class _ToolThenSynthesisProvider:
    def __init__(self) -> None:
        self.tools: list[list[Any]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages
        self.tools.append(list(tools))
        if len(self.tools) == 1:
            yield ToolCallEvent(
                id="query-1",
                name="query",
                args={"manager": "Part", "fields": ["name"]},
            )
            yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))
            return
        yield TextChunkEvent(content="The part is Bolt.")
        yield DoneEvent(usage=TokenUsage(input_tokens=2, output_tokens=3))


class _TwoQueryRoundProvider:
    def __init__(self) -> None:
        self.calls: list[list[Message]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del tools
        self.calls.append(list(messages))
        if len(self.calls) == 1:
            yield ToolCallEvent(
                id="query-1",
                name="query",
                args={"manager": "Part", "fields": ["name"]},
            )
            yield DoneEvent(TokenUsage())
            return
        if len(self.calls) == 2:
            yield ToolCallEvent(
                id="search-2",
                name="search_managers",
                args={"query": "parts", "limit": 2},
            )
            yield DoneEvent(TokenUsage())
            return
        yield TextChunkEvent(content="Both calls completed.")
        yield DoneEvent(usage=TokenUsage(input_tokens=2, output_tokens=3))


class _TwoCallsInOneCompletionProvider:
    def __init__(self) -> None:
        self.calls: list[list[Message]] = []

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del tools
        self.calls.append(list(messages))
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


class _EmptyThenTextProvider:
    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del tools
        self.calls += 1
        if self.calls == 1:
            yield DoneEvent(usage=TokenUsage(input_tokens=1, output_tokens=1))
            return
        assert messages[-1].role == "system"
        yield TextChunkEvent(content="Recovered from tool output.")
        yield DoneEvent(usage=TokenUsage(input_tokens=2, output_tokens=2))


class _NoEventProvider:
    async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
        del messages, tools
        if False:
            yield TextChunkEvent(content="never")


class ChatViewHelperTests(SimpleTestCase):
    def test_public_timeout_mapping_preserves_an_explicit_public_reason(self) -> None:
        """Timeout fallback must not override a stable error reason supplied upstream."""

        class _PlannedTimeout(TimeoutError):
            public_reason = "provider_failed"

        assert public_chat_error(_PlannedTimeout()).as_event() == {
            "type": "error",
            "message": "The provider could not complete the request.",
            "code": "provider_failed",
        }

    def setUp(self) -> None:
        self.factory = RequestFactory()

    def test_ensure_session_key_saves_unsaved_session(self) -> None:
        session = _Session()
        request = SimpleNamespace(session=session)

        assert _ensure_session_key(request) == "saved-session"
        assert session.saved is True

    def test_render_summary_source_includes_tool_name(self) -> None:
        messages = [
            SimpleNamespace(role="user", tool_name="", content="List parts"),
            SimpleNamespace(role="tool", tool_name="query", content="[]"),
        ]

        assert _render_summary_source(messages) == "user: List parts\ntool:query: []"

    def test_summarize_messages_collects_text_chunks(self) -> None:
        summary = async_to_sync(_summarize_messages_with_provider)(
            _SummaryProvider(),
            [SimpleNamespace(role="user", tool_name="", content="hello")],
        )

        assert summary == "brief summary"

    def test_summary_deadline_bounds_continuous_chunks(self) -> None:
        with self.assertRaises(asyncio.TimeoutError):
            async_to_sync(_summarize_messages_with_provider)(
                _NeverCompletingSummaryProvider(),
                [SimpleNamespace(role="user", tool_name="", content="hello")],
            )

    def test_summary_accounts_reported_usage_without_counting_a_request(self) -> None:
        with patch("general_manager.chat.context.enforce_chat_rate_limit") as limit:
            summary = async_to_sync(_summarize_messages_with_provider)(
                _UsageSummaryProvider(),
                [SimpleNamespace(role="user", tool_name="", content="hello")],
                scope={"user": None},
            )

        assert summary == "summary"
        limit.assert_has_calls(
            [
                call({"user": None}, count_request=False),
                call(
                    {"user": None},
                    input_tokens=3,
                    output_tokens=5,
                    count_request=False,
                ),
            ]
        )

    def test_summary_rejects_a_stream_that_does_not_end_after_done(self) -> None:
        provider = _DoneThenWaitSummaryProvider()

        with self.assertRaises(asyncio.TimeoutError):
            async_to_sync(_summarize_messages_with_provider)(
                provider,
                [SimpleNamespace(role="user", tool_name="", content="hello")],
            )
        assert provider.closed is True

    def test_build_messages_updates_empty_summary_when_history_is_long(self) -> None:
        conversation = SimpleNamespace(summary_text="")
        old_message = SimpleNamespace(role="user", content="old", tool_name="")
        recent_message = SimpleNamespace(
            role="assistant", content="recent", tool_name=""
        )

        with (
            patch(
                "general_manager.chat.context.get_chat_settings",
                return_value={"summarize_after": 1, "max_recent_messages": 1},
            ),
            patch(
                "general_manager.chat.context.get_conversation_messages",
                return_value=[old_message, recent_message],
            ),
            patch(
                "general_manager.chat.views._summarize_messages_with_provider",
                new=AsyncMock(return_value="summary"),
            ),
            patch("general_manager.chat.context.update_conversation_summary") as update,
            patch(
                "general_manager.chat.context.build_conversation_context",
                return_value=[recent_message],
            ),
            patch(
                "general_manager.chat.context.build_system_prompt",
                return_value="system",
            ),
        ):
            messages = async_to_sync(_build_messages)(conversation, object())

        update.assert_called_once_with(
            conversation, summary_text="summary", summarized_through=old_message
        )
        assert [message.role for message in messages] == ["system", "assistant"]

    def test_build_messages_planned_mode_reuses_summary_without_provider_call(
        self,
    ) -> None:
        """Removing the admission guard would spend an unbudgeted provider round."""
        conversation = SimpleNamespace(summary_text="stored summary")
        old_message = SimpleNamespace(role="user", content="old", tool_name="")
        recent_message = SimpleNamespace(
            role="assistant", content="recent", tool_name=""
        )
        summary_message = SimpleNamespace(
            role="system", content="stored summary", tool_name=""
        )

        with (
            patch(
                "general_manager.chat.context.get_chat_settings",
                return_value={"summarize_after": 1, "max_recent_messages": 1},
            ),
            patch(
                "general_manager.chat.context.get_conversation_messages",
                return_value=[old_message, recent_message],
            ),
            patch(
                "general_manager.chat.views._summarize_messages_with_provider",
                new=AsyncMock(),
            ) as summarize,
            patch(
                "general_manager.chat.context.build_conversation_context",
                return_value=[summary_message, recent_message],
            ),
            patch(
                "general_manager.chat.context.build_system_prompt",
                return_value="system",
            ),
        ):
            messages = async_to_sync(_build_messages)(
                conversation, object(), allow_summarization=False
            )

        summarize.assert_not_awaited()
        assert [message.content for message in messages] == [
            "system",
            "stored summary",
            "recent",
        ]

    def test_build_messages_planned_mode_suppresses_empty_summary_provider_call(
        self,
    ) -> None:
        """Dropping the flag would add an unbudgeted legacy-provider call."""
        conversation = SimpleNamespace(summary_text="")
        old_message = SimpleNamespace(role="user", content="old", tool_name="")
        recent_message = SimpleNamespace(
            role="assistant", content="recent", tool_name=""
        )

        with (
            patch(
                "general_manager.chat.context.get_chat_settings",
                return_value={"summarize_after": 1, "max_recent_messages": 1},
            ),
            patch(
                "general_manager.chat.context.get_conversation_messages",
                return_value=[old_message, recent_message],
            ),
            patch(
                "general_manager.chat.views._summarize_messages_with_provider",
                new=AsyncMock(),
            ) as summarize,
            patch(
                "general_manager.chat.context.build_conversation_context",
                return_value=[recent_message],
            ),
            patch(
                "general_manager.chat.context.build_system_prompt",
                return_value="system",
            ),
        ):
            async_to_sync(_build_messages)(
                conversation, object(), allow_summarization=False
            )

        summarize.assert_not_awaited()

    def test_parse_json_body_returns_empty_for_empty_and_non_object_body(self) -> None:
        empty = HttpRequest()
        empty._body = b""
        array = HttpRequest()
        array._body = b'["not", "an", "object"]'

        assert _parse_json_body(empty) == {}
        assert _parse_json_body(array) == {}

    def test_check_permission_denies_when_configured_callback_returns_false(
        self,
    ) -> None:
        request = self.factory.post(
            "/chat/", data=b"{}", content_type="application/json"
        )
        request.user = SimpleNamespace(is_authenticated=True)

        with patch(
            "general_manager.chat.views.get_chat_permission",
            return_value=lambda *_args: False,
        ):
            response = _check_permission(request)

        assert response is not None
        assert response.status_code == 403
        assert json.loads(response.content) == {"detail": "Forbidden"}

    def test_run_provider_turn_emits_mutation_execution_for_mutate_tool_result(
        self,
    ) -> None:
        provider = _MutateSuccessProvider()

        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 8,
                    "recover_missing_tool_calls": False,
                },
            ),
            patch("general_manager.chat.views.get_tool_definitions", return_value=[]),
            patch(
                "general_manager.chat.views.execute_chat_tool",
                return_value={"status": "ok"},
            ),
            patch("general_manager.chat.views.append_chat_message"),
            patch("general_manager.chat.views.enforce_chat_rate_limit"),
            patch("general_manager.chat.views.emit_chat_tool_called"),
            patch("general_manager.chat.views.emit_chat_mutation_executed") as mutation,
        ):
            events = async_to_sync(_run_provider_turn)(
                scope={"user": "actor"},
                conversation=object(),
                provider=provider,
                messages=[Message(role="user", content="Update part")],
                transport="sse",
            )

        mutation.assert_called_once()
        assert events[0]["type"] == "tool_call"
        assert events[1] == {
            "type": "tool_result",
            "id": "mutate-1",
            "name": "mutate",
            "result": {"status": "ok"},
        }
        assert events[-1]["type"] == "done"

    def test_run_provider_turn_stops_repeated_mutations_before_the_second_write(
        self,
    ) -> None:
        provider = _RepeatedMutationProvider()

        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 8,
                    "max_total_rounds_per_message": 4,
                    "max_mutations_per_message": 1,
                    "recover_missing_tool_calls": False,
                },
            ),
            patch("general_manager.chat.views.get_tool_definitions", return_value=[]),
            patch(
                "general_manager.chat.views.execute_chat_tool",
                return_value={"status": "ok"},
            ) as execute_tool,
            patch("general_manager.chat.views.append_chat_message"),
            patch("general_manager.chat.views.enforce_chat_rate_limit"),
            patch("general_manager.chat.views.emit_chat_tool_called"),
            patch("general_manager.chat.views.emit_chat_mutation_executed"),
        ):
            events = async_to_sync(_run_provider_turn)(
                scope={},
                conversation=object(),
                provider=provider,
                messages=[Message(role="user", content="Update parts")],
                transport="sse",
            )

        assert execute_tool.call_count == 1
        assert provider.calls == 2
        assert events[-1] == {
            "type": "error",
            "message": "Chat mutation limit exceeded.",
            "code": "mutation_limit",
        }

    def test_read_cap_reserves_one_tools_disabled_final_synthesis_round(self) -> None:
        provider = _ToolThenSynthesisProvider()

        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 1,
                    "recover_missing_tool_calls": False,
                },
            ),
            patch(
                "general_manager.chat.views.get_tool_definitions",
                return_value=[
                    {
                        "name": "query",
                        "description": "Query",
                        "input_schema": {"type": "object"},
                    }
                ],
            ),
            patch(
                "general_manager.chat.views.execute_chat_tool",
                return_value={"rows": [{"name": "Bolt"}]},
            ),
            patch("general_manager.chat.views.append_chat_message"),
            patch("general_manager.chat.views.enforce_chat_rate_limit"),
            patch("general_manager.chat.views.emit_chat_tool_called"),
        ):
            events = async_to_sync(_run_provider_turn)(
                scope={},
                conversation=object(),
                provider=provider,
                messages=[Message(role="user", content="Find parts")],
                transport="sse",
            )

        assert provider.tools[1] == []
        assert events[-1] == {
            "type": "done",
            "usage": {"input_tokens": 3, "output_tokens": 4},
        }

    def test_token_limit_after_a_provider_round_blocks_tool_execution(self) -> None:
        provider = _ToolThenSynthesisProvider()
        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 1,
                    "recover_missing_tool_calls": False,
                },
            ),
            patch("general_manager.chat.views.get_tool_definitions", return_value=[]),
            patch("general_manager.chat.views.execute_chat_tool") as execute_tool,
            patch(
                "general_manager.chat.views.enforce_chat_rate_limit",
                side_effect=[None, {"retry_after_seconds": 60}],
            ) as enforce_limit,
        ):
            events = async_to_sync(_run_provider_turn)(
                scope={},
                conversation=object(),
                provider=provider,
                messages=[Message(role="user", content="Find parts")],
                transport="sse",
            )

        assert len(provider.tools) == 1
        assert enforce_limit.call_args_list == [
            call({}, count_request=False),
            call({}, input_tokens=1, output_tokens=1, count_request=False),
        ]
        execute_tool.assert_not_called()
        assert events == [
            {
                "type": "error",
                "message": "Chat rate limit exceeded. Try again later.",
                "code": "rate_limited",
                "retry_after_seconds": 60,
            }
        ]

    def test_run_provider_turn_executes_tool_off_event_loop(self) -> None:
        provider = _MutateSuccessProvider()

        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 8,
                    "recover_missing_tool_calls": False,
                },
            ),
            patch("general_manager.chat.views.get_tool_definitions", return_value=[]),
            patch(
                "general_manager.chat.views.execute_chat_tool",
                side_effect=_execute_tool_off_event_loop({"status": "ok"}),
            ),
            patch("general_manager.chat.views.append_chat_message"),
            patch("general_manager.chat.views.enforce_chat_rate_limit"),
            patch("general_manager.chat.views.emit_chat_tool_called"),
            patch("general_manager.chat.views.emit_chat_mutation_executed"),
        ):
            events = async_to_sync(_run_provider_turn)(
                scope={"user": "actor"},
                conversation=object(),
                provider=provider,
                messages=[Message(role="user", content="Update part")],
                transport="sse",
            )

        assert events[1]["type"] == "tool_result"
        assert events[-1]["type"] == "done"

    def test_run_provider_turn_stops_at_tool_retry_limit(self) -> None:
        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 1,
                    "recover_missing_tool_calls": False,
                },
            ),
            patch("general_manager.chat.views.get_tool_definitions", return_value=[]),
            patch(
                "general_manager.chat.views.execute_chat_tool",
                return_value={"status": "ok"},
            ),
            patch("general_manager.chat.views.append_chat_message"),
            patch("general_manager.chat.views.emit_chat_tool_called"),
        ):
            events = async_to_sync(_run_provider_turn)(
                scope={},
                conversation=object(),
                provider=_QueryLoopProvider(),
                messages=[Message(role="user", content="List parts")],
                transport="sse",
            )

        assert events[-1] == {
            "type": "error",
            "message": "Chat tool retry limit exceeded.",
            "code": "tool_retry_limit",
        }

    def test_run_provider_turn_keeps_prior_structured_tool_exchange_for_later_call(
        self,
    ) -> None:
        provider = _TwoQueryRoundProvider()

        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 8,
                    "recover_missing_tool_calls": False,
                },
            ),
            patch("general_manager.chat.views.get_tool_definitions", return_value=[]),
            patch(
                "general_manager.chat.views.execute_chat_tool",
                side_effect=[
                    {"status": "success", "rows": [{"name": "A"}]},
                    {"status": "success", "matches": ["PartManager"]},
                ],
            ),
            patch("general_manager.chat.views.append_chat_message"),
            patch("general_manager.chat.views.enforce_chat_rate_limit"),
            patch("general_manager.chat.views.emit_chat_tool_called"),
        ):
            events = async_to_sync(_run_provider_turn)(
                scope={},
                conversation=object(),
                provider=provider,
                messages=[Message(role="user", content="Find parts")],
                transport="sse",
            )

        history = provider.calls[2]
        assert history[-4] == Message(
            role="assistant",
            content="",
            tool_calls=(
                ToolCallEvent(
                    id="query-1",
                    name="query",
                    args={"manager": "Part", "fields": ["name"]},
                ),
            ),
        )
        assert history[-3] == Message(
            role="tool",
            content='{"rows": [{"name": "A"}], "status": "success"}',
            tool_call_id="query-1",
            tool_name="query",
            tool_result={"status": "success", "rows": [{"name": "A"}]},
        )
        assert history[-2] == Message(
            role="assistant",
            content="",
            tool_calls=(
                ToolCallEvent(
                    id="search-2",
                    name="search_managers",
                    args={"query": "parts", "limit": 2},
                ),
            ),
        )
        assert history[-1] == Message(
            role="tool",
            content='{"matches": ["PartManager"], "status": "success"}',
            tool_call_id="search-2",
            tool_name="search_managers",
            tool_result={"status": "success", "matches": ["PartManager"]},
        )
        assert [event["id"] for event in events if event["type"] == "tool_result"] == [
            "query-1",
            "search-2",
        ]

    def test_run_provider_turn_retains_every_call_from_one_completion(self) -> None:
        provider = _TwoCallsInOneCompletionProvider()

        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 8,
                    "recover_missing_tool_calls": False,
                },
            ),
            patch("general_manager.chat.views.get_tool_definitions", return_value=[]),
            patch(
                "general_manager.chat.views.execute_chat_tool",
                side_effect=[
                    {"status": "success", "rows": [{"name": "A"}]},
                    {"status": "success", "matches": ["PartManager"]},
                ],
            ) as execute_tool,
            patch("general_manager.chat.views.append_chat_message"),
            patch("general_manager.chat.views.enforce_chat_rate_limit"),
            patch("general_manager.chat.views.emit_chat_tool_called"),
        ):
            events = async_to_sync(_run_provider_turn)(
                scope={},
                conversation=object(),
                provider=provider,
                messages=[Message(role="user", content="Find parts")],
                transport="sse",
            )

        assert execute_tool.call_count == 2
        assert provider.calls[1][-3] == Message(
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
        assert provider.calls[1][-2].tool_call_id == "query-1"
        assert provider.calls[1][-2].tool_result == {
            "status": "success",
            "rows": [{"name": "A"}],
        }
        assert provider.calls[1][-1].tool_call_id == "search-2"
        assert provider.calls[1][-1].tool_result == {
            "status": "success",
            "matches": ["PartManager"],
        }
        assert [event["id"] for event in events if event["type"] == "tool_result"] == [
            "query-1",
            "search-2",
        ]

    def test_run_provider_turn_rejects_mutation_batches_before_any_action(self) -> None:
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

        for batch in batches:
            with self.subTest(batch=[event.id for event in batch]):
                with (
                    patch(
                        "general_manager.chat.views.get_chat_settings",
                        return_value={
                            "max_retries_per_message": 8,
                            "recover_missing_tool_calls": False,
                        },
                    ),
                    patch(
                        "general_manager.chat.views.get_tool_definitions",
                        return_value=[],
                    ),
                    patch(
                        "general_manager.chat.views.execute_chat_tool"
                    ) as execute_tool,
                    patch(
                        "general_manager.chat.views.create_pending_confirmation"
                    ) as create_pending,
                    patch("general_manager.chat.views.enforce_chat_rate_limit"),
                ):
                    events = async_to_sync(_run_provider_turn)(
                        scope={},
                        conversation=object(),
                        provider=_MutationBatchProvider(batch),
                        messages=[Message(role="user", content="Update parts")],
                        transport="sse",
                    )

                assert events == [
                    {
                        "type": "error",
                        "message": "Request mutations one at a time.",
                        "code": "mutation_batch_unsupported",
                    }
                ]
                execute_tool.assert_not_called()
                create_pending.assert_not_called()

    def test_run_provider_turn_rejects_batch_exceeding_retry_budget_before_actions(
        self,
    ) -> None:
        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 1,
                    "recover_missing_tool_calls": False,
                },
            ),
            patch("general_manager.chat.views.get_tool_definitions", return_value=[]),
            patch("general_manager.chat.views.execute_chat_tool") as execute_tool,
            patch("general_manager.chat.views.enforce_chat_rate_limit") as rate_limit,
        ):
            events = async_to_sync(_run_provider_turn)(
                scope={},
                conversation=object(),
                provider=_TwoCallsInOneCompletionProvider(),
                messages=[Message(role="user", content="Find parts")],
                transport="sse",
            )

        assert events == [
            {
                "type": "error",
                "message": "Chat tool retry limit exceeded.",
                "code": "tool_retry_limit",
            }
        ]
        execute_tool.assert_not_called()
        rate_limit.assert_has_calls(
            [
                call({}, count_request=False),
                call({}, input_tokens=1, output_tokens=1, count_request=False),
            ]
        )

    def test_run_provider_turn_recovers_empty_response_after_tool_result(self) -> None:
        provider = _EmptyThenTextProvider()
        messages = [
            Message(role="user", content="List parts"),
            Message(role="assistant", content="Called tool query."),
            Message(role="tool", content='{"rows": []}'),
        ]

        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 8,
                    "recover_missing_tool_calls": True,
                },
            ),
            patch("general_manager.chat.views.get_tool_definitions", return_value=[]),
            patch("general_manager.chat.views.append_chat_message"),
            patch("general_manager.chat.views.enforce_chat_rate_limit"),
        ):
            events = async_to_sync(_run_provider_turn)(
                scope={},
                conversation=object(),
                provider=provider,
                messages=messages,
                transport="sse",
            )

        assert provider.calls == 2
        assert events[0] == {
            "type": "text_chunk",
            "content": "Recovered from tool output.",
        }
        assert events[-1]["type"] == "done"

    def test_run_provider_turn_rejects_missing_completion_when_provider_yields_no_events(
        self,
    ) -> None:
        with (
            patch(
                "general_manager.chat.views.get_chat_settings",
                return_value={
                    "max_retries_per_message": 8,
                    "recover_missing_tool_calls": False,
                },
            ),
            patch("general_manager.chat.views.get_tool_definitions", return_value=[]),
        ):
            with self.assertRaisesRegex(ValueError, "stream_without_completion"):
                async_to_sync(_run_provider_turn)(
                    scope={},
                    conversation=object(),
                    provider=_NoEventProvider(),
                    messages=[Message(role="user", content="hello")],
                    transport="http",
                )

    def test_execute_message_request_returns_empty_events_without_provider(
        self,
    ) -> None:
        request = self.factory.post(
            "/chat/", data=b"{}", content_type="application/json"
        )
        conversation = object()

        with patch(
            "general_manager.chat.views._prepare_message_request",
            new=AsyncMock(
                return_value=_PreparedMessageRequest(
                    conversation=conversation,
                    scope={},
                    provider=None,
                    messages=None,
                    early_events=None,
                )
            ),
        ):
            returned, events = async_to_sync(_execute_message_request)(
                request,
                transport="http",
            )

        assert returned is conversation
        assert events == []

    def test_default_http_read_always_uses_planned_preparation(
        self,
    ) -> None:
        """The old disabled flag cannot bypass the Planned read boundary."""
        request = self.factory.post(
            "/chat/", data=b"{}", content_type="application/json"
        )
        conversation = object()
        planned_events = [
            {"type": "text_chunk", "content": "planned answer"},
            {"type": "done", "usage": {"input_tokens": 1, "output_tokens": 2}},
        ]
        with (
            patch(
                "general_manager.chat.views._prepare_message_request",
                new=AsyncMock(
                    return_value=_PreparedMessageRequest(
                        conversation=conversation,
                        scope={},
                        provider=object(),
                        messages=[Message(role="user", content="hello")],
                        early_events=None,
                    )
                ),
            ),
            patch(
                "general_manager.chat.views.get_planned_chat_settings",
                return_value=SimpleNamespace(enabled=False),
            ),
            patch(
                "general_manager.chat.views.prepare_planned_turn",
                new=AsyncMock(return_value=SimpleNamespace(mutation_plan=None)),
            ) as prepare,
            patch(
                "general_manager.chat.views.iter_planned_read_events",
                new=_iter_events_from(planned_events),
            ),
            patch(
                "general_manager.chat.views._planned_catalog_summary", return_value={}
            ),
            patch(
                "general_manager.chat.views._iter_provider_turn_events",
                side_effect=AssertionError("legacy read"),
            ),
        ):
            _conversation, events = async_to_sync(_execute_message_request)(
                request, transport="http"
            )

        assert events == planned_events
        assert "orchestration" not in events[-1]
        prepare.assert_awaited_once()

    def test_execute_message_request_streams_planned_read_events(self) -> None:
        """Replacing the neutral iterator with the legacy loop loses task metadata."""
        request = self.factory.post(
            "/chat/", data=b"{}", content_type="application/json"
        )
        conversation = object()
        planned_turn = SimpleNamespace(mutation_plan=None)

        async def planned_events(*_args: object, **_kwargs: object):
            yield {"type": "tool_call", "task_id": "task_1", "id": "call_1"}
            yield {"type": "tool_result", "task_id": "task_1", "id": "call_1"}
            yield {"type": "text_chunk", "content": "planned synthesis"}
            yield {
                "type": "done",
                "usage": {"input_tokens": 3, "output_tokens": 4},
                "orchestration": {"status": "complete"},
            }

        with (
            patch(
                "general_manager.chat.views._prepare_message_request",
                new=AsyncMock(
                    return_value=_PreparedMessageRequest(
                        conversation=conversation,
                        scope={},
                        provider=object(),
                        messages=[Message(role="user", content="hello")],
                        early_events=None,
                    )
                ),
            ),
            patch(
                "general_manager.chat.views.get_planned_chat_settings",
                return_value=SimpleNamespace(enabled=True),
            ),
            patch(
                "general_manager.chat.views.prepare_planned_turn",
                new=AsyncMock(return_value=planned_turn),
            ),
            patch(
                "general_manager.chat.views.iter_planned_read_events",
                new=planned_events,
            ),
            patch(
                "general_manager.chat.views._run_provider_turn",
                new=AsyncMock(side_effect=AssertionError("legacy loop selected")),
            ),
        ):
            _conversation, events = async_to_sync(_execute_message_request)(
                request, transport="http"
            )

        assert [event["type"] for event in events] == [
            "tool_call",
            "tool_result",
            "text_chunk",
            "done",
        ]
        assert all("task_id" in event for event in events[:2])
        assert (
            "".join(
                event["content"] for event in events if event["type"] == "text_chunk"
            )
            == "planned synthesis"
        )

    def test_planned_http_transport_shares_its_limiter_callback_with_scheduler(
        self,
    ) -> None:
        """Planner usage must reach the HTTP limiter through the scheduler seam."""
        prepared = _PreparedMessageRequest(
            conversation=object(),
            scope={"transport": "http"},
            provider=object(),
            messages=[Message(role="user", content="show parts")],
            early_events=None,
            user_text="show parts",
            planned_settings=SimpleNamespace(enabled=True),
        )
        limiter_calls: list[dict[str, object]] = []
        callback_ids: list[int] = []

        def limiter(_scope: object, **kwargs: object) -> None:
            limiter_calls.append(dict(kwargs))

        async def prepare(*_args: object, **kwargs: object) -> object:
            callbacks = kwargs["callbacks"]
            callback_ids.append(id(callbacks))
            callbacks.enforce_rate_limit(
                prepared.scope,
                input_tokens=3,
                output_tokens=5,
                count_request=False,
            )
            return SimpleNamespace(mutation_plan=None)

        async def planned_events(*_args: object, **kwargs: object):
            callback_ids.append(id(kwargs["callbacks"]))
            yield {"type": "done"}

        with (
            patch("general_manager.chat.views.enforce_chat_rate_limit", new=limiter),
            patch("general_manager.chat.views.prepare_planned_turn", new=prepare),
            patch(
                "general_manager.chat.views.iter_planned_read_events",
                new=planned_events,
            ),
        ):
            events = async_to_sync(_collect_events)(
                _iter_prepared_message_events(prepared, transport="http")
            )

        assert events == [{"type": "done"}]
        assert limiter_calls == [
            {"input_tokens": 3, "output_tokens": 5, "count_request": False}
        ]
        assert callback_ids[0] == callback_ids[1]

    def test_execute_message_request_uses_legacy_events_for_planned_mutation(
        self,
    ) -> None:
        """Sending a mutation plan into the scheduler would bypass confirmation."""
        request = self.factory.post(
            "/chat/", data=b"{}", content_type="application/json"
        )
        conversation = object()
        legacy_events = [
            {"type": "tool_call", "id": "mutation_1", "name": "mutate", "args": {}},
            {
                "type": "confirm_mutation",
                "id": "mutation_1",
                "mutation": "createPart",
                "input": {"name": "Bolt"},
            },
        ]
        with (
            patch(
                "general_manager.chat.views._build_messages",
                new=AsyncMock(
                    return_value=[Message(role="user", content="create a part")]
                ),
            ),
            patch(
                "general_manager.chat.views._prepare_message_request",
                new=AsyncMock(
                    return_value=_PreparedMessageRequest(
                        conversation=conversation,
                        scope={},
                        provider=object(),
                        messages=[Message(role="user", content="create a part")],
                        early_events=None,
                    )
                ),
            ),
            patch(
                "general_manager.chat.views.get_planned_chat_settings",
                return_value=SimpleNamespace(enabled=True),
            ),
            patch(
                "general_manager.chat.views.prepare_planned_turn",
                new=AsyncMock(return_value=SimpleNamespace(mutation_plan=object())),
            ),
            patch(
                "general_manager.chat.views._iter_provider_turn_events",
                new=_iter_events_from(legacy_events),
            ),
            patch(
                "general_manager.chat.views.iter_planned_read_events",
                new=_iter_events_from([]),
            ),
        ):
            _conversation, events = async_to_sync(_execute_message_request)(
                request, transport="sse"
            )

        assert events[0] == {"type": "progress", "phase": "planning"}
        assert [event["type"] for event in events[1:]] == [
            "tool_call",
            "confirm_mutation",
        ]
        assert all("orchestration" not in event for event in events)

    def test_planned_request_does_not_render_legacy_tool_instructions(self) -> None:
        request = self.factory.post(
            "/chat/stream/",
            data=json.dumps({"text": "Summarize these parts."}),
            content_type="application/json",
        )
        request.user = SimpleNamespace(is_authenticated=False)
        request.session = _Session()
        conversation = SimpleNamespace(summary_text="saved")
        history = [
            Message(role="system", content="durable conversation summary"),
            Message(role="user", content="Summarize these parts."),
        ]

        with (
            patch(
                "general_manager.chat.views._conversation_for_request",
                return_value=conversation,
            ),
            patch(
                "general_manager.chat.views.enforce_chat_rate_limit", return_value=None
            ),
            patch("general_manager.chat.views.append_chat_message"),
            patch(
                "general_manager.chat.context.get_conversation_messages",
                return_value=[],
            ),
            patch(
                "general_manager.chat.context.build_conversation_context",
                return_value=[],
            ),
            patch(
                "general_manager.chat.context.provider_messages_from_context",
                return_value=history,
            ),
            patch(
                "general_manager.chat.context.build_system_prompt",
                return_value="legacy tool instructions",
            ) as legacy,
        ):
            prepared = async_to_sync(_prepare_message_request)(request)

        legacy.assert_not_called()
        assert prepared.messages == history

    def test_prepare_message_request_validates_text_before_conversation(
        self,
    ) -> None:
        request = self.factory.post(
            "/chat/stream/",
            data=b"{}",
            content_type="application/json",
        )
        request.session = _Session()

        with (
            patch(
                "general_manager.chat.views._conversation_for_request",
                side_effect=AssertionError("conversation should not be created"),
            ) as conversation_for_request,
            patch("general_manager.chat.views.enforce_chat_rate_limit") as rate_limit,
        ):
            prepared = async_to_sync(_prepare_message_request)(request)

        conversation_for_request.assert_not_called()
        rate_limit.assert_not_called()
        assert request.session.saved is False
        assert prepared.conversation is None
        assert prepared.early_events == [
            {
                "type": "error",
                "message": "Message text is required.",
                "code": "bad_message",
            }
        ]

    def test_prepare_message_request_ensures_session_before_rate_limit(
        self,
    ) -> None:
        request = self.factory.post(
            "/chat/stream/",
            data=json.dumps({"text": "hello"}),
            content_type="application/json",
            REMOTE_ADDR="203.0.113.5",
        )
        request.user = SimpleNamespace(is_authenticated=False)
        request.session = _Session()
        conversation = object()

        with (
            patch(
                "general_manager.chat.views._conversation_for_request",
                return_value=conversation,
            ) as conversation_for_request,
            patch(
                "general_manager.chat.views.enforce_chat_rate_limit",
                return_value=None,
            ) as rate_limit,
            patch("general_manager.chat.views.append_chat_message"),
            patch(
                "general_manager.chat.views.import_provider",
                return_value=Mock(return_value=object()),
            ),
            patch(
                "general_manager.chat.views.prepare_planned_conversation_messages",
                new=AsyncMock(return_value=[Message(role="system", content="system")]),
            ),
            patch("general_manager.chat.views.emit_chat_message_received"),
        ):
            prepared = async_to_sync(_prepare_message_request)(request)

        assert request.session.saved is True
        assert request.session.session_key == "saved-session"
        rate_scope = rate_limit.call_args.args[0]
        assert rate_scope["session"] is request.session
        assert rate_scope["session"].session_key == "saved-session"
        conversation_for_request.assert_called_once_with(request)
        assert prepared.conversation is conversation

    def test_prepare_message_request_rate_limits_before_conversation(self) -> None:
        request = self.factory.post(
            "/chat/stream/",
            data=json.dumps({"text": "hello"}),
            content_type="application/json",
        )
        request.user = SimpleNamespace(is_authenticated=False)
        request.session = _Session()

        with (
            patch(
                "general_manager.chat.views._conversation_for_request",
                side_effect=AssertionError("conversation should not be created"),
            ) as conversation_for_request,
            patch(
                "general_manager.chat.views.enforce_chat_rate_limit",
                return_value={"scope": "session:abc", "retry_after_seconds": 60},
            ) as rate_limit,
        ):
            prepared = async_to_sync(_prepare_message_request)(request)

        assert request.session.saved is True
        assert request.session.session_key == "saved-session"
        conversation_for_request.assert_not_called()
        rate_limit.assert_called_once()
        rate_scope = rate_limit.call_args.args[0]
        assert rate_scope["session"] is request.session
        assert rate_scope["session"].session_key == "saved-session"
        assert prepared.conversation is None
        assert prepared.early_events == [
            {
                "type": "error",
                "message": "Chat rate limit exceeded. Try again later.",
                "code": "rate_limited",
                "retry_after_seconds": 60,
            }
        ]

    def test_stream_message_events_yields_early_events(self) -> None:
        request = self.factory.post(
            "/chat/", data=b"{}", content_type="application/json"
        )
        conversation = object()
        early_events = [{"type": "error", "code": "bad_message"}]

        with patch(
            "general_manager.chat.views._prepare_message_request",
            new=AsyncMock(
                return_value=_PreparedMessageRequest(
                    conversation=conversation,
                    scope={},
                    provider=None,
                    messages=None,
                    early_events=early_events,
                )
            ),
        ):
            events = async_to_sync(_collect_events)(
                _stream_message_events(request, transport="sse")
            )

        assert events == early_events

    def test_stream_message_events_returns_without_provider_or_messages(self) -> None:
        request = self.factory.post(
            "/chat/", data=b"{}", content_type="application/json"
        )
        conversation = object()

        with patch(
            "general_manager.chat.views._prepare_message_request",
            new=AsyncMock(
                return_value=_PreparedMessageRequest(
                    conversation=conversation,
                    scope={},
                    provider=None,
                    messages=None,
                    early_events=None,
                )
            ),
        ):
            events = async_to_sync(_collect_events)(
                _stream_message_events(request, transport="sse")
            )

        assert events == []

    def test_execute_confirmation_request_returns_bad_event_for_missing_pending(
        self,
    ) -> None:
        request = self.factory.post(
            "/chat/confirm/",
            data=json.dumps({"confirmation_id": "missing", "confirmed": True}),
            content_type="application/json",
        )
        conversation = object()

        with (
            patch(
                "general_manager.chat.views._conversation_for_request",
                return_value=conversation,
            ),
            patch(
                "general_manager.chat.views.ChatPendingConfirmation.claim_for_conversation",
                return_value=None,
            ) as claim_pending,
            patch(
                "general_manager.chat.views.ChatPendingConfirmation.active_for_conversation",
                return_value=None,
            ),
        ):
            returned, events = async_to_sync(_execute_confirmation_request)(request)

        assert returned is conversation
        claim_pending.assert_called_once()
        assert claim_pending.call_args.kwargs["conversation"] is conversation
        assert claim_pending.call_args.kwargs["confirmation_id"] == "missing"
        assert events == [
            {"type": "error", "message": "Unknown chat event.", "code": "bad_event"}
        ]

    def test_execute_confirmation_request_claims_pending_before_recording_result(
        self,
    ) -> None:
        request = self.factory.post(
            "/chat/confirm/",
            data=json.dumps({"confirmation_id": "confirm-1", "confirmed": False}),
            content_type="application/json",
        )
        conversation = object()
        pending = SimpleNamespace(
            confirmation_id="confirm-1",
            mutation_name="deletePart",
            payload={"input": {"id": "1"}},
            save=Mock(),
        )

        with (
            patch(
                "general_manager.chat.views._conversation_for_request",
                return_value=conversation,
            ),
            patch(
                "general_manager.chat.views.ChatPendingConfirmation.claim_for_conversation",
                return_value=pending,
            ) as claim_pending,
            patch(
                "general_manager.chat.views.ChatPendingConfirmation.active_for_conversation",
                return_value=pending,
            ),
            patch("general_manager.chat.views.emit_chat_tool_called"),
            patch("general_manager.chat.views.emit_chat_mutation_executed"),
            patch("general_manager.chat.views.append_chat_message") as append_message,
            patch(
                "general_manager.chat.views.import_provider",
                return_value=Mock(return_value=object()),
            ),
            patch(
                "general_manager.chat.views._build_messages",
                new=AsyncMock(return_value=[Message(role="system", content="system")]),
            ),
            patch(
                "general_manager.chat.views._run_provider_turn",
                new=AsyncMock(return_value=[{"type": "done"}]),
            ),
        ):
            returned, events = async_to_sync(_execute_confirmation_request)(request)

        assert returned is conversation
        claim_pending.assert_called_once_with(
            conversation=conversation,
            confirmation_id="confirm-1",
            now=ANY,
        )
        assert events[0] == {
            "type": "tool_result",
            "id": "confirm-1",
            "name": "mutate",
            "result": {"status": "cancelled", "reason": "user_rejected"},
        }
        pending.save.assert_not_called()
        append_message.assert_called_once()
        assert append_message.call_args.kwargs["tool_call_id"] == "confirm-1"

    def test_execute_confirmation_request_executes_confirmed_mutation_off_event_loop(
        self,
    ) -> None:
        request = self.factory.post(
            "/chat/confirm/",
            data=json.dumps({"confirmation_id": "confirm-async", "confirmed": True}),
            content_type="application/json",
        )
        conversation = object()
        pending = SimpleNamespace(
            confirmation_id="confirm-async",
            mutation_name="createPart",
            payload={"input": {"name": "Bolt"}},
        )

        with (
            patch(
                "general_manager.chat.views._conversation_for_request",
                return_value=conversation,
            ),
            patch(
                "general_manager.chat.views.ChatPendingConfirmation.claim_for_conversation",
                return_value=pending,
            ),
            patch(
                "general_manager.chat.views.execute_confirmed_chat_mutation",
                side_effect=_execute_tool_off_event_loop({"status": "executed"}),
            ) as execute_tool,
            patch("general_manager.chat.views.emit_chat_tool_called"),
            patch("general_manager.chat.views.emit_chat_mutation_executed"),
            patch("general_manager.chat.views.append_chat_message") as append_message,
            patch(
                "general_manager.chat.views.import_provider",
                return_value=Mock(return_value=object()),
            ),
            patch(
                "general_manager.chat.views._build_messages",
                new=AsyncMock(return_value=[Message(role="system", content="system")]),
            ),
            patch(
                "general_manager.chat.views._run_provider_turn",
                new=AsyncMock(return_value=[{"type": "done"}]),
            ),
        ):
            _returned, events = async_to_sync(_execute_confirmation_request)(request)

        execute_tool.assert_called_once()
        assert events[0] == {
            "type": "tool_result",
            "id": "confirm-async",
            "name": "mutate",
            "result": {"status": "executed"},
        }
        assert append_message.call_args.kwargs["tool_call_id"] == "confirm-async"

    def test_execute_confirmation_request_claims_before_confirmed_mutation(
        self,
    ) -> None:
        request = self.factory.post(
            "/chat/confirm/",
            data=json.dumps({"confirmation_id": "confirm-2", "confirmed": True}),
            content_type="application/json",
        )
        conversation = object()
        pending = SimpleNamespace(
            confirmation_id="confirm-2",
            mutation_name="createPart",
            payload={"input": {"name": "Bolt"}},
        )
        calls: list[str] = []

        def claim_pending(**_kwargs: object) -> object:
            calls.append("claim")
            return pending

        def execute_confirmed_mutation(**_kwargs: object) -> dict[str, object]:
            calls.append("execute")
            return {"status": "executed"}

        with (
            patch(
                "general_manager.chat.views._conversation_for_request",
                return_value=conversation,
            ),
            patch(
                "general_manager.chat.views.ChatPendingConfirmation.claim_for_conversation",
                side_effect=claim_pending,
            ) as claim_pending_mock,
            patch(
                "general_manager.chat.views.execute_confirmed_chat_mutation",
                side_effect=execute_confirmed_mutation,
            ) as execute_tool,
            patch("general_manager.chat.views.emit_chat_tool_called"),
            patch("general_manager.chat.views.emit_chat_mutation_executed"),
            patch("general_manager.chat.views.append_chat_message"),
            patch(
                "general_manager.chat.views.import_provider",
                return_value=Mock(return_value=object()),
            ),
            patch(
                "general_manager.chat.views._build_messages",
                new=AsyncMock(return_value=[Message(role="system", content="system")]),
            ),
            patch(
                "general_manager.chat.views._run_provider_turn",
                new=AsyncMock(return_value=[{"type": "done"}]),
            ),
        ):
            returned, events = async_to_sync(_execute_confirmation_request)(request)

        assert returned is conversation
        claim_pending_mock.assert_called_once_with(
            conversation=conversation,
            confirmation_id="confirm-2",
            now=ANY,
        )
        execute_tool.assert_called_once()
        assert calls == ["claim", "execute"]
        assert events[0] == {
            "type": "tool_result",
            "id": "confirm-2",
            "name": "mutate",
            "result": {"status": "executed"},
        }

    def test_http_and_confirm_views_return_permission_denial(self) -> None:
        denial = JsonResponse({"detail": "Forbidden"}, status=403)
        request = self.factory.post(
            "/chat/", data=b"{}", content_type="application/json"
        )

        with patch("general_manager.chat.views._check_permission", return_value=denial):
            http_response = _unwrap_view(chat_http_view)(request)
            confirm_response = _unwrap_view(chat_confirm_view)(request)

        assert http_response.status_code == 403
        assert confirm_response.status_code == 403

    def test_sse_view_returns_permission_denial_as_sse_event(self) -> None:
        request = self.factory.post(
            "/chat/stream/",
            data=b"{}",
            content_type="application/json",
        )

        with patch(
            "general_manager.chat.views._check_permission",
            return_value=JsonResponse({"detail": "Forbidden"}, status=403),
        ):
            response = _unwrap_view(chat_sse_view)(request)

        assert response.status_code == 403
        assert async_to_sync(_collect_streaming_content)(response) == (
            b'data: {"detail": "Forbidden"}\n\n'
        )

    def test_sse_view_streams_chunks_as_events_are_produced(self) -> None:
        request = self.factory.post(
            "/chat/stream/",
            data=json.dumps({"text": "hello"}),
            content_type="application/json",
        )
        produced: list[str] = []

        async def stream_events(*_args: object, **_kwargs: object):
            produced.append("first")
            yield {"type": "text_chunk", "content": "first"}
            produced.append("second")
            yield {"type": "done", "usage": {"input_tokens": 1, "output_tokens": 1}}

        with (
            patch("general_manager.chat.views._check_permission", return_value=None),
            patch(
                "general_manager.chat.views._stream_message_events",
                new=stream_events,
            ),
        ):
            response = _unwrap_view(chat_sse_view)(request)
            first_chunk = async_to_sync(_first_streaming_chunk)(response)

        assert first_chunk == b'data: {"type": "text_chunk", "content": "first"}\n\n'
        assert produced == ["first"]
