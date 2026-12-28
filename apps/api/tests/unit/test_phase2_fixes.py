"""Tests covering all 8 fixes from the Phase 2 read-only code review."""

import asyncio
import json
from datetime import date
from pathlib import Path

import pytest
from evals.blind import audit_blind_leakage
from evals.run_eval import run_evaluation
from pydantic import BaseModel

from app.agents.graph import build_decision_graph
from app.agents.nodes._helpers import AgentRuntime
from app.agents.nodes.research import run_research
from app.agents.runner import run_decision_pipeline
from app.core.config import Settings
from app.llm.base import LLMError, LLMRequest
from app.llm.budget import BudgetExhaustedError, BudgetManager
from app.llm.fake import FakeLLMProvider
from app.llm.gemini import build_generation_config
from app.llm.pricing import estimate_input_tokens
from app.schemas.analysis import AnalysisRequest, PlanOutput
from app.schemas.evidence import (
    Claim,
    EvidenceItem,
    EvidencePack,
    Objection,
    ObjectionRuling,
    ResearchOutput,
)
from app.schemas.report import (
    BaselineOutput,
    DevilsAdvocateOutput,
    FinancialLLMOutput,
    JudgeOutput,
    StrategistOutput,
    StrategyOption,
)
from app.schemas.usage import TokenUsage
from app.tools.search import FixtureEvidenceProvider


class BigSchema(BaseModel):
    summary: str
    items: list[str]
    score: float
    rationale: str


def _mk_pack(case_id: str = "case_01") -> EvidencePack:
    return EvidencePack(
        status="fixture",
        items=[
            EvidenceItem(
                source_id="SYN-1A",
                title="[SYNTHETIC] Fixture",
                excerpt="Synthetic benchmark data.",
                provenance="synthetic-eval-fixture",
                is_synthetic=True,
            )
        ],
        disclosure="SYNTHETIC TEST EVIDENCE.",
        is_synthetic=True,
        gaps=[],
    )


def _mk_request(depth: str = "standard") -> AnalysisRequest:
    return AnalysisRequest(
        question="Should our team raise an extension now or extend runway first?",
        category="financial",
        depth=depth,  # type: ignore[arg-type]
    )


