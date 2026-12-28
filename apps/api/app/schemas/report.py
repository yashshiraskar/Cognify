from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ConfidenceLevel
from app.schemas.evidence import (
    Assumption,
    Claim,
    EvidenceItem,
    Objection,
    ObjectionRuling,
    ResearchStatus,
    RiskOpportunity,
)


class FinancialScenarioInput(BaseModel):
    """Structured inputs proposed by the LLM. Arithmetic executes solely in Python."""

    name: str = Field(min_length=2, max_length=100)
    cash_on_hand_usd: float = Field(ge=0)
    monthly_revenue_usd: float = Field(ge=0)
    monthly_expenses_usd: float = Field(ge=0)
    upfront_cost_usd: float = Field(default=0, ge=0)
    expected_monthly_gain_usd: float = Field(default=0, ge=0)
    monthly_cost_reduction_usd: float = Field(default=0, ge=0)
    horizon_months: int = Field(default=12, ge=1, le=120)
    source_ids: list[str] = Field(default_factory=list, max_length=6)
    assumptions: list[str] = Field(default_factory=list, max_length=6)


class FinancialCalculationResult(BaseModel):
    """Deterministic Python-computed metrics for a scenario."""

    name: str
    monthly_net_burn_usd: float
    post_change_monthly_net_usd: float
    runway_months: float | None
    horizon_net_cashflow_usd: float
    payback_months: float | None
    roi_percent: float | None
    is_profitable: bool
    formula_note: str = "Computed deterministically in Python from model-proposed inputs."


class FinancialLLMOutput(BaseModel):
    """Raw structured output returned by the Financial Analyst LLM call."""

    summary: str = Field(min_length=5, max_length=700)
    scenarios: list[FinancialScenarioInput] = Field(default_factory=list, max_length=5)
    claims: list[Claim] = Field(default_factory=list, max_length=12)
    assumptions: list[Assumption] = Field(default_factory=list, max_length=8)
    risks: list[RiskOpportunity] = Field(default_factory=list, max_length=8)


class StrategyOption(BaseModel):
    id: str = Field(min_length=1, max_length=24)
    title: str = Field(min_length=3, max_length=140)
    summary: str = Field(min_length=5, max_length=500)
    pros: list[str] = Field(default_factory=list, max_length=6)
    cons: list[str] = Field(default_factory=list, max_length=6)
    reversibility: Literal["low", "medium", "high"] = "medium"
    time_horizon: str = Field(default="", max_length=80)
    estimated_effort: str = Field(default="", max_length=100)
    source_ids: list[str] = Field(default_factory=list, max_length=8)


class StrategistOutput(BaseModel):
    summary: str = Field(min_length=5, max_length=700)
    options: list[StrategyOption] = Field(min_length=2, max_length=6)
    claims: list[Claim] = Field(default_factory=list, max_length=15)
    assumptions: list[Assumption] = Field(default_factory=list, max_length=8)
    risks_and_opportunities: list[RiskOpportunity] = Field(default_factory=list, max_length=10)
    false_premise_notes: list[str] = Field(default_factory=list, max_length=6)


class DevilsAdvocateOutput(BaseModel):
    summary: str = Field(min_length=5, max_length=600)
    objections: list[Objection] = Field(default_factory=list, max_length=12)
    missing_evidence: list[str] = Field(default_factory=list, max_length=8)
    blind_spots: list[str] = Field(default_factory=list, max_length=8)
    false_premise_challenges: list[str] = Field(default_factory=list, max_length=6)


class RevisionOutput(BaseModel):
    """Single bounded revision addressing high-severity objections."""

    summary: str = Field(min_length=5, max_length=600)
    revised_claims: list[Claim] = Field(default_factory=list, max_length=15)
    addressed_objection_ids: list[str] = Field(default_factory=list, max_length=12)
    remaining_gaps: list[str] = Field(default_factory=list, max_length=8)


class CriterionScore(BaseModel):
    criterion: str = Field(min_length=2, max_length=120)
    option_id: str = Field(min_length=1, max_length=24)
    assessment: str = Field(min_length=3, max_length=300)
    rating: Literal["strong", "moderate", "weak", "uncertain"] = "uncertain"


