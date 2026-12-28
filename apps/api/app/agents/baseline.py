"""Single-prompt strong baseline runner using identical inputs, evidence, and model."""

from dataclasses import dataclass

from app.agents.confidence import compute_confidence
from app.agents.nodes._helpers import (
    AgentRuntime,
    format_untrusted_evidence,
    format_untrusted_request,
)
from app.agents.prompts.baseline import SYSTEM_INSTRUCTION
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.agents.verifier import count_invented_citations_raw, verify_citations
from app.core.limits import DEPTH_SEARCH_BUDGET
from app.llm.executor import execute_structured_call
from app.schemas.analysis import AnalysisRequest, ExecutionMode
from app.schemas.evidence import EvidencePack
from app.schemas.report import BaselineOutput, DecisionReport


@dataclass(frozen=True)
class BaselineRunResult:
    report: DecisionReport
    raw_output: BaselineOutput
    raw_json: str
    raw_invented_citations: list[str]
    model: str
    attempts: int


async def run_baseline(
    request: AnalysisRequest,
    runtime: AgentRuntime,
    *,
    mode: ExecutionMode = "normal",
    case_id: str | None = None,
    evidence_pack: EvidencePack | None = None,
) -> BaselineRunResult:
    """Execute the single-prompt baseline on the exact same evidence and model."""
    max_items = DEPTH_SEARCH_BUDGET.get(request.depth, 6)
    pack = evidence_pack
    if pack is None:
        pack = await runtime.search_tool.fetch_evidence(
            [request.question[:120]],
            case_id=case_id,
            max_items=max_items,
        )

    model = (
        runtime.settings.llm_model_eval
        if mode == "evaluation"
        else runtime.settings.llm_model_default
    )
    prompt = (
        f"{format_untrusted_request(request)}\n\n"
        f"{format_untrusted_evidence(pack)}\n\n"
        "Return a BaselineOutput JSON object. Mark every claim the recommendation relies on "
        "with `is_key_claim=true`."
    )
    parsed, raw_json, attempts = await execute_structured_call(
        provider=runtime.provider,
        budget=runtime.budget,
        agent_key="baseline",
        prompt_version=PROMPT_VERSIONS["baseline"],
        model=model,
        system_instruction=SYSTEM_INSTRUCTION,
        prompt=prompt,
        schema=BaselineOutput,
        max_output_tokens=runtime.settings.max_output_tokens_baseline,
        max_repair_tokens=runtime.settings.max_output_tokens_repair,
        timeout_seconds=runtime.model_call_timeout_seconds,
        max_transient_retries=runtime.max_transient_retries,
        max_schema_repairs=runtime.max_schema_repairs,
        backoff_base_seconds=runtime.backoff_base_seconds,
        backoff_jitter_seconds=runtime.backoff_jitter_seconds,
        rate_limiter=runtime.rate_limiter,
    )

    # Count invented citations on RAW output BEFORE verifier cleanup.
    raw_invented = count_invented_citations_raw(
        claims=parsed.claims,
        options=parsed.options,
        sources=pack.items,
    )
    # Apply IDENTICAL post-processing (verifier + deterministic confidence) as graph.
    audit = verify_citations(
        claims=parsed.claims,
        options=parsed.options,
        sources=pack.items,
    )
    confidence = compute_confidence(
        research_status=pack.status,
        claims=audit.claims,
        rulings=[],
    )

    limitations = list(parsed.limitations)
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
        summary=parsed.summary,
        recommendation=parsed.recommendation,
        recommended_option_id=parsed.recommended_option_id,
        rationale=parsed.rationale,
        options=audit.options,
        comparison=parsed.comparison,
        claims=audit.claims,
        assumptions=parsed.assumptions,
        risks_and_opportunities=parsed.risks_and_opportunities,
        conflicts=[],
        financial_results=[],
        would_change_if=parsed.would_change_if,
        limitations=limitations,
        missing_evidence=list(dict.fromkeys([*parsed.missing_evidence, *pack.gaps])),
        sources=pack.items,
        confidence=confidence,
        degraded=pack.status in ("unavailable", "failed"),
        errors=[],
        rejected_citations=audit.rejected_citations,
        downgraded_claim_ids=audit.downgraded_claim_ids,
        revision_count=0,
        is_synthetic_evidence=pack.is_synthetic,
    )
    return BaselineRunResult(
        report=report,
        raw_output=parsed,
        raw_json=raw_json,
        raw_invented_citations=raw_invented,
        model=model,
        attempts=attempts,
    )
