"""Deterministic fake LLM provider for offline unit & pipeline tests.

Zero network or live Gemini calls ever happen when using this provider.
"""

import asyncio
import json
import time
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from app.llm.base import LLMRequest, LLMResult
from app.schemas.usage import TokenUsage

FakeHandler = Callable[[LLMRequest, type[BaseModel], int], LLMResult | BaseModel | str | Exception]


class FakeLLMProvider:
    """Scriptable mock provider recording every request for strict contract assertions."""

    def __init__(
        self,
        handler: FakeHandler | None = None,
        *,
        responses: dict[str, list[Any]] | None = None,
        delay_seconds: float = 0.0,
        default_tokens: TokenUsage | None = None,
    ) -> None:
        self._handler = handler
        self._responses = {k: list(v) for k, v in (responses or {}).items()}
        self._delay_seconds = delay_seconds
        self._default_tokens = default_tokens or TokenUsage(
            input_tokens=400,
            output_tokens=220,
            thinking_tokens=80,
        )
        self.calls: list[tuple[LLMRequest, str]] = []
        self._call_counts: dict[str, int] = {}

    @property
    def auto_retries_disabled(self) -> bool:
        return True

    async def generate_json(
        self,
        request: LLMRequest,
        schema: type[BaseModel],
    ) -> LLMResult:
        if not request.max_output_tokens or request.max_output_tokens <= 0:
            raise ValueError("max_output_tokens must be explicitly set to a positive integer.")

        start = time.monotonic()
        schema_name = schema.__name__
        self.calls.append((request, schema_name))
        idx = self._call_counts.get(schema_name, 0)
        self._call_counts[schema_name] = idx + 1

        if self._delay_seconds > 0:
            await asyncio.sleep(self._delay_seconds)

        if self._handler is not None:
            outcome = self._handler(request, schema, idx)
        elif schema_name in self._responses and self._responses[schema_name]:
            outcome = self._responses[schema_name].pop(0)
        else:
            raise RuntimeError(f"FakeLLMProvider has no scripted response for '{schema_name}'.")

        elapsed_ms = int((time.monotonic() - start) * 1000)

        if isinstance(outcome, Exception):
            raise outcome
        if isinstance(outcome, LLMResult):
            return outcome
        if isinstance(outcome, BaseModel):
            return LLMResult(
                raw_text=outcome.model_dump_json(),
                tokens=self._default_tokens,
                latency_ms=elapsed_ms,
                model=request.model,
                finish_reason="STOP",
            )
        if isinstance(outcome, dict):
            return LLMResult(
                raw_text=json.dumps(outcome),
                tokens=self._default_tokens,
                latency_ms=elapsed_ms,
                model=request.model,
                finish_reason="STOP",
            )
        return LLMResult(
            raw_text=str(outcome),
            tokens=self._default_tokens,
            latency_ms=elapsed_ms,
            model=request.model,
            finish_reason="STOP",
        )
