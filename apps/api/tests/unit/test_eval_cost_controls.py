"""Tests for shared evaluation BudgetManager, smoke test, incremental save, and safe resume."""

import asyncio
import json
from datetime import date
from pathlib import Path

import pytest
from evals.run_eval import run_evaluation

from app.agents.runner import run_baseline_pipeline, run_decision_pipeline
from app.core.config import Settings
from app.llm.base import LLMError
from app.llm.budget import BudgetExhaustedError, BudgetManager
from app.llm.fake import FakeLLMProvider
from app.schemas.analysis import AnalysisRequest, PlanOutput
from app.schemas.evidence import Assumption, Claim, Objection, ObjectionRuling, ResearchOutput
from app.schemas.report import (
    BaselineOutput,
    DevilsAdvocateOutput,
    FinancialLLMOutput,
    JudgeOutput,
    StrategistOutput,
    StrategyOption,
)
from app.schemas.usage import TokenUsage
from app.tools.search import HonestEmptySearchTool


def _make_handler(*, fail_on_schema_call: dict[str, int] | None = None):
    seen: dict[str, int] = {}

    def handler(req, schema, idx):
        name = schema.__name__
        count = seen.get(name, 0)
        seen[name] = count + 1
        if fail_on_schema_call and fail_on_schema_call.get(name) == count:
            raise LLMError("injected failure", code="injected_err")

        if name == "PlanOutput":
            return PlanOutput(
                decision_summary="Compare options carefully.",
                sub_questions=["What are the risks?"],
                search_queries=["benchmarks"],
                evaluation_criteria=["Cost", "Risk"],
                needs_financial=True,
                financial_focus="Burn comparison",
            )
        if name == "ResearchOutput":
            return ResearchOutput(
                findings_summary="Synthesized synthetic evidence.",
                key_facts=[
                    Claim(
                        id="R1",
                        text="Synthetic benchmark fact.",
                        claim_type="source-cited",
                        source_ids=["SYN-1A"],
                        is_key_claim=True,
                    )
                ],
            )
        if name == "FinancialLLMOutput":
            return FinancialLLMOutput(summary="Financial inputs proposed.")
        if name == "StrategistOutput":
            return StrategistOutput(
                summary="Two paths framed.",
                options=[
                    StrategyOption(id="a", title="Option A", summary="Conservative"),
                    StrategyOption(id="b", title="Option B", summary="Aggressive"),
                ],
                claims=[Claim(id="C1", text="Assumption.", claim_type="assumption")],
            )
        if name == "DevilsAdvocateOutput":
            return DevilsAdvocateOutput(
                summary="Low objection.",
                objections=[
                    Objection(
                        id="O1",
                        target_claim_id="C1",
                        argument="Verify downside.",
                        severity="low",
                        status="open",
                    )
                ],
            )
        if name == "JudgeOutput":
            return JudgeOutput(
                summary="Judge summary.",
                recommendation="Choose Option A.",
                recommended_option_id="a",
                rationale="Lower downside risk.",
                options=[
                    StrategyOption(id="a", title="Option A", summary="Conservative"),
                    StrategyOption(id="b", title="Option B", summary="Aggressive"),
                ],
                claims=[
                    Claim(
                        id="C1",
                        text="Key assumption.",
                        claim_type="assumption",
                        is_key_claim=True,
                    )
                ],
                rulings=[
                    ObjectionRuling(
                        objection_id="O1",
                        target_claim_id="C1",
                        severity="low",
                        status="addressed",
                        ruling="Noted.",
                    )
                ],
                would_change_if=["Evidence reverses cost ratio."],
                limitations=["Synthetic test fixture."],
                assumptions=[
                    Assumption(
                        id="A1",
                        text="Key operational assumption holds.",
                        impact_if_wrong="Changes optimal option.",
                        severity="medium",
                    )
                ],
                missing_evidence=["Primary operational data missing."],
            )
        if name == "BaselineOutput":
            return BaselineOutput(
                summary="Baseline summary.",
                recommendation="Choose Option A.",
                recommended_option_id="a",
                rationale="Simpler path.",
                options=[
                    StrategyOption(id="a", title="Option A", summary="Conservative"),
                    StrategyOption(id="b", title="Option B", summary="Aggressive"),
                ],
                claims=[
                    Claim(
                        id="B1",
                        text="Key baseline assumption.",
                        claim_type="assumption",
                        is_key_claim=True,
                    )
                ],
                would_change_if=["New evidence arrives."],
                limitations=["Synthetic test fixture."],
            )
        raise RuntimeError(f"Unexpected schema {name}")

    return handler


