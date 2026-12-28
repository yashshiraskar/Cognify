"""Regression tests for Milestone 3 Revision context and objection-ID validation."""

import asyncio
import json
from datetime import date

import pytest

from app.agents.nodes._helpers import AgentRuntime
from app.agents.nodes.revision import _build_revision_context, run_revision
from app.agents.prompts.revision import SYSTEM_INSTRUCTION
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.core.config import Settings
from app.llm.base import LLMError
from app.llm.budget import BudgetExhaustedError, BudgetManager
from app.llm.fake import FakeLLMProvider
from app.schemas.analysis import AnalysisRequest
from app.schemas.evidence import (
    Assumption,
    Claim,
    EvidenceItem,
    EvidencePack,
    Objection,
    ResearchOutput,
    RiskOpportunity,
)
from app.schemas.report import (
    DevilsAdvocateOutput,
    FinancialCalculationResult,
    FinancialLLMOutput,
    RevisionOutput,
    StrategistOutput,
    StrategyOption,
)
from app.schemas.usage import TokenUsage
from app.tools.search import HonestEmptySearchTool


def _make_full_state() -> dict:
    return {
        "request": AnalysisRequest(
            question="Should our startup cut burn now or raise a seed extension?",
            category="financial",
            depth="standard",
        ),
        "mode": "normal",
        "revision_count": 0,
        "evidence_pack": EvidencePack(
            status="fixture",
            items=[
                EvidenceItem(
                    source_id="SYN-1A",
                    title="Dilution fixture",
                    excerpt="Extensions carry 22-30% dilution.",
                    provenance="synthetic-eval-fixture",
                    is_synthetic=True,
                )
            ],
            disclosure="Synthetic evidence only.",
            is_synthetic=True,
            gaps=["Churn missing."],
        ),
        "research": ResearchOutput(
            findings_summary="Dilution is high under $1M ARR.",
            key_facts=[
                Claim(
                    id="R1",
                    text="Seed extension carries 22-30% dilution.",
                    claim_type="source-cited",
                    source_ids=["SYN-1A"],
                    is_key_claim=True,
                )
            ],
            evidence_gaps=["Gross margin unknown."],
            false_premise_alerts=["Assumed flat valuation is unverified."],
        ),
        "financial_raw": FinancialLLMOutput(
            summary="Burn vs raise scenarios.",
            claims=[
                Claim(id="F1", text="Runway is under 13 months.", claim_type="estimate")
            ],
            assumptions=[
                Assumption(
                    id="FA1",
                    text="Monthly burn stays at $85k.",
                    impact_if_wrong="Runway shortens quickly.",
                    severity="high",
                )
            ],
            risks=[
                RiskOpportunity(
                    id="FR1",
                    kind="risk",
                    title="Cash crunch",
                    description="Cash depletes before profitability.",
                    severity="high",
                )
            ],
        ),
        "financial_results": [
            FinancialCalculationResult(
                name="Status quo",
                monthly_net_burn_usd=85000.0,
                post_change_monthly_net_usd=-85000.0,
                runway_months=12.35,
                horizon_net_cashflow_usd=-1020000.0,
                payback_months=None,
                roi_percent=None,
                is_profitable=False,
            )
        ],
        "strategist": StrategistOutput(
            summary="Two strategic paths.",
            options=[
                StrategyOption(
                    id="opt_a",
                    title="Cut burn",
                    summary="Reduce non-labor spend.",
                ),
                StrategyOption(
                    id="opt_b",
                    title="Raise now",
                    summary="Raise $3M extension.",
                ),
            ],
            claims=[Claim(id="S1", text="Pilots convert at 40%.", claim_type="assumption")],
            assumptions=[
                Assumption(
                    id="SA1",
                    text="Non-labor cuts suffice.",
                    impact_if_wrong="Requires layoffs.",
                    severity="high",
                )
            ],
            risks_and_opportunities=[
                RiskOpportunity(
                    id="SR1",
                    kind="opportunity",
                    title="Lower dilution",
                    description="Profitability avoids bridge dilution.",
                    severity="medium",
                )
            ],
            false_premise_notes=["No term sheet exists yet."],
        ),
        "devils_advocate": DevilsAdvocateOutput(
            summary="Audit complete.",
            objections=[
                Objection(
                    id="O_HIGH",
                    target_claim_id="S1",
                    argument="Pilot conversion lacks source support.",
                    severity="high",
                    status="open",
                ),
                Objection(
                    id="O_MED",
                    target_claim_id="F1",
                    argument="Burn seasonality not modeled.",
                    severity="medium",
                    status="open",
                ),
                Objection(
                    id="O_DONE",
                    target_claim_id="R1",
                    argument="Already resolved.",
                    severity="high",
                    status="addressed",
                ),
            ],
            missing_evidence=["Enterprise pilot signed LOIs."],
            blind_spots=["Hiring freeze slows roadmap."],
            false_premise_challenges=["Valuation parity assumption ungrounded."],
        ),
    }


