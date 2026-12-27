from app.agents.confidence import compute_confidence
from app.agents.state import DecisionState
from app.agents.verifier import count_invented_citations_raw, verify_citations
from app.schemas.report import DecisionReport


async def run_verifier(state: DecisionState) -> dict:
    """Deterministic code-only verification & confidence calculation."""
    judge = state["judge"]
    pack = state["evidence_pack"]

    # Record invented citations on RAW output BEFORE verifier cleanup (for fair eval).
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
    limitations = list(judge.limitations)
    if pack.is_synthetic:
        limitations.insert(
            0,
            "SYNTHETIC TEST EVIDENCE: Source excerpts came from local evaluation fixtures, "
            "not live real-world research.",
        )
    elif pack.status in ("unavailable", "failed"):
        limitations.insert(0, pack.disclosure)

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
        missing_evidence=list(dict.fromkeys([*judge.missing_evidence, *pack.gaps])),
        sources=pack.items,
        confidence=confidence,
        degraded=bool(degraded_flags),
        errors=list(state.get("errors", [])),
        rejected_citations=audit.rejected_citations,
        downgraded_claim_ids=audit.downgraded_claim_ids,
        revision_count=state.get("revision_count", 0),
        is_synthetic_evidence=pack.is_synthetic,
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