def test_eval_total_cap_default_and_shared_budget_across_baseline_and_graph(
    tmp_path: Path,
) -> None:
    cfg = Settings()
    assert cfg.eval_total_cap_usd == 2.50
    assert cfg.run_cost_cap_usd == 0.50

    shared = BudgetManager(cap_usd=cfg.eval_total_cap_usd, as_of=date(2026, 12, 28))
    provider = FakeLLMProvider(
        handler=_make_handler(),
        default_tokens=TokenUsage(input_tokens=500, output_tokens=300, thinking_tokens=100),
    )
    out = asyncio.run(
        run_evaluation(
            provider=provider,
            settings=cfg,
            case_ids=["case_01", "case_02"],
            budget_manager=shared,
            output_dir=tmp_path / "blind",
            private_dir=tmp_path / "private",
            pricing_date=date(2026, 12, 28),
            requests_per_minute=1_000_000.0,
        )
    )
    assert out["bundle"]["run_status"] == "completed"
    assert out["bundle"]["case_count"] == 2

    # All baseline + graph calls across BOTH cases live in the ONE shared BudgetManager.
    base_records = sum(len(c["baseline"]["usage_records"]) for c in out["bundle"]["cases"])
    graph_records = sum(len(c["graph"]["usage_records"]) for c in out["bundle"]["cases"])
    assert len(shared.records) == base_records + graph_records
    assert out["budget_summary"]["cap_usd"] == 2.50
    assert out["budget_summary"]["total_thinking_tokens"] == len(shared.records) * 100

    # Cumulative cost is strictly non-decreasing and every record captures reservation + actuals.
    prev = 0.0
    for rec in shared.records:
        assert rec.reserved_usd > 0
        assert rec.actual_cost_usd > 0
        assert rec.cumulative_spent_usd >= prev
        prev = rec.cumulative_spent_usd
    assert round(prev, 8) == out["budget_summary"]["spent_usd"]


def test_one_case_smoke_test_uses_identical_eval_pipeline(tmp_path: Path) -> None:
    provider = FakeLLMProvider(handler=_make_handler())
    blind_dir = tmp_path / "smoke_blind"
    priv_dir = tmp_path / "smoke_private"

    res = asyncio.run(
        run_evaluation(
            provider=provider,
            settings=Settings(),
            case_ids=["case_01"],
            output_dir=blind_dir,
            private_dir=priv_dir,
            pricing_date=date(2026, 12, 28),
            requests_per_minute=1_000_000.0,
        )
    )
    assert res["bundle"]["selected_case_ids"] == ["case_01"]
    assert res["bundle"]["case_count"] == 1
    assert res["bundle"]["depth"] == "standard"
    assert all(req.model == "gemini-3.8-flash" for req, _ in provider.calls)
    assert (blind_dir / "blind_packet.md").exists()
    assert not (blind_dir / "private_identity_mapping.json").exists()
    assert (priv_dir / "private_identity_mapping.json").exists()
    assert (priv_dir / "audit_raw_results.json").exists()


def test_global_cap_exhaustion_stops_eval_and_preserves_completed_cases(tmp_path: Path) -> None:
    blind_dir = tmp_path / "blind"
    priv_dir = tmp_path / "private"
    # High enough for baseline + graph of case_01 (~$0.03-0.05 reserved), too small for case_02.
    provider = FakeLLMProvider(
        handler=_make_handler(),
        default_tokens=TokenUsage(input_tokens=40_000, output_tokens=3_000, thinking_tokens=500),
    )
    with pytest.raises(BudgetExhaustedError):
        asyncio.run(
            run_evaluation(
                provider=provider,
                settings=Settings(),
                case_ids=["case_01", "case_02"],
                total_cap_usd=0.06,
                output_dir=blind_dir,
                private_dir=priv_dir,
                pricing_date=date(2026, 12, 28),
                requests_per_minute=1_000_000.0,
            )
        )
    saved = json.loads((priv_dir / "audit_raw_results.json").read_text(encoding="utf-8"))
    assert saved["run_status"] == "budget_exhausted"
    assert saved["failed_case_id"] is not None
    assert saved["budget_summary"]["exhausted"] is True