def _runtime(provider: FakeLLMProvider, cap_usd: float = 0.50) -> AgentRuntime:
    return AgentRuntime(
        provider=provider,
        budget=BudgetManager(cap_usd=cap_usd, as_of=date(2026, 12, 29)),
        search_tool=HonestEmptySearchTool(),
        settings=Settings(),
    )


def test_revision_prompt_version_and_instructions() -> None:
    assert PROMPT_VERSIONS["revision"] == "revision_v2"
    assert "original claim IDs" in SYSTEM_INSTRUCTION
    assert "valid source IDs" in SYSTEM_INSTRUCTION
    assert "Python-computed financial results" in SYSTEM_INSTRUCTION
    assert "remaining_gaps" in SYSTEM_INSTRUCTION
    assert "addressed_objection_ids" in SYSTEM_INSTRUCTION


def test_build_revision_context_includes_all_upstream_fields_and_separates_objections() -> None:
    state = _make_full_state()
    ctx, valid_high_ids = _build_revision_context(state)

    assert valid_high_ids == {"O_HIGH"}
    assert ctx["research"]["findings_summary"] == "Dilution is high under $1M ARR."
    assert ctx["research"]["key_facts"][0]["id"] == "R1"
    assert ctx["research"]["evidence_gaps"] == ["Gross margin unknown."]
    assert ctx["research"]["false_premise_alerts"] == ["Assumed flat valuation is unverified."]

    assert ctx["financial"]["summary"] == "Burn vs raise scenarios."
    assert ctx["financial"]["claims"][0]["id"] == "F1"
    assert ctx["financial"]["assumptions"][0]["id"] == "FA1"
    assert ctx["financial"]["risks"][0]["id"] == "FR1"
    assert ctx["financial"]["python_computed_results"][0]["runway_months"] == 12.35

    assert [o["id"] for o in ctx["strategist"]["options"]] == ["opt_a", "opt_b"]
    assert set(ctx["strategist"]["options"][0].keys()) == {"id", "title", "summary"}
    assert ctx["strategist"]["claims"][0]["id"] == "S1"
    assert ctx["strategist"]["assumptions"][0]["id"] == "SA1"
    assert ctx["strategist"]["risks_and_opportunities"][0]["id"] == "SR1"
    assert ctx["strategist"]["false_premise_notes"] == ["No term sheet exists yet."]

    da = ctx["devils_advocate"]
    assert [o["id"] for o in da["high_severity_open_objections_to_address"]] == ["O_HIGH"]
    assert {o["id"] for o in da["other_objections_read_only_context"]} == {"O_MED", "O_DONE"}
    assert da["missing_evidence"] == ["Enterprise pilot signed LOIs."]
    assert da["blind_spots"] == ["Hiring freeze slows roadmap."]
    assert da["false_premise_challenges"] == ["Valuation parity assumption ungrounded."]
    assert "judge" not in ctx


def test_run_revision_handles_missing_optional_state_keys_safely() -> None:
    state = _make_full_state()
    state.pop("research")
    state.pop("financial_raw")
    state.pop("financial_results")
    state.pop("strategist")

    rev = RevisionOutput(
        summary="Minimal context revision.",
        revised_claims=[
            Claim(
                id="S1",
                text="Pilot conversion is an unverified assumption.",
                claim_type="assumption",
            )
        ],
        addressed_objection_ids=["O_HIGH"],
        remaining_gaps=[],
    )
    provider = FakeLLMProvider(
        responses={"RevisionOutput": [rev]},
        default_tokens=TokenUsage(input_tokens=300, output_tokens=120),
    )
    rt = _runtime(provider)
    out = asyncio.run(run_revision(state, rt))
    assert out["revision_count"] == 1
    assert out["revision"].addressed_objection_ids == ["O_HIGH"]
    sent_prompt = provider.calls[0][0].prompt
    assert "O_HIGH" in sent_prompt
    assert "O_MED" in sent_prompt


