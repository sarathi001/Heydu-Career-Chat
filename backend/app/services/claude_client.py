"""Anthropic Claude client with streaming, timeout, and bounded retries."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass

import anthropic
from anthropic import APIError, APIStatusError, APITimeoutError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ClaudeSettings:
    api_key: str
    model: str = "claude-sonnet-4-6"
    max_tokens: int = 1500
    temperature: float = 0.3
    request_timeout_s: float = 60.0
    max_retries: int = 2


class ClaudeClient:
    def __init__(self, settings: ClaudeSettings) -> None:
        self._settings = settings
        self._client = anthropic.AsyncAnthropic(
            api_key=self._settings.api_key,
            timeout=self._settings.request_timeout_s,
        )

    async def stream(self, system: str, messages: list[dict]) -> AsyncIterator[str]:
        attempt = 0
        while True:
            try:
                async with self._client.messages.stream(
                    model=self._settings.model,
                    max_tokens=self._settings.max_tokens,
                    temperature=self._settings.temperature,
                    system=system,
                    messages=messages,
                ) as response:
                    async for chunk in response.text_stream:
                        yield chunk
                return
            except (APITimeoutError, APIStatusError) as exc:
                attempt += 1
                if attempt > self._settings.max_retries:
                    logger.exception("Claude API call failed after %d retries", attempt - 1)
                    raise
                logger.warning("Claude API error (attempt %d): %s. Retrying.", attempt, exc)
                await asyncio.sleep(2 ** attempt)
            except APIError:
                logger.exception("Non-retryable Claude API error")
                raise