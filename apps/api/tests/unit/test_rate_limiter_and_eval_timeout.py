"""Offline unit tests for shared ModelRateLimiter, RetryInfo parsing, and eval timeout."""

import asyncio
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from evals.run_eval import run_evaluation
from pydantic import BaseModel

from app.core.config import Settings
from app.core.limits import DEFAULT_LIMITS
from app.llm.base import LLMTransientError
from app.llm.budget import BudgetManager
from app.llm.executor import execute_structured_call
from app.llm.fake import FakeLLMProvider
from app.llm.rate_limiter import ModelRateLimiter, parse_retry_delay_seconds
from app.schemas.usage import TokenUsage


class TinyPayload(BaseModel):
    ok: bool


class _FakeClock:
    def __init__(self) -> None:
        self.now: float = 100.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    async def sleep(self, delay: float) -> None:
        self.sleeps.append(delay)
        self.now += delay
        await asyncio.sleep(0)


def test_parse_retry_delay_seconds_handles_retry_info_and_fallback() -> None:
    # Google structured RetryInfo inside `details.error.details`
    exc_details = SimpleNamespace(
        details={
            "error": {
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.RetryInfo",
                        "retryDelay": "12.5s",
                    }
                ]
            }
        },
        message="",
    )
    assert parse_retry_delay_seconds(exc_details) == 12.5

    # Direct `response_json`
    exc_resp = SimpleNamespace(
        details=None,
        response_json={
            "error": {
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.RetryInfo",
                        "retryDelay": "4s",
                    }
                ]
            }
        },
        message="",
    )
    assert parse_retry_delay_seconds(exc_resp) == 4.0

    # Fallback message text
    exc_msg = SimpleNamespace(
        details=None,
        response_json=None,
        message="Quota exceeded. Please retry in 23.4s.",
    )
    assert parse_retry_delay_seconds(exc_msg) == 23.4

    # Missing / unparseable / non-positive
    assert parse_retry_delay_seconds(SimpleNamespace(message="generic 429")) is None
    assert parse_retry_delay_seconds(None) is None


def test_shared_limiter_spaces_concurrent_calls_and_enforces_rpm() -> None:
    fc = _FakeClock()
    limiter = ModelRateLimiter(
        requests_per_minute=10.0,  # 6.0s minimum spacing
        clock=fc.clock,
        sleep_fn=fc.sleep,
    )
    acquired_at: list[float] = []

    async def worker() -> None:
        await limiter.acquire("gemini-3.1-flash-lite")
        acquired_at.append(fc.clock())

    async def run() -> None:
        await asyncio.gather(*(worker() for _ in range(4)))

    asyncio.run(run())
    assert len(acquired_at) == 4
    assert limiter.acquired_count == 4
    gaps = [round(acquired_at[i] - acquired_at[i - 1], 6) for i in range(1, len(acquired_at))]
    assert all(gap >= 6.0 for gap in gaps)


def test_shared_limiter_is_model_scoped() -> None:
    fc = _FakeClock()
    limiter = ModelRateLimiter(
        requests_per_minute=10.0,
        clock=fc.clock,
        sleep_fn=fc.sleep,
    )

    async def run() -> None:
        w1 = await limiter.acquire("model-a")
        w2 = await limiter.acquire("model-b")
        assert w1 == 0.0
        assert w2 == 0.0

    asyncio.run(run())


def test_cancellation_while_waiting_for_slot_holds_no_budget_reservation() -> None:
    started_sleep = asyncio.Event()
    real_sleep = asyncio.sleep

    async def blocking_sleep(_delay: float) -> None:
        started_sleep.set()
        await real_sleep(30.0)

    limiter = ModelRateLimiter(requests_per_minute=10.0, sleep_fn=blocking_sleep)
    provider = FakeLLMProvider(responses={"TinyPayload": [TinyPayload(ok=True)]})
    budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 28))

    async def run() -> None:
        # First acquire consumes the immediate slot so the call below must wait.
        await limiter.acquire("gemini-3.1-flash-lite")
        task = asyncio.create_task(
            execute_structured_call(
                provider=provider,
                budget=budget,
                agent_key="strategist",
                prompt_version="v1",
                model="gemini-3.1-flash-lite",
                system_instruction="sys",
                prompt="prompt",
                schema=TinyPayload,
                max_output_tokens=128,
                rate_limiter=limiter,
            )
        )
        await asyncio.wait_for(started_sleep.wait(), timeout=2.0)
        summary_during_wait = await budget.summary()
        assert summary_during_wait.active_reserved_usd == 0.0
        assert len(provider.calls) == 0

        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        summary_after = await budget.summary()
        assert summary_after.active_reserved_usd == 0.0
        assert summary_after.spent_usd == 0.0
        assert len(provider.calls) == 0

    asyncio.run(run())


