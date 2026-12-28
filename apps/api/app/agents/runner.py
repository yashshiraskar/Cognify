"""High-level entry points enforcing run-level timeout (8 min) and clean cancellation."""

import asyncio
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from app.agents.baseline import BaselineRunResult, run_baseline
from app.agents.graph import build_decision_graph
from app.agents.nodes._helpers import AgentRuntime
from app.core.config import Settings, get_settings
from app.core.limits import DEFAULT_LIMITS
from app.llm.base import LLMProvider
from app.llm.budget import BudgetManager
from app.llm.rate_limiter import ModelRateLimiter
from app.schemas.analysis import AnalysisRequest, ExecutionMode
from app.schemas.evidence import EvidencePack
from app.schemas.report import DecisionReport
from app.schemas.usage import BudgetSummary
from app.tools.search import HonestEmptySearchTool, SearchTool


@dataclass(frozen=True)
class GraphRunResult:
    report: DecisionReport
    raw_judge_json: str
    raw_invented_citations: list[str]
    execution_log: list[dict[str, Any]]
    budget_summary: BudgetSummary
    usage_records: list[dict[str, Any]]


async def run_decision_pipeline(
    request: AnalysisRequest,
    *,
    provider: LLMProvider,
    search_tool: SearchTool | None = None,
    evidence_pack: EvidencePack | None = None,
    settings: Settings | None = None,
    mode: ExecutionMode = "normal",
    case_id: str | None = None,
    cap_usd: float | None = None,
    budget_manager: BudgetManager | None = None,
    rate_limiter: ModelRateLimiter | None = None,
    run_timeout_seconds: float = DEFAULT_LIMITS.run_timeout_seconds,
    model_call_timeout_seconds: float = DEFAULT_LIMITS.model_call_timeout_seconds,
    backoff_base_seconds: float = DEFAULT_LIMITS.retry_backoff_base_seconds,
    backoff_jitter_seconds: float = DEFAULT_LIMITS.retry_backoff_jitter_seconds,
    pricing_date: date | datetime | None = None,
) -> GraphRunResult:
    cfg = settings or get_settings()
    budget = (
        budget_manager
        if budget_manager is not None
        else BudgetManager(
            cap_usd=cap_usd if cap_usd is not None else cfg.run_cost_cap_usd,
            as_of=pricing_date,
        )
    )
    record_offset = len(budget.records)
    tool = search_tool or HonestEmptySearchTool()
    runtime = AgentRuntime(
        provider=provider,
        budget=budget,
        search_tool=tool,
        settings=cfg,
        model_call_timeout_seconds=model_call_timeout_seconds,
        backoff_base_seconds=backoff_base_seconds,
        backoff_jitter_seconds=backoff_jitter_seconds,
        rate_limiter=rate_limiter,
    )
    compiled = build_decision_graph(runtime)
    initial_state: dict[str, Any] = {
        "request": request,
        "mode": mode,
        "case_id": case_id,
        "revision_count": 0,
        "errors": [],
        "execution_log": [],
        "degraded_flags": [],
    }
    if evidence_pack is not None:
        initial_state["evidence_pack"] = evidence_pack
    final_state = await asyncio.wait_for(
        compiled.ainvoke(initial_state),
        timeout=run_timeout_seconds,
    )
    summary = await budget.summary()
    return GraphRunResult(
        report=final_state["report"],
        raw_judge_json=final_state.get("judge_raw_json", ""),
        raw_invented_citations=final_state.get("raw_invented_citations", []),
        execution_log=final_state.get("execution_log", []),
        budget_summary=summary,
        usage_records=[r.model_dump(mode="json") for r in budget.records_since(record_offset)],
    )


async def run_baseline_pipeline(
    request: AnalysisRequest,
    *,
    provider: LLMProvider,
    search_tool: SearchTool | None = None,
    evidence_pack: EvidencePack | None = None,
    settings: Settings | None = None,
    mode: ExecutionMode = "normal",
    case_id: str | None = None,
    cap_usd: float | None = None,
    budget_manager: BudgetManager | None = None,
    rate_limiter: ModelRateLimiter | None = None,
    run_timeout_seconds: float = DEFAULT_LIMITS.run_timeout_seconds,
    model_call_timeout_seconds: float = DEFAULT_LIMITS.model_call_timeout_seconds,
    backoff_base_seconds: float = DEFAULT_LIMITS.retry_backoff_base_seconds,
    backoff_jitter_seconds: float = DEFAULT_LIMITS.retry_backoff_jitter_seconds,
    pricing_date: date | datetime | None = None,
) -> tuple[BaselineRunResult, BudgetSummary, list[dict[str, Any]]]:
    cfg = settings or get_settings()
    budget = (
        budget_manager
        if budget_manager is not None
        else BudgetManager(
            cap_usd=cap_usd if cap_usd is not None else cfg.run_cost_cap_usd,
            as_of=pricing_date,
        )
    )
    record_offset = len(budget.records)
    tool = search_tool or HonestEmptySearchTool()
    runtime = AgentRuntime(
        provider=provider,
        budget=budget,
        search_tool=tool,
        settings=cfg,
        model_call_timeout_seconds=model_call_timeout_seconds,
        backoff_base_seconds=backoff_base_seconds,
        backoff_jitter_seconds=backoff_jitter_seconds,
        rate_limiter=rate_limiter,
    )
    result = await asyncio.wait_for(
        run_baseline(
            request,
            runtime,
            mode=mode,
            case_id=case_id,
            evidence_pack=evidence_pack,
        ),
        timeout=run_timeout_seconds,
    )
    summary = await budget.summary()
    return (
        result,
        summary,
        [r.model_dump(mode="json") for r in budget.records_since(record_offset)],
    )
