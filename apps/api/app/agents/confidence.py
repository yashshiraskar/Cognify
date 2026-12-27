"""Deterministic confidence calculation (pure Python, never LLM-invented).

Rules (Section 12 Clarifications):
- Key claims are those the recommendation relies on (`is_key_claim=True`).
- Low: research failed or is unavailable, NO key claims exist,
  under 50% of key claims are sourced, or a `high` objection is unresolved.
- High: at least 80% of key claims are sourced AND no `medium` or `high`
  objection is unresolved.
- Otherwise Medium.
"""

from app.schemas.evidence import Claim, ObjectionRuling, ResearchStatus
from app.schemas.report import ConfidenceBreakdown


def compute_confidence(
    *,
    research_status: ResearchStatus,
    claims: list[Claim],
    rulings: list[ObjectionRuling],
) -> ConfidenceBreakdown:
    key_claims = [c for c in claims if c.is_key_claim]
    total_key = len(key_claims)
    sourced_key = sum(1 for c in key_claims if c.claim_type == "source-cited" and c.source_ids)
    ratio = (sourced_key / total_key) if total_key > 0 else 0.0

    unresolved_high = sum(
        1 for r in rulings if r.severity == "high" and r.status in ("unresolved", "open")
    )
    unresolved_medium = sum(
        1 for r in rulings if r.severity == "medium" and r.status in ("unresolved", "open")
    )

    reasons: list[str] = []
    if research_status in ("failed", "unavailable"):
        reasons.append(f"Research status is '{research_status}'.")
    if total_key == 0:
        reasons.append("No key claims were identified for the recommendation.")
    elif ratio < 0.5:
        reasons.append(f"Under 50% of key claims are source-cited ({sourced_key}/{total_key}).")
    if unresolved_high > 0:
        reasons.append(f"{unresolved_high} high-severity objection(s) remain unresolved.")

    if reasons:
        return ConfidenceBreakdown(
            level="low",
            research_status=research_status,
            total_key_claims=total_key,
            sourced_key_claims=sourced_key,
            sourced_ratio=round(ratio, 4),
            unresolved_high_objections=unresolved_high,
            unresolved_medium_objections=unresolved_medium,
            reasons=reasons,
        )

    if ratio >= 0.8 and unresolved_medium == 0:
        return ConfidenceBreakdown(
            level="high",
            research_status=research_status,
            total_key_claims=total_key,
            sourced_key_claims=sourced_key,
            sourced_ratio=round(ratio, 4),
            unresolved_high_objections=0,
            unresolved_medium_objections=0,
            reasons=[
                f"At least 80% of key claims are source-cited ({sourced_key}/{total_key}) "
                "with no medium or high unresolved objections."
            ],
        )

    medium_reasons: list[str] = []
    if ratio < 0.8:
        medium_reasons.append(
            f"Source-cited key claims at {sourced_key}/{total_key} (below 80% High threshold)."
        )
    if unresolved_medium > 0:
        medium_reasons.append(f"{unresolved_medium} medium-severity objection(s) unresolved.")
    return ConfidenceBreakdown(
        level="medium",
        research_status=research_status,
        total_key_claims=total_key,
        sourced_key_claims=sourced_key,
        sourced_ratio=round(ratio, 4),
        unresolved_high_objections=unresolved_high,
        unresolved_medium_objections=unresolved_medium,
        reasons=medium_reasons,
    )
