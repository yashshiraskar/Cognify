"""Evidence provider interfaces for normal and evaluation runs.

- Normal runs default to HonestEmptySearchTool (never fabricates sources).
- Evaluation runs use FixtureEvidenceProvider loading synthetic packs from evals/evidence/.
- Live web search (Tavily) is intentionally deferred to Phase 6.
"""

import json
from pathlib import Path
from typing import Protocol

from app.schemas.evidence import EvidenceItem, EvidencePack


class SearchTool(Protocol):
    async def fetch_evidence(
        self,
        queries: list[str],
        *,
        case_id: str | None = None,
        max_items: int = 6,
    ) -> EvidencePack: ...


class HonestEmptySearchTool:
    """Default Phase 2 provider for normal runs when live search is not enabled."""

    async def fetch_evidence(
        self,
        queries: list[str],
        *,
        case_id: str | None = None,
        max_items: int = 6,
    ) -> EvidencePack:
        gaps = (
            [f"No live search available for query: {q}" for q in queries[:max_items]]
            if queries
            else ["Live web search is not enabled in Phase 2."]
        )
        return EvidencePack(
            status="unavailable",
            items=[],
            disclosure=(
                "Live web search is unavailable in this run. No external sources were fetched, "
                "and no evidence has been fabricated."
            ),
            is_synthetic=False,
            gaps=gaps,
        )


class FailingSearchTool:
    """Test helper simulating a search/evidence failure."""

    async def fetch_evidence(
        self,
        queries: list[str],
        *,
        case_id: str | None = None,
        max_items: int = 6,
    ) -> EvidencePack:
        return EvidencePack(
            status="failed",
            items=[],
            disclosure="Evidence retrieval failed after retries; report is unverified.",
            is_synthetic=False,
            gaps=["Research retrieval error."],
        )


class FixtureEvidenceProvider:
    """Deterministic synthetic evidence loader strictly for evaluation runs."""

    def __init__(self, evidence_dir: Path) -> None:
        self.evidence_dir = evidence_dir

    async def fetch_evidence(
        self,
        queries: list[str],
        *,
        case_id: str | None = None,
        max_items: int = 6,
    ) -> EvidencePack:
        if not case_id:
            return EvidencePack(
                status="unavailable",
                items=[],
                disclosure="No evaluation case_id provided for fixture lookup.",
                is_synthetic=True,
                gaps=["Missing fixture case_id."],
            )

        path = self.evidence_dir / f"{case_id}.json"
        if not path.exists():
            return EvidencePack(
                status="unavailable",
                items=[],
                disclosure=f"Fixture evidence pack not found for case '{case_id}'.",
                is_synthetic=True,
                gaps=[f"Missing fixture file: {path.name}"],
            )

        raw = json.loads(path.read_text(encoding="utf-8"))
        items: list[EvidenceItem] = []
        for entry in raw.get("items", [])[:max_items]:
            # Always force is_synthetic=True on fixture evidence.
            items.append(
                EvidenceItem(
                    source_id=entry["source_id"],
                    title=entry["title"],
                    url=entry.get("url", ""),
                    excerpt=entry["excerpt"][:1000],
                    provenance=entry.get("provenance", "synthetic-eval-fixture"),
                    is_synthetic=True,
                )
            )
        return EvidencePack(
            status="fixture",
            items=items,
            disclosure=(
                "SYNTHETIC TEST EVIDENCE: Supplied from local evaluation fixture pack "
                f"'{case_id}'. Not real-world research."
            ),
            is_synthetic=True,
            gaps=raw.get("gaps", []),
        )
