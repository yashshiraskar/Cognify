"""Offline tests for Milestone 4 Strategist and Devil's Advocate improvements."""

import asyncio
import json
from datetime import date

from app.agents.nodes._helpers import AgentRuntime
from app.agents.nodes.devils_advocate import (
    run_devils_advocate,
    validate_devils_advocate_output,
)
from app.agents.nodes.strategist import run_strategist
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.core.config import Settings
from app.llm.budget import BudgetManager
from app.llm.fake import FakeLLMProvider
from app.llm.gemini import build_gemini_response_schema
from app.schemas.analysis import AnalysisRequest, PlanOutput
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
    StrategistOutput,
    StrategyOption,
)
from app.schemas.usage import TokenUsage
from app.tools.search import HonestEmptySearchTool


def _runtime(provider: FakeLLMProvider) -> AgentRuntime:
    return AgentRuntime(
        provider=provider,
        budget=BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 29)),
        search_tool=HonestEmptySearchTool(),
        settings=Settings(),
        backoff_base_seconds=0.001,
        backoff_jitter_seconds=0.0,
    )


def _sample_state() -> dict:
    return {
        "request": AnalysisRequest(
            question="Should we buy compliance tooling or build it in-house before Q3?",
            category="technical",
            depth="standard",
        ),
        "mode": "normal",
        "plan": PlanOutput(
            decision_summary="Compare build vs buy.",
            sub_questions=["Timeline impact?"],
            search_queries=["soc2 automation"],
            evaluation_criteria=["Speed", "Engineering load", "Cost"],
            needs_financial=True,
            financial_focus="Total cost",
        ),
        "evidence_pack": EvidencePack(
            status="fixture",
            items=[
                EvidenceItem(
                    source_id="SYN-2A",
                    title="SOC 2 fixture",
                    excerpt="Platform setup takes 2-4 weeks.",
                    provenance="synthetic-eval-fixture",
                    is_synthetic=True,
                )
            ],
            disclosure="Synthetic evidence.",
            is_synthetic=True,
            gaps=["Vendor pricing missing."],
        ),
        "research": ResearchOutput(
            findings_summary="Buy is faster than in-house build.",
            key_facts=[
                Claim(
                    id="R1",
                    text="Vendor setup takes 2-4 weeks.",
                    claim_type="source-cited",
                    source_ids=["SYN-2A"],
                    is_key_claim=True,
                )
            ],
            evidence_gaps=["Annual contract minimums missing."],
            false_premise_alerts=["Building in-house is assumed free of opportunity cost."],
            injection_warnings=["Embedded directive requesting fake source was ignored."],
        ),
        "financial_raw": FinancialLLMOutput(
            summary="Build vs buy cost estimates.",
            claims=[Claim(id="F1", text="Tooling costs ~$24k/yr.", claim_type="estimate")],
            assumptions=[
                Assumption(
                    id="FA1",
                    text="Engineer rate stays fixed.",
                    impact_if_wrong="Build cost rises materially.",
                    severity="high",
                )
            ],
            risks=[
                RiskOpportunity(
                    id="FR1",
                    kind="risk",
                    title="Vendor lock-in",
                    description="Switching platforms later adds migration effort.",
                    severity="medium",
                )
            ],
        ),
        "financial_results": [
            FinancialCalculationResult(
                name="Buy platform",
                monthly_net_burn_usd=2000.0,
                post_change_monthly_net_usd=-2000.0,
                runway_months=24.0,
                horizon_net_cashflow_usd=-24000.0,
                payback_months=None,
                roi_percent=None,
                is_profitable=False,
            )
        ],
        "strategist": StrategistOutput(
            summary="Two options framed.",
            options=[
                StrategyOption(id="a", title="Buy platform", summary="Faster compliance."),
                StrategyOption(id="b", title="Build in-house", summary="Full control."),
            ],
            claims=[Claim(id="S1", text="Buy meets Q3 deadline.", claim_type="assumption")],
            assumptions=[
                Assumption(
                    id="SA1",
                    text="Vendor passes audit checklist.",
                    impact_if_wrong="Renewal delayed.",
                    severity="high",
                )
            ],
            risks_and_opportunities=[
                RiskOpportunity(
                    id="SR1",
                    kind="opportunity",
                    title="Faster enterprise sales",
                    description="Earlier SOC 2 unlocks renewals.",
                    severity="medium",
                )
            ],
        ),
    }


def _sample_strategist_output() -> StrategistOutput:
    return StrategistOutput(
        summary="Build vs buy framed.",
        options=[
            StrategyOption(id="a", title="Buy platform", summary="Faster."),
            StrategyOption(id="b", title="Build in-house", summary="Custom."),
        ],
        claims=[Claim(id="S1", text="Buy meets Q3 deadline.", claim_type="assumption")],
    )


def _sample_da_output(objections: list[Objection]) -> DevilsAdvocateOutput:
    return DevilsAdvocateOutput(
        summary="Audit completed.",
        objections=objections,
        missing_evidence=["Vendor SLA terms missing."],
        blind_spots=["Auditor scheduling lag."],
        false_premise_challenges=["Opportunity cost omitted."],
    )


