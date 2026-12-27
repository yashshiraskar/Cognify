"""Pure Python financial calculator tool.

The LLM proposes structured inputs (FinancialScenarioInput); Python computes
all metrics deterministically to prevent unreliable LLM arithmetic.
"""

from app.schemas.report import FinancialCalculationResult, FinancialScenarioInput


def calculate_scenario(scenario: FinancialScenarioInput) -> FinancialCalculationResult:
    monthly_net_burn = scenario.monthly_expenses_usd - scenario.monthly_revenue_usd
    post_change_net = (scenario.monthly_revenue_usd + scenario.expected_monthly_gain_usd) - (
        scenario.monthly_expenses_usd - scenario.monthly_cost_reduction_usd
    )

    if post_change_net < 0:
        available_cash = max(scenario.cash_on_hand_usd - scenario.upfront_cost_usd, 0.0)
        runway_months: float | None = round(available_cash / abs(post_change_net), 2)
    else:
        runway_months = None  # Self-sustaining / non-burning under these inputs

    horizon_net = round(
        (post_change_net * scenario.horizon_months) - scenario.upfront_cost_usd,
        2,
    )

    monthly_benefit = scenario.expected_monthly_gain_usd + scenario.monthly_cost_reduction_usd
    if scenario.upfront_cost_usd > 0 and monthly_benefit > 0:
        payback_months: float | None = round(scenario.upfront_cost_usd / monthly_benefit, 2)
    else:
        payback_months = None

    if scenario.upfront_cost_usd > 0:
        total_benefit = monthly_benefit * scenario.horizon_months
        roi_percent: float | None = round(
            ((total_benefit - scenario.upfront_cost_usd) / scenario.upfront_cost_usd) * 100.0,
            2,
        )
    else:
        roi_percent = None

    return FinancialCalculationResult(
        name=scenario.name,
        monthly_net_burn_usd=round(monthly_net_burn, 2),
        post_change_monthly_net_usd=round(post_change_net, 2),
        runway_months=runway_months,
        horizon_net_cashflow_usd=horizon_net,
        payback_months=payback_months,
        roi_percent=roi_percent,
        is_profitable=post_change_net >= 0,
    )


def calculate_scenarios(
    scenarios: list[FinancialScenarioInput],
) -> list[FinancialCalculationResult]:
    return [calculate_scenario(s) for s in scenarios]
