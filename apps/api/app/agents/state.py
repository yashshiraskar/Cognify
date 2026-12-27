"""Typed shared state for Cognify's fixed LangGraph execution pipeline.

Uses safe reducers (`operator.add`) for parallel branches (Financial | Strategist)
so concurrent node writes never overwrite each other.
"""

import operator
from typing import Annotated, Any, TypedDict

from app.schemas.analysis import AnalysisRequest, ExecutionMode, PlanOutput
from app.schemas.evidence import (
    EvidencePack,
    ResearchOutput,
)
from app.schemas.report import (
    DecisionReport,
    DevilsAdvocateOutput,
    FinancialCalculationResult,
    FinancialLLMOutput,
    JudgeOutput,
    RevisionOutput,
    StrategistOutput,
)


class DecisionState(TypedDict, total=False):
    request: AnalysisRequest
    mode: ExecutionMode
    case_id: str | None

    plan: PlanOutput
    evidence_pack: EvidencePack
    research: ResearchOutput

    financial_raw: FinancialLLMOutput
    financial_results: list[FinancialCalculationResult]
    strategist: StrategistOutput

    devils_advocate: DevilsAdvocateOutput
    revision: RevisionOutput
    revision_count: int

    judge: JudgeOutput
    judge_raw_json: str
    raw_invented_citations: list[str]
    report: DecisionReport

    # Safe parallel-branch append reducers
    errors: Annotated[list[str], operator.add]
    execution_log: Annotated[list[dict[str, Any]], operator.add]
    degraded_flags: Annotated[list[str], operator.add]
