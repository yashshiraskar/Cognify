import asyncio
from datetime import date

import pytest

from app.llm.budget import BudgetExhaustedError, BudgetManager
from app.llm.pricing import (
    UnknownModelPricingError,
    compute_cost_usd,
    estimate_worst_case_cost_usd,
    get_model_rate,
)
from app.schemas.usage import TokenUsage


def test_gemini_31_flash_lite_pricing_lookup_and_unknown_model() -> None:
    rate = get_model_rate("gemini-3.1-flash-lite", as_of=date(2026, 12, 28))
    assert rate.model_id == "gemini-3.1-flash-lite"
    assert rate.input_usd_per_1m == 0.25
    assert rate.output_usd_per_1m == 1.50
    assert rate.effective_from == date(2026, 1, 1)
    assert rate.effective_until is None

    tokens = TokenUsage(input_tokens=1_000_000, output_tokens=500_000, thinking_tokens=500_000)
    assert compute_cost_usd("gemini-3.1-flash-lite", tokens, as_of=date(2026, 12, 28)) == 1.75
    assert compute_cost_usd("gemini-3.1-flash-lite", tokens, as_of=date(2027, 1, 1)) == 1.75

    est = estimate_worst_case_cost_usd(
        "gemini-3.1-flash-lite",
        estimated_input_tokens=1000,
        max_output_tokens=4000,
        as_of=date(2026, 12, 28),
    )
    assert est == round((1000 / 1e6) * 0.25 + (4000 / 1e6) * 1.50, 8)

    with pytest.raises(UnknownModelPricingError):
        get_model_rate("gemini-unknown-model", as_of=date(2026, 12, 28))


def test_date_aware_standard_pricing_and_thinking_tokens() -> None:
    tokens = TokenUsage(input_tokens=1_000_000, output_tokens=500_000, thinking_tokens=500_000)

    # Flash-Lite constant Standard rates
    assert compute_cost_usd("gemini-3.5-flash-lite", tokens, as_of=date(2026, 12, 31)) == 2.80
    assert compute_cost_usd("gemini-3.5-flash-lite", tokens, as_of=date(2027, 1, 1)) == 2.80

    # 3.8 Flash rate transition on 2027-01-01
    cost_2026 = compute_cost_usd("gemini-3.8-flash", tokens, as_of=date(2026, 12, 31))
    cost_2027 = compute_cost_usd("gemini-3.8-flash", tokens, as_of=date(2027, 1, 1))
    assert cost_2026 == 4.50  # 0.75 + 3.75 (thinking included as output)
    assert cost_2027 == 9.00  # 1.50 + 7.50 (thinking included as output)


def test_worst_case_reservation_covers_max_output_tokens() -> None:
    est = estimate_worst_case_cost_usd(
        "gemini-3.8-flash",
        estimated_input_tokens=1000,
        max_output_tokens=4000,
        as_of=date(2026, 12, 31),
    )
    expected = round((1000 / 1e6) * 0.75 + (4000 / 1e6) * 3.75, 8)
    assert est == expected


def test_concurrent_atomic_reservations_never_exceed_cap() -> None:
    async def run() -> None:
        # Each call reserves ~$0.01575; cap $0.035 allows at most 2 concurrent calls.
        budget = BudgetManager(cap_usd=0.035, as_of=date(2026, 12, 31))

        async def try_reserve(idx: int) -> bool:
            try:
                await budget.reserve(
                    model="gemini-3.8-flash",
                    estimated_input_tokens=1000,
                    max_output_tokens=4000,
                    call_id=f"c{idx}",
                )
                return True
            except BudgetExhaustedError:
                return False

        outcomes = await asyncio.gather(*(try_reserve(i) for i in range(6)))
        assert sum(outcomes) == 2
        summary = await budget.summary()
        assert summary.active_reserved_usd <= 0.035
        assert summary.exhausted is True

        # Releasing unused reservation frees budget accurately.
        await budget.release("c0")
        await budget.settle(
            call_id="c1",
            agent_key="strategist",
            model="gemini-3.8-flash",
            prompt_version="v1",
            attempt=1,
            kind="initial",
            tokens=TokenUsage(input_tokens=500, output_tokens=200, thinking_tokens=100),
            latency_ms=100,
            max_output_tokens=4000,
        )
        final_summary = await budget.summary()
        assert final_summary.active_reserved_usd == 0.0
        assert final_summary.total_thinking_tokens == 100
        assert final_summary.spent_usd > 0

    asyncio.run(run())
