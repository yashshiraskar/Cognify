"""Offline tests for Milestone 1: Judge reliability, semantic checks, and N/A notes."""

import asyncio
from datetime import date

import pytest
from pydantic import ValidationError

from app.agents.nodes._helpers import AgentRuntime
from app.agents.nodes.judge import run_judge, validate_judge_output
from app.agents.prompts.judge import SYSTEM_INSTRUCTION
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.core.config import Settings
from app.llm.budget import BudgetManager
from app.llm.fake import FakeLLMProvider
from app.llm.gemini import build_gemini_response_schema
from app.schemas.analysis import AnalysisRequest, PlanOutput
from app.schemas.evidence import (
    Assumption,
    Claim,
    EvidencePack,
    Objection,
    ObjectionRuling,
    ResearchOutput,
    RiskOpportunity,
)
from app.schemas.report import (
    DevilsAdvocateOutput,
    JudgeOutput,
    NotApplicableNote,
    StrategistOutput,
    StrategyOption,
)
from app.tools.search import HonestEmptySearchTool


def _make_judge_output(**overrides) -> JudgeOutput:
    base = {
        "summary": "Balanced comparison of two realistic strategic options.",
        "recommendation": "Choose Option A while validating key assumptions early.",
        "recommended_option_id": "opt_a",
        "rationale": "Option A limits downside exposure while preserving flexibility.",
        "options": [
            StrategyOption(id="opt_a", title="Option A", summary="Conservative staged approach."),
            StrategyOption(id="opt_b", title="Option B", summary="Aggressive upfront commitment."),
        ],
        "claims": [
            Claim(
                id="C1",
                text="Option A preserves flexibility.",
                claim_type="opinion",
                is_key_claim=True,
            )
        ],
        "assumptions": [
            Assumption(
                id="A1",
                text="Team capacity stays constant.",
                impact_if_wrong="Timeline slips by 2 months.",
                severity="high",
            )
        ],
        "risks_and_opportunities": [
            RiskOpportunity(
                id="R1",
                kind="risk",
                title="Execution delay",
                description="Scope creep could delay rollout.",
                severity="medium",
                mitigation="Track weekly milestones.",
            ),
            RiskOpportunity(
                id="O1",
                kind="opportunity",
                title="Early learning",
                description="Pilot generates fast customer feedback.",
                severity="medium",
                mitigation="Instrument pilot metrics.",
            ),
        ],
        "rulings": [
            ObjectionRuling(
                objection_id="OBJ1",
                target_claim_id="C1",
                severity="medium",
                status="addressed",
                ruling="Accepted as a conditional opinion pending pilot metrics.",
            )
        ],
        "would_change_if": ["Pilot retention drops below 40%."],
        "limitations": ["No live market benchmarks were supplied."],
        "missing_evidence": ["Customer churn breakdown is missing."],
    }
    base.update(overrides)
    return JudgeOutput(**base)


def test_judge_prompt_and_version_cover_required_duties() -> None:
    assert PROMPT_VERSIONS["judge"] == "judge_v2"
    for term in (
        "assumptions",
        "impact_if_wrong",
        "risks_and_opportunities",
        "opportunities",
        "missing_evidence",
        "false-premise",
        "source-cited",
        "not_applicable_notes",
    ):
        assert term in SYSTEM_INSTRUCTION


def test_rejects_empty_assumptions_when_upstream_assumptions_exist() -> None:
    out = _make_judge_output(assumptions=[])
    errors = validate_judge_output(
        out,
        open_objection_ids={"OBJ1"},
        has_upstream_assumptions=True,
    )
    assert len(errors) == 1
    assert "assumptions" in errors[0]


def test_rejects_empty_risks_when_upstream_risks_exist() -> None:
    out = _make_judge_output(risks_and_opportunities=[])
    errors = validate_judge_output(
        out,
        open_objection_ids={"OBJ1"},
        has_upstream_risks=True,
    )
    assert len(errors) == 1
    assert "risks_and_opportunities" in errors[0]


