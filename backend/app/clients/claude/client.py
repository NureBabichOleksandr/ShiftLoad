"""Thin async wrapper over the Claude API.

The client only turns a prompt into text. It has no access to plans, schedules or devices:
the LLM explains a decision of the rule controller and can never make or change one.
"""

import anthropic

from app.core.config import settings


class LLMUnavailableError(Exception):
    """The LLM is not configured or the request failed; callers fall back to a template."""


class ClaudeClient:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        max_tokens: int | None = None,
        timeout: float | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.ANTHROPIC_API_KEY
        self.model = model or settings.CLAUDE_MODEL
        self.max_tokens = max_tokens or settings.CLAUDE_MAX_TOKENS
        self.timeout = timeout or settings.CLAUDE_TIMEOUT_SECONDS

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    async def chat_completion(self, system: str, user_prompt: str) -> str:
        if not self.enabled:
            raise LLMUnavailableError("ANTHROPIC_API_KEY is not set")
        try:
            async with anthropic.AsyncAnthropic(
                api_key=self.api_key, timeout=self.timeout, max_retries=1
            ) as client:
                message = await client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    system=system,
                    messages=[{"role": "user", "content": user_prompt}],
                )
        except anthropic.AnthropicError as exc:
            raise LLMUnavailableError(f"Claude request failed: {exc}") from exc
        text = "".join(block.text for block in message.content if block.type == "text").strip()
        if not text:
            raise LLMUnavailableError("Claude returned an empty answer")
        return text

claude_client = ClaudeClient()