def test_invalid_addressed_objection_ids_filtered_while_preserving_valid_claims() -> None:
    rev = RevisionOutput(
        summary="Revised S1.",
        revised_claims=[
            Claim(
                id="S1",
                text="Downgraded pilot conversion claim to assumption.",
                claim_type="assumption",
            )
        ],
        addressed_objection_ids=["O_HIGH", "O_MED", "FAKE-99"],
        remaining_gaps=["Pilot LOIs missing."],
    )
    provider = FakeLLMProvider(
        responses={"RevisionOutput": [rev]},
        default_tokens=TokenUsage(input_tokens=600, output_tokens=150),
    )
    rt = _runtime(provider)
    out = asyncio.run(run_revision(_make_full_state(), rt))

    assert out["revision"].addressed_objection_ids == ["O_HIGH"]
    assert len(out["revision"].revised_claims) == 1
    assert out["revision"].revised_claims[0].id == "S1"
    assert out["revision"].remaining_gaps == ["Pilot LOIs missing."]
    assert out["errors"] == ["revision_invalid_objection_ids: O_MED,FAKE-99"]
    assert out["execution_log"][0]["invalid_objection_ids"] == ["O_MED", "FAKE-99"]

    summary = asyncio.run(rt.budget.summary())
    assert summary.active_reserved_usd == 0.0
    assert summary.spent_usd > 0.0
    assert summary.total_input_tokens == 600


def test_addressed_objection_ids_normalized_and_deduplicated() -> None:
    rev = RevisionOutput(
        summary="Revised S1 with duplicate and padded IDs.",
        revised_claims=[
            Claim(
                id="S1",
                text="Pilot conversion remains an assumption.",
                claim_type="assumption",
            )
        ],
        addressed_objection_ids=["O_HIGH", " O_HIGH ", "   ", "FAKE-99"],
        remaining_gaps=["Signed LOIs unavailable."],
    )
    provider = FakeLLMProvider(
        responses={"RevisionOutput": [rev]},
        default_tokens=TokenUsage(input_tokens=400, output_tokens=120),
    )
    rt = _runtime(provider)
    out = asyncio.run(run_revision(_make_full_state(), rt))

    assert out["revision"].addressed_objection_ids == ["O_HIGH"]
    assert len(out["revision"].revised_claims) == 1
    assert out["revision"].revised_claims[0].id == "S1"
    assert out["revision"].remaining_gaps == ["Signed LOIs unavailable."]
    assert out["errors"] == ["revision_invalid_objection_ids: FAKE-99"]
    assert out["execution_log"][0]["invalid_objection_ids"] == ["FAKE-99"]


def test_revision_schema_unchanged_and_fallbacks_preserved() -> None:
    assert set(RevisionOutput.model_fields.keys()) == {
        "summary",
        "revised_claims",
        "addressed_objection_ids",
        "remaining_gaps",
    }

    def raise_budget(req, schema, idx):
        raise BudgetExhaustedError("cap hit")

    out_budget = asyncio.run(
        run_revision(_make_full_state(), _runtime(FakeLLMProvider(handler=raise_budget)))
    )
    assert out_budget["execution_log"][0]["status"] == "skipped"
    assert out_budget["degraded_flags"] == ["revision_skipped_budget_cap"]

    def raise_llm(req, schema, idx):
        raise LLMError("failed", code="llm_upstream")

    out_llm = asyncio.run(
        run_revision(_make_full_state(), _runtime(FakeLLMProvider(handler=raise_llm)))
    )
    assert out_llm["execution_log"][0]["status"] == "skipped"
    assert out_llm["degraded_flags"] == ["revision_skipped_llm_error"]

    class CancellingProvider(FakeLLMProvider):
        async def generate_json(self, request, schema):
            raise asyncio.CancelledError()

    rt_cancel = _runtime(CancellingProvider())
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(run_revision(_make_full_state(), rt_cancel))
    assert asyncio.run(rt_cancel.budget.summary()).active_reserved_usd == 0.0


def test_revision_prompt_carries_structured_context_json() -> None:
    rev = RevisionOutput(
        summary="Clean revision.",
        revised_claims=[],
        addressed_objection_ids=["O_HIGH"],
        remaining_gaps=[],
    )
    provider = FakeLLMProvider(responses={"RevisionOutput": [rev]})
    asyncio.run(run_revision(_make_full_state(), _runtime(provider)))
    prompt = provider.calls[0][0].prompt
    assert "<UNTRUSTED_REVISION_CONTEXT>\n" in prompt
    assert "\n</UNTRUSTED_REVISION_CONTEXT>" in prompt
    payload = prompt.split("<UNTRUSTED_REVISION_CONTEXT>\n", 1)[1].split(
        "\n</UNTRUSTED_REVISION_CONTEXT>",
        1,
    )[0]
    parsed = json.loads(payload)
    assert set(parsed.keys()) == {"devils_advocate", "research", "financial", "strategist"}
