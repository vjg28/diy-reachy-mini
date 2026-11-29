"""Claude through the Anthropic SDK: streamed text, tool calls, image tool results.

The system prompt is sent as one cached block (tools + system are the stable prefix, so each
turn after the first reads them from the cache at a tenth of the input price). Tools are
`strict`, so their inputs always match the schema. Thinking stays adaptive at `low` effort:
the model skips it on easy turns, which keeps the first spoken words quick. A response may
carry (empty) thinking blocks: `TurnEnd.content` keeps them, to be passed back unchanged.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator

from . import DEFAULT_EFFORT, DEFAULT_MODEL, Event, NoKey, ProviderError, TextDelta, ToolCall, TurnEnd, Usage

log = logging.getLogger("reachy.ai.anthropic")

MAX_TOKENS = 2048  # thinking counts towards it; a spoken reply is ~60 tokens


def _usage(u) -> Usage:
    if u is None:
        return Usage()
    return Usage(input_tokens=getattr(u, "input_tokens", 0) or 0,
                 output_tokens=getattr(u, "output_tokens", 0) or 0,
                 cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
                 cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0)


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str | None = None, model: str = DEFAULT_MODEL, effort: str = DEFAULT_EFFORT,
                 client=None, max_tokens: int = MAX_TOKENS):
        if client is None:
            if not api_key:
                raise NoKey()
            import anthropic  # the `voice` extra

            client = anthropic.Anthropic(api_key=api_key, max_retries=1, timeout=30.0)
        self.client = client
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens

    def _params(self, system: str, messages: list[dict], tools: list[dict]) -> dict:
        return dict(
            model=self.model,
            max_tokens=self.max_tokens,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            tools=tools,
            messages=messages,
            output_config={"effort": self.effort},
        )

    def chat(self, system: str, messages: list[dict], tools: list[dict],
             stop: threading.Event | None = None) -> Iterator[Event]:
        try:
            yield from self._chat(system, messages, tools, stop)
        except ProviderError:
            raise
        except Exception as e:
            raise _map_error(e) from e

    def _chat(self, system, messages, tools, stop) -> Iterator[Event]:
        with self.client.messages.stream(**self._params(system, messages, tools)) as stream:
            for event in stream:
                if stop is not None and stop.is_set():
                    yield TurnEnd("stopped")
                    return
                if event.type == "text":
                    yield TextDelta(event.text)
                elif event.type == "content_block_stop":
                    block = event.content_block
                    if block.type == "tool_use":
                        # complete as soon as its block closes: the motion starts while the
                        # rest of the reply is still streaming
                        inp = block.input if isinstance(block.input, dict) else {}
                        yield ToolCall(block.id, block.name, dict(inp))
            final = stream.get_final_message()
        yield TurnEnd(final.stop_reason or "end_turn", _usage(final.usage), final.content)


def _map_error(e: Exception) -> ProviderError:
    try:
        import anthropic
    except ImportError:
        return ProviderError("api", str(e))
    # most specific first
    if isinstance(e, anthropic.AuthenticationError):
        return ProviderError("bad_key", "The API key was not accepted. Check it in Settings.")
    if isinstance(e, anthropic.PermissionDeniedError):
        return ProviderError("bad_key", f"The API key may not use this model: {e}")
    if isinstance(e, anthropic.NotFoundError):
        return ProviderError("api", f"Unknown model (check Settings): {e}")
    if isinstance(e, anthropic.RateLimitError):
        return ProviderError("rate_limited", "The AI service is busy (rate limited). Try again shortly.")
    if isinstance(e, anthropic.APIStatusError):
        return ProviderError("api", f"AI service error {e.status_code}: {e}")
    if isinstance(e, anthropic.APIConnectionError):
        return ProviderError("network", "Cannot reach the AI service (network).")
    return ProviderError("api", str(e))
