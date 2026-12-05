"""Stable prompt-cache routing for providers that support an explicit key."""

from collections.abc import Mapping, Sequence
from hashlib import sha256
from itertools import takewhile
import json

from general_manager.chat.providers.base import Message


def prompt_cache_routing_key(
    messages: Sequence[Message],
    wire_tools: Sequence[Mapping[str, object]],
) -> str | None:
    """Hash the unchanged leading instructions and ordered wire tool contract.

    This is a routing hint, not a response-cache key or a freshness witness.
    The provider still checks exact token prefixes. User messages, function
    calls and outputs do not participate in this key.
    """
    prefix = [
        (message.role, message.content)
        for message in takewhile(
            lambda message: message.role in {"system", "developer"}
            and not message.tool_calls,
            messages,
        )
    ]
    if not prefix:
        return None
    content = json.dumps(
        [prefix, wire_tools], ensure_ascii=False, separators=(",", ":")
    )
    return f"gm-chat-v1-{sha256(content.encode()).hexdigest()[:48]}"