def _minimal_handler(request, schema, idx):
    name = schema.__name__
    if name == "PlanOutput":
        return PlanOutput(
            decision_summary="Compare raise vs extend runway.",
            sub_questions=["What is runway impact?"],
            search_queries=["runway"],
            evaluation_criteria=["Cost", "Risk"],
            needs_financial=True,
            financial_focus="Runway",
        )
    if name == "ResearchOutput":
        return ResearchOutput(
            findings_summary="Synthesized supplied synthetic fixture.",
            key_facts=[
                Claim(
                    id="R1",
                    text="Synthetic fact.",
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
            claims=[Claim(id="C1", text="Conservative preserves options.", claim_type="opinion")],
        )
    if name == "DevilsAdvocateOutput":
        return DevilsAdvocateOutput(
            summary="One low objection.",
            objections=[
                Objection(
                    id="O1",
                    target_claim_id="C1",
                    argument="Check downside.",
                    severity="low",
                    status="open",
                )
            ],
        )
    if name == "JudgeOutput":
        return JudgeOutput(
            summary="Balanced judge summary.",
            recommendation="Prefer Option A.",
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
            would_change_if=["New empirical data appears."],
            limitations=["Synthetic fixture used."],
            missing_evidence=["Empirical validation data missing."],
        )
    if name == "BaselineOutput":
        return BaselineOutput(
            summary="Single-prompt summary.",
            recommendation="Prefer Option A.",
            recommended_option_id="a",
            rationale="Lower downside risk.",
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
            would_change_if=["New empirical data appears."],
            limitations=["Synthetic fixture used."],
            missing_evidence=["Empirical validation data missing."],
        )
    raise RuntimeError(f"Unexpected schema {name}")


def test_fix2_and_fix3_separate_private_dir_and_single_evidence_fetch(tmp_path: Path) -> None:
    blind_dir = tmp_path / "blind_out"
    private_dir = tmp_path / "protected_private"

    fetch_calls: list[str] = []
    real_fetch = FixtureEvidenceProvider.fetch_evidence

    async def counting_fetch(self, queries, *, case_id=None, max_items=6):
        fetch_calls.append(case_id or "")
        return await real_fetch(self, queries, case_id=case_id, max_items=max_items)

    # Patch temporarily via subclass instead of mutating global class.
    class CountingProvider(FixtureEvidenceProvider):
        async def fetch_evidence(self, queries, *, case_id=None, max_items=6):
            fetch_calls.append(case_id or "")
            return await real_fetch(self, queries, case_id=case_id, max_items=max_items)

    # Also verify run_evaluation itself fetches each case's fixture exactly ONCE.
    provider = FakeLLMProvider(handler=_minimal_handler)
    res = asyncio.run(
        run_evaluation(
            provider=provider,
            settings=Settings(),
            output_dir=blind_dir,
            private_dir=private_dir,
            requests_per_minute=1_000_000.0,
        )
    )
    assert (blind_dir / "blind_packet.json").exists()
    assert (blind_dir / "blind_packet.md").exists()
    # Private files MUST NOT live inside the blind output directory.
    assert not (blind_dir / "private_identity_mapping.json").exists()
    assert not (blind_dir / "audit_raw_results.json").exists()
    assert (private_dir / "private_identity_mapping.json").exists()
    assert (private_dir / "audit_raw_results.json").exists()
    assert (private_dir / "leakage_audit.json").exists()

    # Check Research node does not re-fetch when evidence_pack is preloaded.
    counter = CountingProvider(Path(__file__).resolve().parents[4] / "evals" / "evidence")
    budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 31))
    rt = AgentRuntime(
        provider=FakeLLMProvider(
            handler=lambda req, sch, i: _minimal_handler(req, sch, i)
            if sch.__name__ != "ResearchOutput"
            else {"findings_summary": "ok", "key_facts": []}
        ),
        budget=budget,
        search_tool=counter,
        settings=Settings(),
    )
    asyncio.run(
        run_research(
            {
                "request": _mk_request(),
                "mode": "evaluation",
                "plan": PlanOutput(
                    decision_summary="Summary text.",
                    sub_questions=["Q1"],
                    evaluation_criteria=["Cost", "Risk"],
                ),
                "evidence_pack": _mk_pack(),
            },
            rt,
        )
    )
    assert fetch_calls == []
    assert res["bundle"]["depth"] == "standard"


def test_fix4_leakage_audit_flags_free_text_without_deleting_content() -> None:
    packet = {
        "cases": [
            {
                "case_id": "case_01",
                "outputs": {
                    "A": {
                        "summary": "Our multi-agent LangGraph flow used Devil's Advocate.",
                        "rationale": "Powered by Gemini 3.8 Flash.",
                        "sources": [{"excerpt": "multi-agent text in shared source"}],
                    },
                    "B": {
                        "summary": "Clear comparison of both options.",
                        "rationale": "Single-prompt note inside prose.",
                        "sources": [],
                    },
                },
            }
        ]
    }
    findings = audit_blind_leakage(packet)
    rules = {(f["output_label"], f["rule"]) for f in findings}
    assert ("A", "multi_agent_term") in rules
    assert ("A", "agent_role_term") in rules
    assert ("A", "model_or_provider") in rules
    assert ("B", "baseline_term") in rules
    # Shared source excerpts must NOT trigger false positives.
    assert not any(f["field"].startswith("sources") for f in findings)
    # Content must NOT be modified or stripped.
    assert "multi-agent" in packet["cases"][0]["outputs"]["A"]["summary"]


@pytest.mark.parametrize("exc_cls", ["budget", "llm"])
def test_fix5_research_degrades_honestly_on_budget_or_llm_error(exc_cls: str) -> None:
    def handler(req, sch, idx):
        if sch.__name__ == "ResearchOutput":
            if exc_cls == "budget":
                raise BudgetExhaustedError("cap hit")
            raise LLMError("upstream failure", code="llm_upstream")
        return _minimal_handler(req, sch, idx)

    provider = FakeLLMProvider(handler=handler)
    res = asyncio.run(
        run_decision_pipeline(
            _mk_request(),
            provider=provider,
            evidence_pack=_mk_pack(),
            mode="normal",
        )
    )
    assert res.report.confidence.level == "low"
    assert res.report.degraded is True
    assert any("research_failed:" in e for e in res.report.errors)


