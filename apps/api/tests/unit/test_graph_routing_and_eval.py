import asyncio
import json
from pathlib import Path

from evals.blind import (
    aggregate_blind_scores,
    verify_rubric_frozen,
)
from evals.run_eval import (
    DEFAULT_RUBRIC_LOCK,
    DEFAULT_RUBRIC_PATH,
    run_evaluation,
)

from app.agents.runner import run_decision_pipeline
from app.core.config import Settings
from app.llm.fake import FakeLLMProvider
from app.schemas.analysis import AnalysisRequest, PlanOutput
from app.schemas.evidence import Assumption, Claim, Objection, ObjectionRuling, ResearchOutput
from app.schemas.report import (
    BaselineOutput,
    DevilsAdvocateOutput,
    FinancialLLMOutput,
    FinancialScenarioInput,
    JudgeOutput,
    RevisionOutput,
    StrategistOutput,
    StrategyOption,
)
from app.tools.search import HonestEmptySearchTool

REPO_ROOT = Path(__file__).resolve().parents[4]


def _make_fake_handler(
    *,
    needs_financial: bool = True,
    high_objection: bool = True,
    include_rulings: bool = True,
):
    def handler(request, schema, idx):
        name = schema.__name__
        if name == "PlanOutput":
            return PlanOutput(
                decision_summary="Evaluate options rigorously under stated constraints.",
                sub_questions=["What are the main trade-offs?"],
                search_queries=["SaaS runway benchmarks"],
                evaluation_criteria=["Cost", "Risk"],
                needs_financial=needs_financial,
                financial_focus="Runway and burn comparison" if needs_financial else "",
            )
        if name == "ResearchOutput":
            return ResearchOutput(
                findings_summary="Synthesized supplied synthetic evidence only.",
                key_facts=[
                    Claim(
                        id="C1",
                        text="Synthetic fact from fixture.",
                        claim_type="source-cited",
                        source_ids=[],
                        is_key_claim=True,
                    )
                ],
                evidence_gaps=["Real-world data not fetched."],
            )
        if name == "FinancialLLMOutput":
            return FinancialLLMOutput(
                summary="Model proposes baseline burn inputs.",
                scenarios=[
                    FinancialScenarioInput(
                        name="Base",
                        cash_on_hand_usd=600_000,
                        monthly_revenue_usd=40_000,
                        monthly_expenses_usd=90_000,
                        horizon_months=12,
                    )
                ],
                claims=[
                    Claim(
                        id="CF1",
                        text="Estimated monthly burn is $50k.",
                        claim_type="estimate",
                        is_key_claim=False,
                    )
                ],
            )
        if name == "StrategistOutput":
            return StrategistOutput(
                summary="Two strategic paths framed.",
                options=[
                    StrategyOption(id="opt_a", title="Path A", summary="Conservative option"),
                    StrategyOption(id="opt_b", title="Path B", summary="Aggressive option"),
                ],
                claims=[
                    Claim(
                        id="CS1",
                        text="Conservative path preserves optionality.",
                        claim_type="opinion",
                        is_key_claim=False,
                    )
                ],
            )
        if name == "DevilsAdvocateOutput":
            return DevilsAdvocateOutput(
                summary="Stress test complete.",
                objections=[
                    Objection(
                        id="O1",
                        target_claim_id="C1" if "C1" in request.prompt else "CS1",
                        argument="Check key premise.",
                        severity="high" if high_objection else "low",
                        status="open",
                    )
                ],
            )
        if name == "RevisionOutput":
            return RevisionOutput(
                summary="Tightened claim C1 to assumption.",
                revised_claims=[
                    Claim(
                        id="C1",
                        text="Revised claim without fake cite.",
                        claim_type="assumption",
                        is_key_claim=True,
                    )
                ],
                addressed_objection_ids=["O1"],
            )
        if name == "JudgeOutput":
            return JudgeOutput(
                summary="Balanced synthesis.",
                recommendation="Choose Path A until key gaps close.",
                recommended_option_id="opt_a",
                rationale="Lower downside risk given missing evidence.",
                options=[
                    StrategyOption(id="opt_a", title="Path A", summary="Conservative option"),
                    StrategyOption(id="opt_b", title="Path B", summary="Aggressive option"),
                ],
                claims=[
                    Claim(
                        id="C1",
                        text="Key assumption drives recommendation.",
                        claim_type="assumption",
                        is_key_claim=True,
                    )
                ],
                rulings=(
                    [
                        ObjectionRuling(
                            objection_id="O1",
                            target_claim_id="C1",
                            severity="high" if high_objection else "low",
                            status="addressed",
                            ruling="Addressed by downgrading claim.",
                        )
                    ]
                    if include_rulings
                    else []
                ),
                would_change_if=["Verified data reverses cost ratio."],
                limitations=["No live search used."],
                assumptions=[
                    Assumption(
                        id="A1",
                        text="Key market assumption holds.",
                        impact_if_wrong="Alters cost-benefit ratio.",
                        severity="medium",
                    )
                ],
                missing_evidence=["Independent market benchmark missing."],
            )
        if name == "BaselineOutput":
            return BaselineOutput(
                summary="Single-prompt synthesis.",
                recommendation="Choose Path A provisionally.",
                recommended_option_id="opt_a",
                rationale="Simpler reversible path.",
                options=[
                    StrategyOption(id="opt_a", title="Path A", summary="Conservative option"),
                    StrategyOption(id="opt_b", title="Path B", summary="Aggressive option"),
                ],
                claims=[
                    Claim(
                        id="B1",
                        text="Key baseline assumption.",
                        claim_type="assumption",
                        is_key_claim=True,
                    )
                ],
                would_change_if=["New empirical data arrives."],
                limitations=["Single-pass estimate."],
            )
        raise RuntimeError(f"Unexpected schema {name}")

    return handler


