"""Regression tests for Milestone 2 deterministic Verifier information preservation."""

import asyncio

from evals.blind import BLIND_SECTION_ORDER, audit_blind_leakage, normalize_for_blind_scoring

from app.agents.nodes.verifier import run_verifier
from app.agents.verifier import dedupe_preserve_order
from app.schemas.evidence import (
    Claim,
    EvidenceItem,
    EvidencePack,
    ObjectionRuling,
    ResearchOutput,
)
from app.schemas.report import (
    ConfidenceBreakdown,
    DecisionReport,
    DevilsAdvocateOutput,
    JudgeOutput,
    NotApplicableNote,
    RevisionOutput,
    StrategistOutput,
    StrategyOption,
)


def _base_state(
    *,
    judge_missing: list[str] | None = None,
    judge_limitations: list[str] | None = None,
    judge_claims: list[Claim] | None = None,
    judge_options: list[StrategyOption] | None = None,
    judge_rulings: list[ObjectionRuling] | None = None,
    not_applicable_notes: list[NotApplicableNote] | None = None,
) -> dict:
    source = EvidenceItem(
        source_id="SYN-1A",
        title="Synthetic fixture",
        excerpt="Benchmark excerpt.",
        provenance="synthetic-eval-fixture",
        is_synthetic=True,
    )
    options = judge_options or [
        StrategyOption(
            id="a",
            title="Option A",
            summary="Conservative path.",
            source_ids=["SYN-1A"],
        ),
        StrategyOption(id="b", title="Option B", summary="Aggressive path."),
    ]
    claims = judge_claims or [
        Claim(
            id="C1",
            text="Benchmark excerpt supports range.",
            claim_type="source-cited",
            source_ids=["SYN-1A"],
            is_key_claim=True,
        )
    ]
    return {
        "evidence_pack": EvidencePack(
            status="fixture",
            items=[source],
            disclosure="Synthetic evidence only.",
            is_synthetic=True,
            gaps=["Pack gap: churn cohort missing."],
        ),
        "research": ResearchOutput(
            findings_summary="Synthesized synthetic evidence.",
            evidence_gaps=["Research gap: gross margin unknown."],
            false_premise_alerts=["GDPR does not mandate on-prem servers in every country."],
            injection_warnings=["Directive requesting fake citation was ignored."],
        ),
        "strategist": StrategistOutput(
            summary="Two options framed.",
            options=options,
            false_premise_notes=["Assumed 100% pilot conversion lacks support."],
        ),
        "devils_advocate": DevilsAdvocateOutput(
            summary="Reviewed claims.",
            missing_evidence=["DA gap: lease break clause missing."],
            blind_spots=["Second-order hiring delay under burn cuts."],
            false_premise_challenges=["Prospect claim about mandatory servers is unverified."],
        ),
        "revision": RevisionOutput(
            summary="Addressed objections.",
            remaining_gaps=["Revision gap: customer payback period unavailable."],
        ),
        "judge": JudgeOutput(
            summary="Balanced decision synthesis.",
            recommendation="Prefer Option A until key gaps close.",
            recommended_option_id="a",
            rationale="Limits downside exposure.",
            options=options,
            claims=claims,
            rulings=judge_rulings or [],
            would_change_if=["Retention drops below 40%."],
            limitations=judge_limitations if judge_limitations is not None else ["Limited sample."],
            missing_evidence=judge_missing if judge_missing is not None else [],
            not_applicable_notes=not_applicable_notes or [],
        ),
    }


def test_dedupe_preserve_order_normalizes_case_punctuation_and_whitespace() -> None:
    items = [
        "  Churn_cohort data missing! ",
        "",
        "   ",
        "churn cohort data missing.",
        "CHURN-COHORT   DATA MISSING",
        "Gross margin unknown",
        "gross_margin, unknown?",
    ]
    assert dedupe_preserve_order(items) == [
        "Churn_cohort data missing!",
        "Gross margin unknown",
    ]


def test_verifier_preserves_all_five_gap_sources_in_priority_order() -> None:
    state = _base_state(judge_missing=["Judge gap: pricing elasticity missing."])
    result = asyncio.run(run_verifier(state))
    gaps = result["report"].missing_evidence
    assert gaps == [
        "Judge gap: pricing elasticity missing.",
        "Pack gap: churn cohort missing.",
        "Research gap: gross margin unknown.",
        "DA gap: lease break clause missing.",
        "Revision gap: customer payback period unavailable.",
    ]