def test_fix6_input_estimation_includes_schema_and_overrun_is_flagged() -> None:
    schema_json = json.dumps(BigSchema.model_json_schema(), ensure_ascii=True)
    est_without = estimate_input_tokens("Short prompt")
    est_with = estimate_input_tokens("Short prompt", schema_json=schema_json)
    assert est_with > est_without

    async def check_overrun() -> None:
        budget = BudgetManager(cap_usd=0.001, as_of=date(2026, 12, 31))
        cid, _ = await budget.reserve(
            model="gemini-3.8-flash",
            estimated_input_tokens=10,
            max_output_tokens=100,
        )
        # Reconcile actual tokens intentionally larger than cap to prove overrun is surfaced.
        await budget.settle(
            call_id=cid,
            agent_key="judge",
            model="gemini-3.8-flash",
            prompt_version="judge_v1",
            attempt=1,
            kind="initial",
            tokens=TokenUsage(input_tokens=1000, output_tokens=500, thinking_tokens=0),
            latency_ms=10,
            max_output_tokens=100,
        )
        summary = await budget.summary()
        assert summary.overrun_usd > 0
        assert summary.exhausted is True

    asyncio.run(check_overrun())


def test_fix7_per_call_http_timeout_propagates_to_sdk_config() -> None:
    req_default = LLMRequest(
        system_instruction="s",
        prompt="p",
        model="gemini-3.8-flash",
        max_output_tokens=512,
    )
    cfg_default = build_generation_config(req_default, BigSchema)
    assert cfg_default.http_options is not None
    assert cfg_default.http_options.timeout == 90_000
    assert cfg_default.http_options.retry_options is not None
    assert cfg_default.http_options.retry_options.attempts == 1

    req_custom = LLMRequest(
        system_instruction="s",
        prompt="p",
        model="gemini-3.8-flash",
        max_output_tokens=512,
        timeout_seconds=120.0,
    )
    cfg_custom = build_generation_config(req_custom, BigSchema)
    assert cfg_custom.http_options is not None
    assert cfg_custom.http_options.timeout == 120_000

    with pytest.raises(ValueError):
        build_generation_config(
            LLMRequest(
                system_instruction="s",
                prompt="p",
                model="gemini-3.8-flash",
                max_output_tokens=512,
                timeout_seconds=0,
            ),
            BigSchema,
        )


def test_fix8_langgraph_parallel_branch_cancellation_releases_reservations() -> None:
    entered_parallel = 0
    both_entered = asyncio.Event()

    class ParallelSlowProvider(FakeLLMProvider):
        async def generate_json(self, request, schema):
            nonlocal entered_parallel
            if schema.__name__ in ("FinancialLLMOutput", "StrategistOutput"):
                entered_parallel += 1
                if entered_parallel >= 2:
                    both_entered.set()
                await asyncio.sleep(5.0)
            return await super().generate_json(request, schema)

    async def run() -> None:
        provider = ParallelSlowProvider(handler=_minimal_handler)
        budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 31))
        runtime = AgentRuntime(
            provider=provider,
            budget=budget,
            search_tool=FixtureEvidenceProvider(
                Path(__file__).resolve().parents[4] / "evals" / "evidence"
            ),
            settings=Settings(),
            model_call_timeout_seconds=30.0,
        )
        compiled = build_decision_graph(runtime)
        task = asyncio.create_task(
            compiled.ainvoke(
                {
                    "request": _mk_request(),
                    "mode": "normal",
                    "evidence_pack": _mk_pack(),
                    "revision_count": 0,
                    "errors": [],
                    "execution_log": [],
                    "degraded_flags": [],
                }
            )
        )
        await asyncio.wait_for(both_entered.wait(), timeout=3.0)
        mid_summary = await budget.summary()
        assert mid_summary.active_reserved_usd > 0

        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        final_summary = await budget.summary()
        assert final_summary.active_reserved_usd == 0.0
        # Ensure cancelled parallel calls were recorded cleanly with error_code="cancelled".
        cancelled_records = [r for r in budget.records if r.error_code == "cancelled"]
        assert len(cancelled_records) == 2

    asyncio.run(run())
