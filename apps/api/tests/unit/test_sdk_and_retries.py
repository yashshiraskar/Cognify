import asyncio
from datetime import date

import pytest
from pydantic import BaseModel

from app.llm.base import LLMAuthError, LLMRequest, LLMTransientError
from app.llm.budget import BudgetExhaustedError, BudgetManager
from app.llm.executor import execute_structured_call
from app.llm.fake import FakeLLMProvider
from app.llm.gemini import GeminiProvider, build_generation_config, build_http_options
from app.schemas.usage import TokenUsage


class SampleSchema(BaseModel):
    answer: str


def test_gemini_sdk_3_12_config_disables_auto_retries_and_defaults_v1() -> None:
    http_opts = build_http_options()
    assert http_opts.api_version == "v1"
    assert http_opts.retry_options is not None
    assert http_opts.retry_options.attempts == 1

    # Explicit max_output_tokens is mandatory.
    with pytest.raises(ValueError):
        build_generation_config(
            LLMRequest(
                system_instruction="s", prompt="p", model="gemini-3.8-flash", max_output_tokens=0
            ),
            SampleSchema,
        )

    provider = GeminiProvider(api_key="dummy-key-never-called")
    assert provider.api_version == "v1"
    assert provider.auto_retries_disabled is True


def test_explicit_retries_and_schema_repair_reserve_separately() -> None:
    async def run() -> None:
        provider = FakeLLMProvider(
            responses={
                "SampleSchema": [
                    LLMTransientError("rate limit 429"),
                    "{not valid json",
                    SampleSchema(answer="recovered"),
                ]
            },
            default_tokens=TokenUsage(input_tokens=200, output_tokens=100, thinking_tokens=50),
        )
        budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 31))
        parsed, _raw, attempts = await execute_structured_call(
            provider=provider,
            budget=budget,
            agent_key="planner",
            prompt_version="planner_v1",
            model="gemini-3.5-flash-lite",
            system_instruction="sys",
            prompt="hello",
            schema=SampleSchema,
            max_output_tokens=512,
            max_repair_tokens=512,
            backoff_base_seconds=0.001,
        )
        assert parsed.answer == "recovered"
        assert attempts == 3
        kinds = [r.kind for r in budget.records]
        assert kinds == ["initial", "retry", "repair"]
        assert all(req.max_output_tokens == 512 for req, _ in provider.calls)
        summary = await budget.summary()
        assert summary.active_reserved_usd == 0.0

    asyncio.run(run())


def test_auth_error_does_not_retry_and_releases_reservation() -> None:
    async def run() -> None:
        provider = FakeLLMProvider(responses={"SampleSchema": [LLMAuthError("bad key")]})
        budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 31))
        with pytest.raises(LLMAuthError):
            await execute_structured_call(
                provider=provider,
                budget=budget,
                agent_key="judge",
                prompt_version="judge_v1",
                model="gemini-3.8-flash",
                system_instruction="sys",
                prompt="hello",
                schema=SampleSchema,
                max_output_tokens=512,
                backoff_base_seconds=0.001,
            )
        assert len(provider.calls) == 1
        summary = await budget.summary()
        assert summary.active_reserved_usd == 0.0
        assert summary.spent_usd == 0.0

    asyncio.run(run())


def test_budget_exhaustion_prevents_model_call() -> None:
    async def run() -> None:
        provider = FakeLLMProvider(
            responses={"SampleSchema": [SampleSchema(answer="should not run")]}
        )
        budget = BudgetManager(cap_usd=0.0001, as_of=date(2027, 1, 1))
        with pytest.raises(BudgetExhaustedError):
            await execute_structured_call(
                provider=provider,
                budget=budget,
                agent_key="judge",
                prompt_version="judge_v1",
                model="gemini-3.8-flash",
                system_instruction="sys",
                prompt="hello",
                schema=SampleSchema,
                max_output_tokens=4096,
            )
        assert len(provider.calls) == 0

    asyncio.run(run())


def test_timeout_and_parallel_cancellation_release_all_reservations() -> None:
    async def run() -> None:
        slow = FakeLLMProvider(
            responses={"SampleSchema": [SampleSchema(answer="a"), SampleSchema(answer="b")]},
            delay_seconds=0.4,
        )
        budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 31))

        t1 = asyncio.create_task(
            execute_structured_call(
                provider=slow,
                budget=budget,
                agent_key="strategist",
                prompt_version="v1",
                model="gemini-3.8-flash",
                system_instruction="s",
                prompt="p",
                schema=SampleSchema,
                max_output_tokens=512,
                timeout_seconds=5.0,
            )
        )
        t2 = asyncio.create_task(
            execute_structured_call(
                provider=slow,
                budget=budget,
                agent_key="financial",
                prompt_version="v1",
                model="gemini-3.8-flash",
                system_instruction="s",
                prompt="p",
                schema=SampleSchema,
                max_output_tokens=512,
                timeout_seconds=5.0,
            )
        )
        await asyncio.sleep(0.05)
        t1.cancel()
        t2.cancel()
        results = await asyncio.gather(t1, t2, return_exceptions=True)
        assert all(isinstance(r, asyncio.CancelledError) for r in results)
        summary = await budget.summary()
        assert summary.active_reserved_usd == 0.0

    asyncio.run(run())
