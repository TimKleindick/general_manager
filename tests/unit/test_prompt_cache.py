from types import SimpleNamespace
from unittest.mock import patch

from asgiref.sync import async_to_sync

from general_manager.chat.providers.base import Message, ToolDefinition
from general_manager.chat.providers.openai import OpenAIProvider
from general_manager.chat.providers.prompt_cache import prompt_cache_routing_key


def test_cache_routing_key_only_uses_instructions_before_dynamic_context():
    instructions = Message("system", "Use the same tool contract.")
    tool = {"name": "read", "parameters": {"type": "object"}}
    left = [instructions, Message("user", "Alice"), Message("system", "Trailing A")]
    right = [instructions, Message("user", "Bob"), Message("system", "Trailing B")]
    key = prompt_cache_routing_key(left, [tool])
    assert key and key.startswith("gm-chat-v1-") and len(key) <= 64
    assert key == prompt_cache_routing_key(right, [tool])
    assert key != prompt_cache_routing_key(left, [tool, {"name": "other"}])
    assert key != prompt_cache_routing_key(
        [Message("system", "A different instruction."), *left[1:]], [tool]
    )
    assert prompt_cache_routing_key(left[1:], [tool]) is None


def test_openai_routing_hint_is_only_sent_to_openai():
    requests = []

    class EmptyStream:
        async def __aiter__(self):
            yield SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        index=0,
                        finish_reason="stop",
                        delta=SimpleNamespace(content="Answer"),
                    )
                ],
            )

    async def create_stream(**kwargs):
        requests.append(kwargs)
        return EmptyStream()

    @async_to_sync
    async def run(host):
        client = SimpleNamespace(
            base_url=SimpleNamespace(host=host),
            chat=SimpleNamespace(completions=SimpleNamespace(create=create_stream)),
        )
        with patch.object(OpenAIProvider, "_build_async_client", return_value=client):
            return [
                event
                async for event in OpenAIProvider({"model": "fixture"}).complete(
                    [Message("system", "Instructions."), Message("user", "Prompt")],
                    [ToolDefinition("read", "Read", {"type": "object"})],
                )
            ]

    assert run("api.openai.com")
    assert run("custom.example")
    first_options = requests[0].pop("extra_body")
    assert first_options["prompt_cache_key"].startswith("gm-chat-v1-")
    assert requests[0] == requests[1]