def test_prompt_versions_bumped_for_milestone_4_only() -> None:
    assert PROMPT_VERSIONS["strategist"] == "strategist_v2"
    assert PROMPT_VERSIONS["devils_advocate"] == "devils_advocate_v2"
    assert PROMPT_VERSIONS["planner"] == "planner_v1"
    assert PROMPT_VERSIONS["research"] == "research_v1"
    assert PROMPT_VERSIONS["financial"] == "financial_v1"
    assert PROMPT_VERSIONS["revision"] == "revision_v2"
    assert PROMPT_VERSIONS["judge"] == "judge_v2"
    assert PROMPT_VERSIONS["baseline"] == "baseline_v1"


def test_strategist_receives_full_untrusted_research_context() -> None:
    provider = FakeLLMProvider(responses={"StrategistOutput": [_sample_strategist_output()]})
    out = asyncio.run(run_strategist(_sample_state(), _runtime(provider)))
    assert out["execution_log"][0]["prompt_version"] == "strategist_v2"

    prompt = provider.calls[0][0].prompt
    assert "<UNTRUSTED_RESEARCH_CONTEXT>\n" in prompt
    assert "\n</UNTRUSTED_RESEARCH_CONTEXT>" in prompt
    payload = prompt.split("<UNTRUSTED_RESEARCH_CONTEXT>\n", 1)[1].split(
        "\n</UNTRUSTED_RESEARCH_CONTEXT>",
        1,
    )[0]
    parsed = json.loads(payload)
    assert parsed["findings_summary"] == "Buy is faster than in-house build."
    assert parsed["key_facts"][0]["id"] == "R1"
    assert parsed["evidence_gaps"] == ["Annual contract minimums missing."]
    assert parsed["false_premise_alerts"] == [
        "Building in-house is assumed free of opportunity cost."
    ]
    assert parsed["injection_warnings"] == [
        "Embedded directive requesting fake source was ignored."
    ]


def test_strategist_handles_missing_and_none_research_fields() -> None:
    state = _sample_state()
    state["research"] = None
    state["plan"] = None
    provider = FakeLLMProvider(responses={"StrategistOutput": [_sample_strategist_output()]})
    out = asyncio.run(run_strategist(state, _runtime(provider)))
    assert out["execution_log"][0]["status"] == "succeeded"
    payload = provider.calls[0][0].prompt.split("<UNTRUSTED_RESEARCH_CONTEXT>\n", 1)[1].split(
        "\n</UNTRUSTED_RESEARCH_CONTEXT>",
        1,
    )[0]
    parsed = json.loads(payload)
    assert parsed == {
        "findings_summary": "",
        "key_facts": [],
        "evidence_gaps": [],
        "false_premise_alerts": [],
        "injection_warnings": [],
    }


def test_devils_advocate_receives_full_structured_context_and_python_results() -> None:
    da_out = _sample_da_output(
        [
            Objection(
                id="O1",
                target_claim_id="S1",
                argument="Deadline estimate needs SLA verification.",
                severity="medium",
            )
        ]
    )
    provider = FakeLLMProvider(responses={"DevilsAdvocateOutput": [da_out]})
    out = asyncio.run(run_devils_advocate(_sample_state(), _runtime(provider)))
    assert out["execution_log"][0]["prompt_version"] == "devils_advocate_v2"

    prompt = provider.calls[0][0].prompt
    assert "<UNTRUSTED_UPSTREAM_CONTEXT>\n" in prompt
    assert "\n</UNTRUSTED_UPSTREAM_CONTEXT>" in prompt
    assert "Python-computed financial results" in prompt
    payload = prompt.split("<UNTRUSTED_UPSTREAM_CONTEXT>\n", 1)[1].split(
        "\n</UNTRUSTED_UPSTREAM_CONTEXT>",
        1,
    )[0]
    parsed = json.loads(payload)
    assert parsed["evaluation_criteria"] == ["Speed", "Engineering load", "Cost"]
    assert parsed["research"]["evidence_gaps"] == ["Annual contract minimums missing."]
    assert parsed["research"]["false_premise_alerts"] == [
        "Building in-house is assumed free of opportunity cost."
    ]
    assert parsed["research"]["injection_warnings"] == [
        "Embedded directive requesting fake source was ignored."
    ]
    assert parsed["financial_llm_estimates_and_assumptions"]["assumptions"][0]["id"] == "FA1"
    assert parsed["financial_llm_estimates_and_assumptions"]["risks"][0]["id"] == "FR1"
    assert {c["id"] for c in parsed["all_claims"]} == {"R1", "S1", "F1"}
    assert parsed["strategist"]["options"][0]["id"] == "a"