def test_rejects_empty_missing_evidence_when_upstream_gaps_exist() -> None:
    out = _make_judge_output(missing_evidence=[])
    errors = validate_judge_output(
        out,
        open_objection_ids={"OBJ1"},
        has_upstream_missing_evidence=True,
    )
    assert len(errors) == 1
    assert "missing_evidence" in errors[0]


def test_accepts_legitimate_na_categories_without_forcing_fabrication() -> None:
    out = _make_judge_output(
        assumptions=[],
        risks_and_opportunities=[],
        missing_evidence=[],
        not_applicable_notes=[
            NotApplicableNote(
                category="assumptions",
                reason="Upstream assumption was already resolved by direct evidence.",
            ),
            NotApplicableNote(
                category="risks_and_opportunities",
                reason="No material downside or upside applies in this bounded example.",
            ),
            NotApplicableNote(
                category="missing_evidence",
                reason="All decision-critical facts were supplied in the evidence pack.",
            ),
        ],
    )
    errors = validate_judge_output(
        out,
        open_objection_ids={"OBJ1"},
        has_upstream_assumptions=True,
        has_upstream_risks=True,
        has_upstream_missing_evidence=True,
    )
    assert errors == []

    # When NO upstream items exist, empty lists also pass cleanly without requiring notes.
    plain_empty = _make_judge_output(
        assumptions=[],
        risks_and_opportunities=[],
        missing_evidence=[],
    )
    assert (
        validate_judge_output(
            plain_empty,
            open_objection_ids={"OBJ1"},
            has_upstream_assumptions=False,
            has_upstream_risks=False,
            has_upstream_missing_evidence=False,
        )
        == []
    )


def test_existing_objection_ruling_validation_preserved() -> None:
    out = _make_judge_output(rulings=[])
    errors = validate_judge_output(
        out,
        open_objection_ids={"OBJ1", "OBJ2"},
    )
    assert len(errors) == 1
    assert "OBJ1" in errors[0] and "OBJ2" in errors[0]


def test_valid_judge_output_and_gemini_schema_remain_compatible() -> None:
    out = _make_judge_output()
    assert (
        validate_judge_output(
            out,
            open_objection_ids={"OBJ1"},
            has_upstream_assumptions=True,
            has_upstream_risks=True,
            has_upstream_missing_evidence=True,
        )
        == []
    )
    schema = build_gemini_response_schema(JudgeOutput)
    assert "not_applicable_notes" in schema["properties"]
    assert schema["properties"]["not_applicable_notes"]["type"] == "array"


def test_run_judge_triggers_repair_when_upstream_risks_or_assumptions_dropped() -> None:
    bad_judge = _make_judge_output(assumptions=[], risks_and_opportunities=[], missing_evidence=[])
    good_judge = _make_judge_output()

    provider = FakeLLMProvider(responses={"JudgeOutput": [bad_judge, good_judge]})
    runtime = AgentRuntime(
        provider=provider,
        budget=BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 29)),
        search_tool=HonestEmptySearchTool(),
        settings=Settings(),
        backoff_base_seconds=0.001,
        backoff_jitter_seconds=0.0,
    )
    state = {
        "request": AnalysisRequest(
            question="Should we pilot Option A before committing full budget to Option B?",
            category="business",
            depth="standard",
        ),
        "mode": "normal",
        "plan": PlanOutput(
            decision_summary="Compare staged vs upfront commitment.",
            sub_questions=["What is downside exposure?"],
            search_queries=["pilot retention"],
            evaluation_criteria=["Risk", "Flexibility"],
            needs_financial=False,
        ),
        "evidence_pack": EvidencePack(
            status="unavailable",
            items=[],
            disclosure="No live search available.",
            gaps=["Missing retention benchmark."],
        ),
        "research": ResearchOutput(
            findings_summary="No external evidence available.",
            evidence_gaps=["Retention data missing."],
        ),
        "strategist": StrategistOutput(
            summary="Two strategic paths framed.",
            options=[
                StrategyOption(id="opt_a", title="Option A", summary="Conservative."),
                StrategyOption(id="opt_b", title="Option B", summary="Aggressive."),
            ],
            claims=[Claim(id="C1", text="Option A preserves flexibility.", claim_type="opinion")],
            assumptions=[
                Assumption(
                    id="A1",
                    text="Team capacity holds steady.",
                    impact_if_wrong="Delays rollout.",
                    severity="high",
                )
            ],
            risks_and_opportunities=[
                RiskOpportunity(
                    id="R1",
                    kind="risk",
                    title="Delay risk",
                    description="Scope creep delays launch.",
                    severity="medium",
                )
            ],
        ),
        "devils_advocate": DevilsAdvocateOutput(
            summary="One objection raised.",
            objections=[
                Objection(
                    id="OBJ1",
                    target_claim_id="C1",
                    argument="Flexibility may delay market entry.",
                    severity="medium",
                )
            ],
            missing_evidence=["Customer churn breakdown."],
        ),
    }

    async def run() -> None:
        result = await run_judge(state, runtime)
        assert result["execution_log"][0]["attempts"] == 2
        assert result["execution_log"][0]["prompt_version"] == "judge_v2"
        assert len(result["judge"].assumptions) == 1
        assert len(result["judge"].risks_and_opportunities) == 2
        assert len(result["judge"].missing_evidence) == 1
        summary = await runtime.budget.summary()
        assert summary.active_reserved_usd == 0.0

    asyncio.run(run())


