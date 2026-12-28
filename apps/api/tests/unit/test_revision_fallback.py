"""Tests for graceful LLMError handling and cancellation propagation in run_revision."""

import asyncio
from datetime import date

import pytest

from app.agents.nodes._helpers import AgentRuntime
from app.agents.nodes.revision import run_revision
from app.agents.runner import run_decision_pipeline
from app.core.config import Settings
from app.llm.base import LLMError
from app.llm.budget import BudgetManager
from app.llm.fake import FakeLLMProvider
from app.schemas.analysis import AnalysisRequest, PlanOutput
from app.schemas.evidence import (
    Assumption,
    Claim,
    EvidenceItem,
    EvidencePack,
    Objection,
    ObjectionRuling,
    ResearchOutput,
)
from app.schemas.report import (
    DevilsAdvocateOutput,
    FinancialLLMOutput,
    FinancialScenarioInput,
    JudgeOutput,
    StrategistOutput,
    StrategyOption,
)
from app.tools.search import HonestEmptySearchTool


def _pack() -> EvidencePack:
    return EvidencePack(
        status="fixture",
        items=[
            EvidenceItem(
                source_id="SYN-1A",
                title="[SYNTHETIC] Fixture",
                excerpt="Synthetic benchmark.",
                provenance="synthetic-eval-fixture",
                is_synthetic=True,
            )
        ],
        disclosure="SYNTHETIC TEST EVIDENCE.",
        is_synthetic=True,
        gaps=[],
    )


def _request() -> AnalysisRequest:
    return AnalysisRequest(
        question="Should our team raise a seed extension now or cut burn to extend runway?",
        category="financial",
        depth="standard",
    )


def _da_output() -> DevilsAdvocateOutput:
    return DevilsAdvocateOutput(
        summary="One high objection raised.",
        objections=[
            Objection(
                id="O1",
                target_claim_id="C1",
                argument="Verify pilot conversion assumption.",
                severity="high",
                status="open",
            )
        ],
    )


def test_run_revision_skips_gracefully_on_llm_error() -> None:
    def handler(req, schema, idx):
        raise LLMError("schema failure after repair", code="schema_validation_failed")

    runtime = AgentRuntime(
        provider=FakeLLMProvider(handler=handler),
        budget=BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 31)),
        search_tool=HonestEmptySearchTool(),
        settings=Settings(),
    )
    out = asyncio.run(
        run_revision(
            {
                "request": _request(),
                "mode": "normal",
                "evidence_pack": _pack(),
                "devils_advocate": _da_output(),
                "revision_count": 0,
            },
            runtime,
        )
    )
    assert "revision" not in out
    assert out["revision_count"] == 0
    assert out["degraded_flags"] == ["revision_skipped_llm_error"]
    assert out["errors"] == ["revision_skipped: schema_validation_failed"]
    assert out["execution_log"][0]["status"] == "skipped"
    assert out["execution_log"][0]["error_code"] == "schema_validation_failed"


def test_run_revision_propagates_cancelled_error() -> None:
    class CancellingProvider(FakeLLMProvider):
        async def generate_json(self, request, schema):
            raise asyncio.CancelledError()

    budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 31))
    runtime = AgentRuntime(
        provider=CancellingProvider(),
        budget=budget,
        search_tool=HonestEmptySearchTool(),
        settings=Settings(),
    )

    async def run() -> None:
        with pytest.raises(asyncio.CancelledError):
            await run_revision(
                {
                    "request": _request(),
                    "mode": "normal",
                    "evidence_pack": _pack(),
                    "devils_advocate": _da_output(),
                    "revision_count": 0,
                },
                runtime,
            )
        summary = await budget.summary()
        assert summary.active_reserved_usd == 0.0

    asyncio.run(run())


def test_compiled_graph_completes_when_revision_raises_llm_error() -> None:
    def handler(req, schema, idx):
        name = schema.__name__
        if name == "PlanOutput":
            return PlanOutput(
                decision_summary="Compare raise vs cut burn.",
                sub_questions=["Runway impact?"],
                search_queries=["runway"],
                evaluation_criteria=["Cost", "Risk"],
                needs_financial=True,
                financial_focus="Runway",
            )
        if name == "ResearchOutput":
            return ResearchOutput(
                findings_summary="Synthesized synthetic evidence.",
                key_facts=[
                    Claim(
                        id="C1",
                        text="Benchmark fact.",
                        claim_type="source-cited",
                        source_ids=["SYN-1A"],
                        is_key_claim=True,
                    )
                ],
            )
        if name == "FinancialLLMOutput":
            return FinancialLLMOutput(
                summary="Burn inputs.",
                scenarios=[
                    FinancialScenarioInput(
                        name="Cut burn",
                        cash_on_hand_usd=600_000,
                        monthly_revenue_usd=40_000,
                        monthly_expenses_usd=90_000,
                        horizon_months=12,
                    )
                ],
            )
        if name == "StrategistOutput":
            return StrategistOutput(
                summary="Two paths.",
                options=[
                    StrategyOption(id="a", title="Cut burn", summary="Extend runway"),
                    StrategyOption(id="b", title="Raise", summary="Take bridge"),
                ],
                claims=[Claim(id="C1", text="Pilot assumption.", claim_type="assumption")],
            )
        if name == "DevilsAdvocateOutput":
            return _da_output()
        if name == "RevisionOutput":
            raise LLMError("upstream error during revision", code="llm_upstream")
        if name == "JudgeOutput":
            return JudgeOutput(
                summary="Judge completed despite skipped revision.",
                recommendation="Prefer cutting burn until pilots resolve.",
                recommended_option_id="a",
                rationale="Preserves optionality.",
                options=[
                    StrategyOption(id="a", title="Cut burn", summary="Extend runway"),
                    StrategyOption(id="b", title="Raise", summary="Take bridge"),
                ],
                claims=[
                    Claim(
                        id="C1",
                        text="Benchmark fact.",
                        claim_type="source-cited",
                        source_ids=["SYN-1A"],
                        is_key_claim=True,
                    )
                ],
                rulings=[
                    ObjectionRuling(
                        objection_id="O1",
                        target_claim_id="C1",
                        severity="high",
                        status="unresolved",
                        ruling="Kept visible because optional revision failed.",
                    )
                ],
                would_change_if=["Pilots close early."],
                limitations=["Optional revision skipped."],
                assumptions=[
                    Assumption(
                        id="A1",
                        text="Monthly burn remains stable.",
                        impact_if_wrong="Runway shortens materially.",
                        severity="medium",
                    )
                ],
            )
        raise RuntimeError(f"Unexpected schema {name}")

    result = asyncio.run(
        run_decision_pipeline(
            _request(),
            provider=FakeLLMProvider(handler=handler),
            evidence_pack=_pack(),
            mode="normal",
        )
    )
    assert result.report.degraded is True
    assert result.report.revision_count == 0
    assert result.report.confidence.level == "low"  # Unresolved high objection
    assert len(result.report.financial_results) == 1  # Prior analysis preserved
    assert "revision_skipped: llm_upstream" in result.report.errors
    assert result.budget_summary.active_reserved_usd == 0.0
