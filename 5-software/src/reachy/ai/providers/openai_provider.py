"""OpenAI: coming soon. The key field exists in Settings; the provider is not implemented yet."""

from __future__ import annotations

from . import ComingSoon, NoKey


class OpenAIProvider:
    name = "openai"

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise NoKey("Add an OpenAI API key in Settings, or choose Anthropic.")
        self.model = model
        raise ComingSoon("OpenAI support is coming soon. Choose Anthropic in Settings for now.")

    def chat(self, system, messages, tools, stop=None):  # pragma: no cover - never constructed
        raise ComingSoon("OpenAI support is coming soon.")
