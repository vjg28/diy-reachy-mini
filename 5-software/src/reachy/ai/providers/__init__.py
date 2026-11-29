"""LLM providers for the brain: one small interface, streaming text and tool calls.

    provider = make_provider(settings)          # NoKey without a key, ComingSoon for OpenAI
    for ev in provider.chat(system, messages, tools, stop=stop_event):
        if isinstance(ev, TextDelta): ...       # words, as they stream
        elif isinstance(ev, ToolCall): ...      # a complete tool call (id, name, input)
        elif isinstance(ev, TurnEnd): ...       # stop_reason, usage, the assistant content for history

Messages and tools use the Anthropic Messages API shapes (the history format the brain keeps);
another provider translates them at its edge. `TurnEnd.content` is opaque: append it to the
history unchanged (it carries thinking blocks that must be passed back as they came).
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Protocol

# The default model: Claude Haiku 5.5, the fast low-cost tier, for short spoken shop replies
# (owner: "fast and cheap enough for a shop conversation"). A setting (`model`): claude-sonnet-5-5
# or claude-opus-5-5 give smarter answers at 20-40x the price and more latency.
DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_EFFORT = "low"  # chat: the least thinking, so the first words come quickly

# USD per million tokens: (input, output, cache read, 5-minute cache write). First-party API
# rates (as last checked). Haiku 5.5's rate is for prompts up to 100K tokens; ours are ~2-5K.
PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-fable-5-2": (8.00, 40.00, 0.20, 10.00),
}
_UNKNOWN_PRICE = (8.00, 40.00, 0.80, 10.00)  # an unknown model is costed high: the budget stays safe


class ProviderError(RuntimeError):
    """A request failed. `code`: no_key | bad_key | rate_limited | network | api | coming_soon."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class NoKey(ProviderError):
    def __init__(self, message: str = "Add an API key in Settings to use AI mode."):
        super().__init__("no_key", message)


class ComingSoon(ProviderError):
    def __init__(self, message: str):
        super().__init__("coming_soon", message)


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    def cost_usd(self, model: str) -> float:
        p_in, p_out, p_read, p_write = PRICES.get(model, _UNKNOWN_PRICE)
        return (self.input_tokens * p_in + self.output_tokens * p_out
                + self.cache_read_tokens * p_read + self.cache_write_tokens * p_write) / 1e6


@dataclass
class TextDelta:
    text: str


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict


@dataclass
class TurnEnd:
    stop_reason: str  # end_turn | tool_use | max_tokens | refusal | stopped
    usage: Usage = field(default_factory=Usage)
    content: Any = None  # the assistant message content, for the history


Event = TextDelta | ToolCall | TurnEnd


class Provider(Protocol):
    name: str
    model: str

    def chat(self, system: str, messages: list[dict], tools: list[dict],
             stop: threading.Event | None = None) -> Iterator[Event]:
        """Stream one model response. Raises ProviderError."""
        ...


def make_provider(settings) -> Provider:
    """The provider the settings choose, with its key. Raises NoKey / ComingSoon."""
    kind = settings.get("provider") or "anthropic"
    model = settings.get("model") or DEFAULT_MODEL
    if kind == "openai":
        from .openai_provider import OpenAIProvider

        return OpenAIProvider(settings.openai_key, model)
    key = settings.api_key
    if not key:
        raise NoKey()
    from .anthropic_provider import AnthropicProvider

    return AnthropicProvider(api_key=key, model=model)


__all__ = ["ComingSoon", "DEFAULT_EFFORT", "DEFAULT_MODEL", "Event", "NoKey", "PRICES", "Provider",
           "ProviderError", "TextDelta", "ToolCall", "TurnEnd", "Usage", "make_provider"]