class NotApplicableNote(BaseModel):
    """Explicit explanation when a Judge category is genuinely not applicable."""

    category: Literal["assumptions", "risks_and_opportunities", "missing_evidence"]
    reason: str = Field(min_length=5, max_length=400)

    @field_validator("reason")
    @classmethod
    def _validate_reason_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 5:
            raise ValueError("reason must contain at least 5 non-whitespace characters.")
        return stripped


class JudgeOutput(BaseModel):
    """Judge synthesis before deterministic code verification & confidence scoring."""

    summary: str = Field(min_length=10, max_length=900)
    recommendation: str = Field(min_length=10, max_length=1000)
    recommended_option_id: str | None = Field(default=None, max_length=24)
    rationale: str = Field(min_length=10, max_length=1200)
    options: list[StrategyOption] = Field(min_length=2, max_length=6)
    comparison: list[CriterionScore] = Field(default_factory=list, max_length=36)
    claims: list[Claim] = Field(default_factory=list, max_length=25)
    assumptions: list[Assumption] = Field(default_factory=list, max_length=12)
    risks_and_opportunities: list[RiskOpportunity] = Field(default_factory=list, max_length=14)
    rulings: list[ObjectionRuling] = Field(default_factory=list, max_length=15)
    would_change_if: list[str] = Field(min_length=1, max_length=8)
    limitations: list[str] = Field(min_length=1, max_length=10)
    missing_evidence: list[str] = Field(default_factory=list, max_length=10)
    not_applicable_notes: list[NotApplicableNote] = Field(default_factory=list, max_length=3)


class BaselineOutput(BaseModel):
    """Single-prompt baseline output mapped onto the same report structure for fair comparison."""

    summary: str = Field(min_length=10, max_length=900)
    recommendation: str = Field(min_length=10, max_length=1000)
    recommended_option_id: str | None = Field(default=None, max_length=24)
    rationale: str = Field(min_length=10, max_length=1200)
    options: list[StrategyOption] = Field(min_length=2, max_length=6)
    comparison: list[CriterionScore] = Field(default_factory=list, max_length=36)
    claims: list[Claim] = Field(default_factory=list, max_length=25)
    assumptions: list[Assumption] = Field(default_factory=list, max_length=12)
    risks_and_opportunities: list[RiskOpportunity] = Field(default_factory=list, max_length=14)
    would_change_if: list[str] = Field(min_length=1, max_length=8)
    limitations: list[str] = Field(min_length=1, max_length=10)
    missing_evidence: list[str] = Field(default_factory=list, max_length=10)


class ConfidenceBreakdown(BaseModel):
    level: ConfidenceLevel
    research_status: ResearchStatus
    total_key_claims: int
    sourced_key_claims: int
    sourced_ratio: float
    unresolved_high_objections: int
    unresolved_medium_objections: int
    reasons: list[str] = Field(default_factory=list)


class DecisionReport(BaseModel):
    """Final verified decision report (schema_version=1)."""

    schema_version: int = 1
    summary: str
    recommendation: str
    recommended_option_id: str | None = None
    rationale: str
    options: list[StrategyOption]
    comparison: list[CriterionScore] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    assumptions: list[Assumption] = Field(default_factory=list)
    risks_and_opportunities: list[RiskOpportunity] = Field(default_factory=list)
    conflicts: list[ObjectionRuling] = Field(default_factory=list)
    financial_results: list[FinancialCalculationResult] = Field(default_factory=list)
    would_change_if: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    sources: list[EvidenceItem] = Field(default_factory=list)
    confidence: ConfidenceBreakdown
    degraded: bool = False
    errors: list[str] = Field(default_factory=list)
    rejected_citations: list[str] = Field(default_factory=list)
    downgraded_claim_ids: list[str] = Field(default_factory=list)
    revision_count: int = 0
    is_synthetic_evidence: bool = False
    not_applicable_notes: list[NotApplicableNote] = Field(default_factory=list)