def test_run_judge_detects_assumptions_inside_upstream_claims_only() -> None:
    bad_judge = _make_judge_output(assumptions=[], missing_evidence=[], rulings=[])
    good_judge = _make_judge_output(missing_evidence=[], rulings=[])

    provider = FakeLLMProvider(responses={"JudgeOutput": [bad_judge, good_judge]})
    runtime = AgentRuntime(
        provider=provider,
        budget=BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 29)),
        search_tool=HonestEmptySearchTool(),
        settings=Settings(),
        backoff_base_seconds=0.001,
        backoff_jitter_seconds=0.0,
    )
    state = {
        "request": AnalysisRequest(
            question="Should we pilot Option A before committing full budget to Option B?",
            category="business",
            depth="standard",
        ),
        "mode": "normal",
        "plan": PlanOutput(
            decision_summary="Compare staged vs upfront commitment.",
            sub_questions=["What is downside exposure?"],
            search_queries=["pilot retention"],
            evaluation_criteria=["Risk", "Flexibility"],
            needs_financial=False,
        ),
        "evidence_pack": EvidencePack(
            status="unavailable",
            items=[],
            disclosure="No live search available.",
            gaps=[],
        ),
        "research": ResearchOutput(
            findings_summary="No external evidence available.",
            key_facts=[
                Claim(
                    id="R1",
                    text="Assumed demand stays flat for 6 months.",
                    claim_type="assumption",
                )
            ],
            evidence_gaps=[],
        ),
        "strategist": StrategistOutput(
            summary="Two strategic paths framed.",
            options=[
                StrategyOption(id="opt_a", title="Option A", summary="Conservative."),
                StrategyOption(id="opt_b", title="Option B", summary="Aggressive."),
            ],
            claims=[],
            assumptions=[],
            risks_and_opportunities=[],
        ),
    }

    async def run() -> None:
        result = await run_judge(state, runtime)
        assert result["execution_log"][0]["attempts"] == 2
        assert len(result["judge"].assumptions) == 1

    asyncio.run(run())


def test_not_applicable_note_rejects_empty_and_whitespace_reasons() -> None:
    with pytest.raises(ValidationError):
        NotApplicableNote(category="assumptions", reason="")
    with pytest.raises(ValidationError):
        NotApplicableNote(category="assumptions", reason="     ")
    with pytest.raises(ValidationError):
        NotApplicableNote(category="missing_evidence", reason="  abc  ")

    valid = NotApplicableNote(
        category="risks_and_opportunities",
        reason="  All material risks were already ruled out by evidence.  ",
    )
    assert valid.reason == "All material risks were already ruled out by evidence."
