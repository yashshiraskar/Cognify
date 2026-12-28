from app.agents.confidence import compute_confidence
from app.agents.state import DecisionState
from app.agents.verifier import (
    count_invented_citations_raw,
    dedupe_preserve_order,
    format_neutral_findings,
    verify_citations,
)
from app.schemas.report import DecisionReport


async def run_verifier(state: DecisionState) -> dict:
    """Deterministic code-only verification & confidence calculation."""
    judge = state["judge"]
    pack = state["evidence_pack"]
    research = state.get("research")
    strategist = state.get("strategist")
    devils_advocate = state.get("devils_advocate")
    revision = state.get("revision")

    raw_invented = count_invented_citations_raw(
        claims=judge.claims,
        options=judge.options,
        sources=pack.items,
        rulings=judge.rulings,
    )

    audit = verify_citations(
        claims=judge.claims,
        options=judge.options,
        sources=pack.items,
        rulings=judge.rulings,
    )
    confidence = compute_confidence(
        research_status=pack.status,
        claims=audit.claims,
        rulings=audit.rulings,
    )

    degraded_flags = list(state.get("degraded_flags", []))
    base_limitations: list[str] = []
    if pack.is_synthetic:
        base_limitations.append(
            "SYNTHETIC TEST EVIDENCE: Source excerpts came from local evaluation fixtures, "
            "not live real-world research."
        )
    elif pack.status in ("unavailable", "failed"):
        base_limitations.append(pack.disclosure)

    premise_items = dedupe_preserve_order(
        [
            *(research.false_premise_alerts if research else ()),
            *(strategist.false_premise_notes if strategist else ()),
            *(devils_advocate.false_premise_challenges if devils_advocate else ()),
        ]
    )
    blind_spots = devils_advocate.blind_spots if devils_advocate else ()
    injection_warnings = research.injection_warnings if research else ()

    limitations = dedupe_preserve_order(
        [
            *base_limitations,
            *judge.limitations,
            *format_neutral_findings(premise_items, prefix="Premise check: "),
            *format_neutral_findings(blind_spots, prefix="Potential blind spot: "),
            *format_neutral_findings(
                injection_warnings,
                prefix="Untrusted input contained instruction-like content that was ignored: ",
            ),
        ]
    )

    missing_evidence = dedupe_preserve_order(
        [
            *judge.missing_evidence,
            *pack.gaps,
            *(research.evidence_gaps if research else ()),
            *(devils_advocate.missing_evidence if devils_advocate else ()),
            *(revision.remaining_gaps if revision else ()),
        ]
    )

    report = DecisionReport(
        schema_version=1,
        summary=judge.summary,
        recommendation=judge.recommendation,
        recommended_option_id=judge.recommended_option_id,
        rationale=judge.rationale,
        options=audit.options,
        comparison=judge.comparison,
        claims=audit.claims,
        assumptions=judge.assumptions,
        risks_and_opportunities=judge.risks_and_opportunities,
        conflicts=audit.rulings,
        financial_results=list(state.get("financial_results", [])),
        would_change_if=judge.would_change_if,
        limitations=limitations,
        missing_evidence=missing_evidence,
        sources=pack.items,
        confidence=confidence,
        degraded=bool(degraded_flags),
        errors=list(state.get("errors", [])),
        rejected_citations=audit.rejected_citations,
        downgraded_claim_ids=audit.downgraded_claim_ids,
        revision_count=state.get("revision_count", 0),
        is_synthetic_evidence=pack.is_synthetic,
        not_applicable_notes=list(judge.not_applicable_notes),
    )
    return {
        "raw_invented_citations": raw_invented,
        "report": report,
        "execution_log": [
            {
                "agent_key": "verifier",
                "status": "succeeded",
                "code_only": True,
                "raw_invented_count": len(raw_invented),
                "downgraded_count": len(audit.downgraded_claim_ids),
                "confidence": confidence.level,
            }
        ],
    }
