from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

ResearchStatus = Literal["ok", "unavailable", "failed", "fixture"]
# Code verifies only source-ID existence, never semantic entailment.
ClaimType = Literal["source-cited", "assumption", "estimate", "opinion"]
# Strictly low | medium | high (critical is intentionally disallowed).
ObjectionSeverity = Literal["low", "medium", "high"]
ObjectionStatus = Literal["open", "addressed", "unresolved"]
RiskKind = Literal["risk", "opportunity"]


class EvidenceItem(BaseModel):
    """A single bounded evidence excerpt supplied to agents or stored in a report."""

    source_id: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=1, max_length=240)
    url: str = Field(default="", max_length=500)
    excerpt: str = Field(min_length=1, max_length=1000)
    provenance: str = Field(min_length=1, max_length=120)
    is_synthetic: bool = False
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EvidencePack(BaseModel):
    """Result returned by a SearchTool / EvidenceProvider."""

    status: ResearchStatus
    items: list[EvidenceItem] = Field(default_factory=list)
    disclosure: str = Field(min_length=1, max_length=500)
    is_synthetic: bool = False
    gaps: list[str] = Field(default_factory=list)


class ResearchOutput(BaseModel):
    """Structured synthesis of supplied evidence without fabricating external sources."""

    findings_summary: str = Field(min_length=1, max_length=1000)
    key_facts: list["Claim"] = Field(default_factory=list, max_length=15)
    evidence_gaps: list[str] = Field(default_factory=list, max_length=10)
    false_premise_alerts: list[str] = Field(default_factory=list, max_length=6)
    injection_warnings: list[str] = Field(default_factory=list, max_length=6)


class Claim(BaseModel):
    """A discrete factual, estimated, assumed, or opinion claim."""

    id: str = Field(min_length=1, max_length=24)
    text: str = Field(min_length=5, max_length=600)
    claim_type: ClaimType
    source_ids: list[str] = Field(default_factory=list, max_length=10)
    agent_key: str = Field(default="unknown", max_length=40)
    is_key_claim: bool = False
    downgraded_reason: str | None = Field(default=None, max_length=240)


class Assumption(BaseModel):
    id: str = Field(min_length=1, max_length=24)
    text: str = Field(min_length=5, max_length=500)
    impact_if_wrong: str = Field(min_length=3, max_length=400)
    severity: ObjectionSeverity = "medium"


class RiskOpportunity(BaseModel):
    id: str = Field(min_length=1, max_length=24)
    kind: RiskKind = "risk"
    title: str = Field(min_length=3, max_length=140)
    description: str = Field(min_length=5, max_length=500)
    severity: ObjectionSeverity = "medium"
    mitigation: str = Field(default="", max_length=400)
    related_claim_ids: list[str] = Field(default_factory=list, max_length=6)


class Objection(BaseModel):
    """Devil's Advocate objection linked to a specific claim ID."""

    id: str = Field(min_length=1, max_length=24)
    target_claim_id: str = Field(min_length=1, max_length=24)
    argument: str = Field(min_length=5, max_length=700)
    severity: ObjectionSeverity
    status: ObjectionStatus = "open"
    suggested_fix: str = Field(default="", max_length=400)


class ObjectionRuling(BaseModel):
    """Judge ruling on an objection, kept explicit and evidence-based."""

    objection_id: str = Field(min_length=1, max_length=24)
    target_claim_id: str = Field(min_length=1, max_length=24)
    severity: ObjectionSeverity
    status: ObjectionStatus
    ruling: str = Field(min_length=5, max_length=600)
    supporting_source_ids: list[str] = Field(default_factory=list, max_length=6)


ResearchOutput.model_rebuild()