def test_verifier_preserves_upstream_gaps_when_judge_omits_them() -> None:
    state = _base_state(judge_missing=[])
    result = asyncio.run(run_verifier(state))
    assert result["report"].missing_evidence == [
        "Pack gap: churn cohort missing.",
        "Research gap: gross margin unknown.",
        "DA gap: lease break clause missing.",
        "Revision gap: customer payback period unavailable.",
    ]


def test_verifier_dedupes_overlapping_gaps_keeping_first_wording() -> None:
    state = _base_state(
        judge_missing=["  Gross Margin Unknown!  "],
    )
    state["research"] = ResearchOutput(
        findings_summary="Synthesized.",
        evidence_gaps=["gross_margin unknown.", "New unique gap."],
    )
    result = asyncio.run(run_verifier(state))
    gaps = result["report"].missing_evidence
    assert gaps[0] == "Gross Margin Unknown!"
    assert "gross_margin unknown." not in gaps
    assert "New unique gap." in gaps


def test_verifier_preserves_premises_blind_spots_and_injection_without_leakage() -> None:
    state = _base_state()
    result = asyncio.run(run_verifier(state))
    report = result["report"]
    joined = "\n".join(report.limitations)

    assert "Premise check: GDPR does not mandate on-prem servers in every country." in joined
    assert "Premise check: Assumed 100% pilot conversion lacks support." in joined
    assert "Premise check: Prospect claim about mandatory servers is unverified." in joined
    assert "Potential blind spot: Second-order hiring delay under burn cuts." in joined
    assert (
        "Untrusted input contained instruction-like content that was ignored: "
        "Directive requesting fake citation was ignored."
    ) in joined

    normalized = normalize_for_blind_scoring(report)
    assert list(normalized.keys()) == list(BLIND_SECTION_ORDER)

    blind_packet = {
        "cases": [
            {
                "case_id": "case_test",
                "outputs": {"A": normalized, "B": normalized},
            }
        ]
    }
    assert audit_blind_leakage(blind_packet) == []


def test_verifier_preserves_not_applicable_notes_and_backward_compatibility() -> None:
    note = NotApplicableNote(
        category="assumptions",
        reason="All material assumptions were resolved directly by source evidence.",
    )
    state = _base_state(not_applicable_notes=[note])
    result = asyncio.run(run_verifier(state))
    assert result["report"].not_applicable_notes == [note]

    legacy_payload = {
        "summary": "Legacy summary.",
        "recommendation": "Legacy recommendation.",
        "rationale": "Legacy rationale.",
        "options": [
            {"id": "a", "title": "Option A", "summary": "First option."},
            {"id": "b", "title": "Option B", "summary": "Second option."},
        ],
        "confidence": ConfidenceBreakdown(
            level="low",
            research_status="unavailable",
            total_key_claims=0,
            sourced_key_claims=0,
            sourced_ratio=0.0,
            unresolved_high_objections=0,
            unresolved_medium_objections=0,
        ).model_dump(),
    }
    legacy_report = DecisionReport.model_validate(legacy_payload)
    assert legacy_report.not_applicable_notes == []


def test_citation_audit_and_confidence_behavior_unchanged() -> None:
    state = _base_state(
        judge_claims=[
            Claim(
                id="C1",
                text="Valid cited claim.",
                claim_type="source-cited",
                source_ids=["SYN-1A"],
                is_key_claim=True,
            ),
            Claim(
                id="C2",
                text="Unsupported claim.",
                claim_type="source-cited",
                source_ids=["FAKE-99"],
                is_key_claim=True,
            ),
        ]
    )
    result = asyncio.run(run_verifier(state))
    report = result["report"]
    assert result["raw_invented_citations"] == ["claim:C2:FAKE-99"]
    assert report.rejected_citations == ["claim:C2:FAKE-99"]
    assert report.downgraded_claim_ids == ["C2"]
    assert report.claims[1].claim_type == "assumption"
    assert report.confidence.level == "medium"
