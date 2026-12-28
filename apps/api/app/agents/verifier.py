"""Code-only citation verifier.

Important honesty constraint:
Code can only confirm that a referenced `source_id` exists in the supplied
evidence pack — NOT that the excerpt semantically supports the claim.
Therefore verified-by-ID claims are labelled `source-cited`, never `verified`.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from app.schemas.evidence import Claim, EvidenceItem, ObjectionRuling
from app.schemas.report import CriterionScore, StrategyOption

_NON_WORD_RE = re.compile(r"[\W_]+")


def _normalize_dedupe_key(text: str) -> str:
    return _NON_WORD_RE.sub(" ", text.lower()).strip()


def dedupe_preserve_order(items: Iterable[str]) -> list[str]:
    """Strip entries, drop blanks, and deduplicate by normalized lowercase key."""
    seen: set[str] = set()
    result: list[str] = []
    for raw in items:
        cleaned = raw.strip()
        if not cleaned:
            continue
        key = _normalize_dedupe_key(cleaned)
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(cleaned)
    return result


def format_neutral_findings(items: Iterable[str], *, prefix: str) -> list[str]:
    """Deduplicate upstream findings and apply neutral user-facing phrasing."""
    return [f"{prefix}{item}" for item in dedupe_preserve_order(items)]


@dataclass
class CitationAuditResult:
    claims: list[Claim]
    options: list[StrategyOption]
    rulings: list[ObjectionRuling]
    rejected_citations: list[str]
    downgraded_claim_ids: list[str]


def count_invented_citations_raw(
    claims: list[Claim],
    options: list[StrategyOption],
    sources: list[EvidenceItem],
    rulings: list[ObjectionRuling] | None = None,
) -> list[str]:
    """Count unknown citation IDs on RAW model output BEFORE verifier cleanup."""
    valid_ids = {s.source_id for s in sources}
    invented: list[str] = []

    for claim in claims:
        for sid in claim.source_ids:
            if sid not in valid_ids:
                invented.append(f"claim:{claim.id}:{sid}")

    for opt in options:
        for sid in opt.source_ids:
            if sid not in valid_ids:
                invented.append(f"option:{opt.id}:{sid}")

    for ruling in rulings or []:
        for sid in ruling.supporting_source_ids:
            if sid not in valid_ids:
                invented.append(f"ruling:{ruling.objection_id}:{sid}")

    return invented


def verify_citations(
    claims: list[Claim],
    options: list[StrategyOption],
    sources: list[EvidenceItem],
    rulings: list[ObjectionRuling] | None = None,
) -> CitationAuditResult:
    """Strip unknown citation IDs and downgrade unsupported `source-cited` claims."""
    valid_ids = {s.source_id for s in sources}
    rejected: list[str] = []
    downgraded: list[str] = []

    cleaned_claims: list[Claim] = []
    for claim in claims:
        kept_ids: list[str] = []
        for sid in claim.source_ids:
            if sid in valid_ids:
                kept_ids.append(sid)
            else:
                rejected.append(f"claim:{claim.id}:{sid}")

        new_type = claim.claim_type
        reason = claim.downgraded_reason
        if new_type == "source-cited" and not kept_ids:
            new_type = "assumption"
            reason = "Downgraded: no valid source_id exists in supplied evidence."
            downgraded.append(claim.id)

        cleaned_claims.append(
            claim.model_copy(
                update={
                    "source_ids": kept_ids,
                    "claim_type": new_type,
                    "downgraded_reason": reason,
                }
            )
        )

    cleaned_options: list[StrategyOption] = []
    for opt in options:
        kept_ids = []
        for sid in opt.source_ids:
            if sid in valid_ids:
                kept_ids.append(sid)
            else:
                rejected.append(f"option:{opt.id}:{sid}")
        cleaned_options.append(opt.model_copy(update={"source_ids": kept_ids}))

    cleaned_rulings: list[ObjectionRuling] = []
    for ruling in rulings or []:
        kept_ids = []
        for sid in ruling.supporting_source_ids:
            if sid in valid_ids:
                kept_ids.append(sid)
            else:
                rejected.append(f"ruling:{ruling.objection_id}:{sid}")
        cleaned_rulings.append(ruling.model_copy(update={"supporting_source_ids": kept_ids}))

    return CitationAuditResult(
        claims=cleaned_claims,
        options=cleaned_options,
        rulings=cleaned_rulings,
        rejected_citations=rejected,
        downgraded_claim_ids=downgraded,
    )


def validate_option_coverage(
    options: list[StrategyOption],
    comparison: list[CriterionScore],
    criteria: list[str],
) -> list[str]:
    """Return human-readable semantic errors if options lack coverage on criteria."""
    errors: list[str] = []
    option_ids = {o.id for o in options}
    covered = {(c.option_id, c.criterion.lower()) for c in comparison}
    for opt_id in option_ids:
        for criterion in criteria:
            if (opt_id, criterion.lower()) not in covered:
                errors.append(f"Missing criterion '{criterion}' evaluation for option '{opt_id}'.")
    return errors
