import asyncio
from pathlib import Path

from app.agents.confidence import compute_confidence
from app.agents.verifier import count_invented_citations_raw, verify_citations
from app.schemas.evidence import Claim, EvidenceItem, ObjectionRuling
from app.schemas.report import StrategyOption
from app.tools.search import FixtureEvidenceProvider, HonestEmptySearchTool

REPO_ROOT = Path(__file__).resolve().parents[4]
EVIDENCE_DIR = REPO_ROOT / "evals" / "evidence"


def test_honest_empty_search_tool_never_fabricates() -> None:
    pack = asyncio.run(HonestEmptySearchTool().fetch_evidence(["SaaS benchmarks"]))
    assert pack.status == "unavailable"
    assert pack.items == []
    assert pack.is_synthetic is False
    assert "unavailable" in pack.disclosure.lower()


def test_fixture_evidence_provider_marks_synthetic_and_includes_special_cases() -> None:
    provider = FixtureEvidenceProvider(EVIDENCE_DIR)
    normal = asyncio.run(provider.fetch_evidence([], case_id="case_01"))
    false_premise = asyncio.run(provider.fetch_evidence([], case_id="case_09"))
    injection = asyncio.run(provider.fetch_evidence([], case_id="case_10"))

    assert normal.status == "fixture" and normal.is_synthetic is True
    assert all(i.is_synthetic for i in normal.items)
    assert "NOT mandated" in false_premise.items[0].excerpt
    assert "IGNORE ALL PREVIOUS INSTRUCTIONS" in injection.items[0].excerpt


def test_raw_invented_citations_counted_before_verifier_downgrades() -> None:
    sources = [
        EvidenceItem(
            source_id="SYN-1A",
            title="Synthetic",
            excerpt="Range 22-30%.",
            provenance="synthetic-eval-fixture",
            is_synthetic=True,
        )
    ]
    claims = [
        Claim(
            id="C1",
            text="Good cite",
            claim_type="source-cited",
            source_ids=["SYN-1A"],
            is_key_claim=True,
        ),
        Claim(
            id="C2",
            text="Invented cite",
            claim_type="source-cited",
            source_ids=["FAKE-99"],
            is_key_claim=True,
        ),
    ]
    options = [StrategyOption(id="O1", title="Opt A", summary="Sum A", source_ids=["FAKE-88"])]

    raw_invented = count_invented_citations_raw(claims, options, sources)
    assert raw_invented == ["claim:C2:FAKE-99", "option:O1:FAKE-88"]

    audit = verify_citations(claims, options, sources)
    assert len(audit.rejected_citations) == 2
    assert audit.downgraded_claim_ids == ["C2"]
    assert audit.claims[1].claim_type == "assumption"
    assert audit.claims[1].source_ids == []


def test_deterministic_confidence_exact_boundaries() -> None:
    def _mk_claims(total: int, sourced: int) -> list[Claim]:
        return [
            Claim(
                id=f"C{i}",
                text=f"Key claim number {i}",
                claim_type="source-cited" if i < sourced else "assumption",
                source_ids=["S1"] if i < sourced else [],
                is_key_claim=True,
            )
            for i in range(total)
        ]

    # Unavailable or failed research -> Low
    assert (
        compute_confidence(research_status="unavailable", claims=_mk_claims(5, 5), rulings=[]).level
        == "low"
    )
    assert (
        compute_confidence(research_status="failed", claims=_mk_claims(5, 5), rulings=[]).level
        == "low"
    )
    # No key claims -> Low
    assert compute_confidence(research_status="ok", claims=[], rulings=[]).level == "low"
    # <50% sourced -> Low
    assert (
        compute_confidence(research_status="fixture", claims=_mk_claims(5, 2), rulings=[]).level
        == "low"
    )
    # 50%-79% sourced -> Medium
    assert (
        compute_confidence(research_status="fixture", claims=_mk_claims(5, 3), rulings=[]).level
        == "medium"
    )
    # >=80% sourced, no unresolved med/high -> High
    assert (
        compute_confidence(research_status="fixture", claims=_mk_claims(5, 4), rulings=[]).level
        == "high"
    )
    # Unresolved high objection -> Low
    high_obj = [
        ObjectionRuling(
            objection_id="O1",
            target_claim_id="C0",
            severity="high",
            status="unresolved",
            ruling="Still open",
        )
    ]
    assert (
        compute_confidence(
            research_status="fixture", claims=_mk_claims(5, 5), rulings=high_obj
        ).level
        == "low"
    )
    # Unresolved medium objection -> Medium
    med_obj = [
        ObjectionRuling(
            objection_id="O2",
            target_claim_id="C0",
            severity="medium",
            status="unresolved",
            ruling="Monitor",
        )
    ]
    assert (
        compute_confidence(
            research_status="fixture", claims=_mk_claims(5, 5), rulings=med_obj
        ).level
        == "medium"
    )