def test_incremental_save_and_safe_resume_skips_completed_cases(tmp_path: Path) -> None:
    blind_dir = tmp_path / "blind"
    priv_dir = tmp_path / "private"

    # First run: case_01 succeeds, case_02 fails at JudgeOutput (2nd Judge call).
    failing_provider = FakeLLMProvider(
        handler=_make_handler(fail_on_schema_call={"JudgeOutput": 1}),
        default_tokens=TokenUsage(input_tokens=400, output_tokens=200, thinking_tokens=50),
    )
    with pytest.raises(LLMError):
        asyncio.run(
            run_evaluation(
                provider=failing_provider,
                settings=Settings(),
                case_ids=["case_01", "case_02"],
                output_dir=blind_dir,
                private_dir=priv_dir,
                pricing_date=date(2026, 12, 28),
                requests_per_minute=1_000_000.0,
            )
        )

    # case_01 MUST already be persisted incrementally.
    partial = json.loads((priv_dir / "audit_raw_results.json").read_text(encoding="utf-8"))
    assert partial["run_status"] == "failed"
    assert partial["completed_case_ids"] == ["case_01"]
    assert partial["failed_case_id"] == "case_02"
    spend_after_partial = partial["budget_summary"]["spent_usd"]
    assert spend_after_partial > 0

    # Resume run: case_01 MUST NOT be rerun; prior spend MUST remain charged against cap.
    resume_provider = FakeLLMProvider(
        handler=_make_handler(),
        default_tokens=TokenUsage(input_tokens=400, output_tokens=200, thinking_tokens=50),
    )
    resumed = asyncio.run(
        run_evaluation(
            provider=resume_provider,
            settings=Settings(),
            case_ids=["case_01", "case_02"],
            output_dir=blind_dir,
            private_dir=priv_dir,
            pricing_date=date(2026, 12, 28),
            requests_per_minute=1_000_000.0,
        )
    )
    assert resumed["bundle"]["run_status"] == "completed"
    assert resumed["bundle"]["skipped_case_ids"] == ["case_01"]
    assert resumed["bundle"]["completed_case_ids"] == ["case_01", "case_02"]
    # Only ONE BaselineOutput call happened during resume (for case_02 only!).
    baseline_calls = [s for _, s in resume_provider.calls if s == "BaselineOutput"]
    assert len(baseline_calls) == 1
    assert resumed["budget_summary"]["spent_usd"] > spend_after_partial

    # Explicit rerun_completed=True reruns case_01 and keeps old spend in global cap.
    rerun_provider = FakeLLMProvider(
        handler=_make_handler(),
        default_tokens=TokenUsage(input_tokens=400, output_tokens=200, thinking_tokens=50),
    )
    rerun = asyncio.run(
        run_evaluation(
            provider=rerun_provider,
            settings=Settings(),
            case_ids=["case_01"],
            rerun_completed=True,
            output_dir=blind_dir,
            private_dir=priv_dir,
            pricing_date=date(2026, 12, 28),
            requests_per_minute=1_000_000.0,
        )
    )
    assert rerun["bundle"]["skipped_case_ids"] == []
    assert len([s for _, s in rerun_provider.calls if s == "BaselineOutput"]) == 1
    assert rerun["budget_summary"]["spent_usd"] > resumed["budget_summary"]["spent_usd"]


def test_parallel_calls_cannot_exceed_global_budget_cap() -> None:
    async def run() -> None:
        # Cap allows at most 1 reservation of ~$0.015+, blocking the second parallel branch.
        budget = BudgetManager(cap_usd=0.02, as_of=date(2026, 12, 28))

        async def try_reserve(idx: int) -> bool:
            try:
                await budget.reserve(
                    model="gemini-3.8-flash",
                    estimated_input_tokens=1500,
                    max_output_tokens=4000,
                    call_id=f"p{idx}",
                )
                return True
            except BudgetExhaustedError:
                return False

        results = await asyncio.gather(*(try_reserve(i) for i in range(5)))
        assert sum(results) == 1
        summary = await budget.summary()
        assert summary.active_reserved_usd <= 0.02
        assert summary.exhausted is True

    asyncio.run(run())


def test_normal_non_eval_runs_keep_independent_050_budgets() -> None:
    req = AnalysisRequest(
        question="Should our team raise a seed extension now or cut burn first?",
        category="financial",
        depth="standard",
    )
    provider = FakeLLMProvider(handler=_make_handler())
    cfg = Settings()

    _b, base_summary, _ = asyncio.run(
        run_baseline_pipeline(
            req,
            provider=provider,
            search_tool=HonestEmptySearchTool(),
            settings=cfg,
            mode="normal",
        )
    )
    graph_res = asyncio.run(
        run_decision_pipeline(
            req,
            provider=provider,
            search_tool=HonestEmptySearchTool(),
            settings=cfg,
            mode="normal",
        )
    )
    assert base_summary.cap_usd == 0.50
    assert graph_res.budget_summary.cap_usd == 0.50
    # Independent budgets mean graph does not include baseline's call count.
    assert graph_res.budget_summary.call_count >= 4
    assert base_summary.call_count == 1