def test_429_retry_respects_retry_info_and_synchronizes_cooldown() -> None:
    fc = _FakeClock()
    limiter = ModelRateLimiter(
        requests_per_minute=10.0,  # min spacing 6.0s
        clock=fc.clock,
        sleep_fn=fc.sleep,
    )
    provider = FakeLLMProvider(
        responses={
            "TinyPayload": [
                LLMTransientError(
                    "HTTP 429",
                    code="llm_rate_limited",
                    retry_after_seconds=15.0,
                ),
                TinyPayload(ok=True),
            ]
        },
        default_tokens=TokenUsage(input_tokens=100, output_tokens=50),
    )
    budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 28))

    async def run() -> None:
        parsed, _raw, attempts = await execute_structured_call(
            provider=provider,
            budget=budget,
            agent_key="judge",
            prompt_version="v1",
            model="gemini-3.1-flash-lite",
            system_instruction="sys",
            prompt="prompt",
            schema=TinyPayload,
            max_output_tokens=128,
            rate_limiter=limiter,
            jitter_fn=lambda lo, hi: 0.0,
        )
        assert parsed.ok is True
        assert attempts == 2
        assert limiter.cooldown_events == 1
        # Second attempt waited at least the 15.0s RetryInfo delay.
        assert fc.now >= 115.0
        summary = await budget.summary()
        assert summary.active_reserved_usd == 0.0
        assert summary.spent_usd > 0.0
        assert [r.kind for r in budget.records] == ["initial", "retry"]

    asyncio.run(run())


def test_eval_timeout_defaults_separate_from_normal_run_timeout() -> None:
    assert DEFAULT_LIMITS.run_timeout_seconds == 480
    assert DEFAULT_LIMITS.eval_run_timeout_seconds == 1800
    assert DEFAULT_LIMITS.eval_requests_per_minute == 10.0

    cfg = Settings()
    assert cfg.eval_run_timeout_seconds == 1800.0
    assert cfg.eval_requests_per_minute == 10.0


def test_timeout_cancellation_releases_outstanding_budget_reservations() -> None:
    slow = FakeLLMProvider(
        responses={"TinyPayload": [TinyPayload(ok=True)]},
        delay_seconds=5.0,
    )
    budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 28))

    async def run() -> None:
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(
                execute_structured_call(
                    provider=slow,
                    budget=budget,
                    agent_key="judge",
                    prompt_version="v1",
                    model="gemini-3.1-flash-lite",
                    system_instruction="sys",
                    prompt="prompt",
                    schema=TinyPayload,
                    max_output_tokens=128,
                    timeout_seconds=10.0,
                ),
                timeout=0.05,
            )
        summary = await budget.summary()
        assert summary.active_reserved_usd == 0.0
        assert summary.spent_usd == 0.0

    asyncio.run(run())


def test_eval_runner_uses_shared_limiter_and_preserves_checkpoint_resume(
    tmp_path: Path,
) -> None:
    from tests.unit.test_phase2_fixes import _minimal_handler

    fc = _FakeClock()
    limiter = ModelRateLimiter(
        requests_per_minute=10.0,
        clock=fc.clock,
        sleep_fn=fc.sleep,
    )
    provider = FakeLLMProvider(
        handler=_minimal_handler,
        default_tokens=TokenUsage(input_tokens=100, output_tokens=50),
    )
    cfg = Settings(llm_model_eval="gemini-3.1-flash-lite")
    out_dir = tmp_path / "public"
    priv_dir = tmp_path / "private"

    async def run() -> None:
        res1 = await run_evaluation(
            provider=provider,
            settings=cfg,
            output_dir=out_dir,
            private_dir=priv_dir,
            case_ids=["case_01"],
            rate_limiter=limiter,
            pricing_date=date(2026, 12, 28),
        )
        calls_after_first = len(provider.calls)
        assert res1["bundle"]["completed_case_ids"] == ["case_01"]
        assert limiter.acquired_count == calls_after_first
        # Verify resume skips case_01 without consuming another slot or API call.
        res2 = await run_evaluation(
            provider=provider,
            settings=cfg,
            output_dir=out_dir,
            private_dir=priv_dir,
            case_ids=["case_01"],
            rate_limiter=limiter,
            pricing_date=date(2026, 12, 28),
        )
        assert res2["bundle"]["skipped_case_ids"] == ["case_01"]
        assert len(provider.calls) == calls_after_first
        assert res2["budget_summary"]["spent_usd"] == res1["budget_summary"]["spent_usd"]

    asyncio.run(run())
