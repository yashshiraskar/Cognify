from app.schemas.report import FinancialScenarioInput
from app.tools.calculator import calculate_scenario


def test_calculator_runway_and_cost_reduction() -> None:
    result = calculate_scenario(
        FinancialScenarioInput(
            name="Trim burn",
            cash_on_hand_usd=1_050_000,
            monthly_revenue_usd=50_000,
            monthly_expenses_usd=135_000,
            monthly_cost_reduction_usd=26_000,
            horizon_months=12,
        )
    )
    assert result.monthly_net_burn_usd == 85_000.0
    assert result.post_change_monthly_net_usd == -59_000.0
    assert result.runway_months == 17.8
    assert result.is_profitable is False
    assert result.payback_months is None
    assert result.roi_percent is None


def test_calculator_profitable_payback_and_roi() -> None:
    result = calculate_scenario(
        FinancialScenarioInput(
            name="Automate compliance",
            cash_on_hand_usd=500_000,
            monthly_revenue_usd=100_000,
            monthly_expenses_usd=95_000,
            upfront_cost_usd=24_000,
            expected_monthly_gain_usd=6_000,
            horizon_months=12,
        )
    )
    assert result.is_profitable is True
    assert result.runway_months is None
    assert result.payback_months == 4.0
    assert result.roi_percent == 200.0