def test_normal_mode_uses_flash_lite_for_planner_and_max_one_revision() -> None:
    provider = FakeLLMProvider(
        handler=_make_fake_handler(needs_financial=True, high_objection=True)
    )
    settings = Settings()
    req = AnalysisRequest(
        question="Should we launch a second cloud region in Frankfurt now or wait?",
        category="business",
        depth="standard",
    )
    res = asyncio.run(
        run_decision_pipeline(
            req,
            provider=provider,
            search_tool=HonestEmptySearchTool(),
            settings=settings,
            mode="normal",
        )
    )
    assert res.report.revision_count == 1
    assert res.report.confidence.level == "low"  # HonestEmptySearchTool -> unavailable -> low
    assert len(res.report.financial_results) == 1
    planner_call = [r for r, s in provider.calls if s == "PlanOutput"][0]
    judge_call = [r for r, s in provider.calls if s == "JudgeOutput"][0]
    assert planner_call.model == "gemini-3.5-flash-lite"
    assert judge_call.model == "gemini-3.8-flash"
    assert all(r.max_output_tokens > 0 for r, _ in provider.calls)


def test_quick_mode_skips_financial_devils_advocate_and_revision() -> None:
    provider = FakeLLMProvider(
        handler=_make_fake_handler(
            needs_financial=True,
            high_objection=True,
            include_rulings=False,
        )
    )
    req = AnalysisRequest(
        question="Should we rebuild onboarding wizard or build SSO first this quarter?",
        category="product",
        depth="quick",
    )
    res = asyncio.run(
        run_decision_pipeline(
            req,
            provider=provider,
            search_tool=HonestEmptySearchTool(),
            mode="normal",
        )
    )
    called_schemas = {s for _, s in provider.calls}
    assert "FinancialLLMOutput" not in called_schemas
    assert "DevilsAdvocateOutput" not in called_schemas
    assert "RevisionOutput" not in called_schemas
    assert res.report.revision_count == 0


def test_eval_pipeline_fairness_blind_anonymization_and_rubric_freeze() -> None:
    # 1. Rubric hash lock passes
    sha = verify_rubric_frozen(DEFAULT_RUBRIC_PATH, DEFAULT_RUBRIC_LOCK)
    assert len(sha) == 64

    # 2. Run all 10 cases offline using FakeLLMProvider
    provider = FakeLLMProvider(
        handler=_make_fake_handler(needs_financial=False, high_objection=False)
    )
    settings = Settings()
    out1 = asyncio.run(
        run_evaluation(
            provider=provider,
            settings=settings,
            seed=42,
            requests_per_minute=1_000_000.0,
        )
    )
    out2 = asyncio.run(
        run_evaluation(
            provider=provider,
            settings=settings,
            seed=42,
            requests_per_minute=1_000_000.0,
        )
    )

    # Every single call across ALL 10 cases (including Planner & Baseline) used gemini-3.8-flash
    assert all(req.model == "gemini-3.8-flash" for req, _ in provider.calls)
    assert out1["bundle"]["case_count"] == 10
    assert out1["bundle"]["depth"] == "standard"
    assert out1["secret_mapping"] == out2["secret_mapping"]  # Reproducible shuffle

    # Blind output strips ALL forbidden system-identifying metadata and computed confidence
    blind_str = json.dumps(out1["blind_packet"]).lower()
    for forbidden in (
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "conflicts",
        "execution_log",
        "revision_count",
        "devils_advocate",
        "confidence",
        "cost_usd",
        "latency_ms",
        "baseline",
        "graph",
    ):
        assert f'"{forbidden}"' not in blind_str

    # 3. Verify honest gate aggregation (ties & baseline 5s never count as wins)
    scores = [
        {
            "case_id": f"case_{i:02d}",
            "A": {"risk_coverage": 4, "assumption_handling": 5, "citation_integrity": 4},
            "B": {"risk_coverage": 3, "assumption_handling": 5, "citation_integrity": 4},
        }
        for i in range(1, 11)
    ]
    agg = aggregate_blind_scores(case_scores=scores, mapping=out1["secret_mapping"])
    assert agg["dimensions"]["assumption_handling"]["baseline_score_5_count"] > 0
    assert agg["gate_status"] == "NOT_MET"
