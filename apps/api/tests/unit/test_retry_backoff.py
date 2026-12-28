"""Tests for production exponential retry backoff, bounded jitter, and cancellation."""

import asyncio
from datetime import date
from unittest.mock import patch

import pytest
from pydantic import BaseModel

from app.core.limits import DEFAULT_LIMITS
from app.llm.base import LLMError, LLMTransientError
from app.llm.budget import BudgetManager
from app.llm.executor import compute_retry_delay_seconds, execute_structured_call
from app.llm.fake import FakeLLMProvider


class TinySchema(BaseModel):
    ok: bool


def test_defaults_match_production_backoff_and_retry_limit() -> None:
    assert DEFAULT_LIMITS.max_transient_retries == 2
    assert DEFAULT_LIMITS.retry_backoff_base_seconds == 2.0
    assert DEFAULT_LIMITS.retry_backoff_jitter_seconds == 0.5


def test_exponential_delay_and_bounded_jitter() -> None:
    assert compute_retry_delay_seconds(1, jitter_fn=lambda lo, hi: 0.0) == 2.0
    assert compute_retry_delay_seconds(2, jitter_fn=lambda lo, hi: 0.0) == 4.0
    assert compute_retry_delay_seconds(1, jitter_fn=lambda lo, hi: 0.25) == 2.25
    assert compute_retry_delay_seconds(2, jitter_fn=lambda lo, hi: 0.5) == 4.5
    # Out-of-range jitter values are clamped safely inside [0, max_jitter_seconds].
    assert compute_retry_delay_seconds(1, jitter_fn=lambda lo, hi: 99.0) == 2.5
    assert compute_retry_delay_seconds(1, jitter_fn=lambda lo, hi: -5.0) == 2.0


def test_transient_503_retries_exactly_twice_with_exponential_delays_and_releases_budget() -> None:
    recorded_sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        recorded_sleeps.append(delay)

    provider = FakeLLMProvider(
        responses={
            "TinySchema": [
                LLMTransientError("HTTP 503"),
                LLMTransientError("HTTP 503"),
                LLMTransientError("HTTP 503"),
            ]
        }
    )
    budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 28))

    async def run() -> None:
        with patch("app.llm.executor.asyncio.sleep", side_effect=fake_sleep):
            with pytest.raises(LLMTransientError):
                await execute_structured_call(
                    provider=provider,
                    budget=budget,
                    agent_key="baseline",
                    prompt_version="baseline_v1",
                    model="gemini-3.8-flash",
                    system_instruction="sys",
                    prompt="prompt",
                    schema=TinySchema,
                    max_output_tokens=256,
                    jitter_fn=lambda lo, hi: 0.2,
                )
        # 1 initial + 2 retries = 3 attempts; 2 backoff waits (2.2s, 4.2s).
        assert len(provider.calls) == 3
        assert recorded_sleeps == [2.2, 4.2]
        summary = await budget.summary()
        assert summary.active_reserved_usd == 0.0
        assert summary.spent_usd == 0.0
        assert [r.kind for r in budget.records] == ["initial", "retry", "retry"]

    asyncio.run(run())


def test_non_retryable_400_is_never_retried_and_releases_budget() -> None:
    recorded_sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        recorded_sleeps.append(delay)

    provider = FakeLLMProvider(
        responses={
            "TinySchema": [
                LLMError("HTTP 400 INVALID_ARGUMENT", code="gemini_400", retryable=False),
            ]
        }
    )
    budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 28))

    async def run() -> None:
        with patch("app.llm.executor.asyncio.sleep", side_effect=fake_sleep):
            with pytest.raises(LLMError) as exc_info:
                await execute_structured_call(
                    provider=provider,
                    budget=budget,
                    agent_key="baseline",
                    prompt_version="baseline_v1",
                    model="gemini-3.8-flash",
                    system_instruction="sys",
                    prompt="prompt",
                    schema=TinySchema,
                    max_output_tokens=256,
                )
        assert exc_info.value.code == "gemini_400"
        assert len(provider.calls) == 1
        assert recorded_sleeps == []
        summary = await budget.summary()
        assert summary.active_reserved_usd == 0.0
        assert summary.spent_usd == 0.0

    asyncio.run(run())


def test_cancellation_interrupts_retry_wait_and_leaves_no_reservation() -> None:
    sleeping = asyncio.Event()
    real_sleep = asyncio.sleep

    async def monitored_sleep(delay: float) -> None:
        sleeping.set()
        await real_sleep(30.0)

    provider = FakeLLMProvider(
        responses={"TinySchema": [LLMTransientError("HTTP 503"), TinySchema(ok=True)]}
    )
    budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 28))

    async def run() -> None:
        with patch("app.llm.executor.asyncio.sleep", side_effect=monitored_sleep):
            task = asyncio.create_task(
                execute_structured_call(
                    provider=provider,
                    budget=budget,
                    agent_key="baseline",
                    prompt_version="baseline_v1",
                    model="gemini-3.8-flash",
                    system_instruction="sys",
                    prompt="prompt",
                    schema=TinySchema,
                    max_output_tokens=256,
                    backoff_base_seconds=2.0,
                    backoff_jitter_seconds=0.5,
                )
            )
            await asyncio.wait_for(sleeping.wait(), timeout=2.0)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        # Cancelled during wait — second attempt must NOT have started.
        assert len(provider.calls) == 1
        summary = await budget.summary()
        assert summary.active_reserved_usd == 0.0
        assert summary.spent_usd == 0.0

    asyncio.run(run())
