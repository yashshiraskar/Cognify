import pytest
from pydantic import ValidationError

from app.schemas.analysis import AnalysisRequest
from app.schemas.evidence import Claim, Objection
from app.schemas.report import FinancialScenarioInput


def test_analysis_request_enforces_question_length_bounds() -> None:
    with pytest.raises(ValidationError):
        AnalysisRequest(question="Too short", category="business")

    req = AnalysisRequest(
        question="Should we expand into Europe now or wait until Q3 2027?",
        category="business",
    )
    assert req.depth == "standard"


def test_objection_severity_forbids_critical() -> None:
    for valid in ("low", "medium", "high"):
        obj = Objection(id="O1", target_claim_id="C1", argument="Valid objection", severity=valid)
        assert obj.severity == valid

    with pytest.raises(ValidationError):
        Objection(id="O2", target_claim_id="C1", argument="Bad severity", severity="critical")


def test_claim_type_uses_source_cited_never_verified() -> None:
    claim = Claim(
        id="C1",
        text="Synthetic benchmark range is 12%-18%.",
        claim_type="source-cited",
        source_ids=["SYN-1A"],
        is_key_claim=True,
    )
    assert claim.claim_type == "source-cited"

    with pytest.raises(ValidationError):
        Claim(id="C2", text="Should be rejected.", claim_type="verified", source_ids=["SYN-1A"])


def test_financial_inputs_reject_negative_amounts() -> None:
    with pytest.raises(ValidationError):
        FinancialScenarioInput(
            name="Bad",
            cash_on_hand_usd=-100,
            monthly_revenue_usd=0,
            monthly_expenses_usd=1000,
        )