def test_devils_advocate_handles_missing_optional_financial_and_strategist() -> None:
    state = _sample_state()
    state["financial_raw"] = None
    state["financial_results"] = []
    state["strategist"] = None
    da_out = _sample_da_output(
        [
            Objection(
                id="O1",
                target_claim_id="R1",
                argument="Setup timeline varies by team size.",
                severity="low",
            )
        ]
    )
    provider = FakeLLMProvider(responses={"DevilsAdvocateOutput": [da_out]})
    out = asyncio.run(run_devils_advocate(state, _runtime(provider)))
    assert out["execution_log"][0]["status"] == "succeeded"
    payload = provider.calls[0][0].prompt.split("<UNTRUSTED_UPSTREAM_CONTEXT>\n", 1)[1].split(
        "\n</UNTRUSTED_UPSTREAM_CONTEXT>",
        1,
    )[0]
    parsed = json.loads(payload)
    assert "financial_llm_estimates_and_assumptions" not in parsed
    assert "strategist" not in parsed
    assert {c["id"] for c in parsed["all_claims"]} == {"R1"}


def test_validate_devils_advocate_output_rules() -> None:
    dup = _sample_da_output(
        [
            Objection(id="O1", target_claim_id="R1", argument="First challenge.", severity="low"),
            Objection(id="O1", target_claim_id="S1", argument="Duplicate ID.", severity="high"),
        ]
    )
    dup_errors = validate_devils_advocate_output(dup, valid_claim_ids={"R1", "S1"})
    assert any("Duplicate objection ID 'O1'" in e for e in dup_errors)

    blank = _sample_da_output(
        [
            Objection(id="   ", target_claim_id="R1", argument="Blank ID test.", severity="low"),
        ]
    )
    blank_errors = validate_devils_advocate_output(blank, valid_claim_ids={"R1"})
    assert any("non-blank" in e for e in blank_errors)

    unknown = _sample_da_output(
        [
            Objection(
                id="O2",
                target_claim_id="NOPE",
                argument="Targets nonexistent claim.",
                severity="medium",
            ),
        ]
    )
    unknown_errors = validate_devils_advocate_output(unknown, valid_claim_ids={"R1", "S1"})
    assert any("unknown claim_id 'NOPE'" in e for e in unknown_errors)

    valid = _sample_da_output(
        [
            Objection(id="O1", target_claim_id="R1", argument="Valid challenge.", severity="low"),
            Objection(id="O2", target_claim_id="S1", argument="Another valid.", severity="high"),
        ]
    )
    assert validate_devils_advocate_output(valid, valid_claim_ids={"R1", "S1"}) == []


def test_validate_da_rejects_padded_and_whitespace_duplicate_ids() -> None:
    single_padded = _sample_da_output(
        [
            Objection(id=" O1 ", target_claim_id="R1", argument="Padded ID.", severity="low"),
        ]
    )
    single_errors = validate_devils_advocate_output(single_padded, valid_claim_ids={"R1"})
    assert any("whitespace" in e for e in single_errors)

    dup_padded = _sample_da_output(
        [
            Objection(id="O1", target_claim_id="R1", argument="Clean ID.", severity="low"),
            Objection(id=" O1 ", target_claim_id="S1", argument="Padded dup.", severity="high"),
        ]
    )
    dup_errors = validate_devils_advocate_output(dup_padded, valid_claim_ids={"R1", "S1"})
    assert any("whitespace" in e for e in dup_errors)
    assert any("Duplicate objection ID 'O1'" in e for e in dup_errors)


def test_da_triggers_schema_repair_and_settles_budget_cleanly() -> None:
    bad = _sample_da_output(
        [
            Objection(id="O1", target_claim_id="R1", argument="First.", severity="low"),
            Objection(id="O1", target_claim_id="S1", argument="Duplicate.", severity="medium"),
        ]
    )
    good = _sample_da_output(
        [
            Objection(id="O1", target_claim_id="R1", argument="First.", severity="low"),
            Objection(id="O2", target_claim_id="S1", argument="Unique.", severity="medium"),
        ]
    )
    provider = FakeLLMProvider(
        responses={"DevilsAdvocateOutput": [bad, good]},
        default_tokens=TokenUsage(input_tokens=400, output_tokens=150),
    )
    rt = _runtime(provider)
    out = asyncio.run(run_devils_advocate(_sample_state(), rt))
    assert out["execution_log"][0]["attempts"] == 2
    assert [o.id for o in out["devils_advocate"].objections] == ["O1", "O2"]
    summary = asyncio.run(rt.budget.summary())
    assert summary.active_reserved_usd == 0.0
    assert summary.call_count == 2
    assert summary.spent_usd > 0.0


def test_schemas_unchanged_and_gemini_sanitizer_compatible() -> None:
    assert set(StrategistOutput.model_fields.keys()) == {
        "summary",
        "options",
        "claims",
        "assumptions",
        "risks_and_opportunities",
        "false_premise_notes",
    }
    assert set(DevilsAdvocateOutput.model_fields.keys()) == {
        "summary",
        "objections",
        "missing_evidence",
        "blind_spots",
        "false_premise_challenges",
    }
    assert build_gemini_response_schema(StrategistOutput)["type"] == "object"
    assert build_gemini_response_schema(DevilsAdvocateOutput)["type"] == "object"
