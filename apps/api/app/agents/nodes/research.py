import asyncio

from app.agents.nodes._helpers import (
    AgentRuntime,
    format_untrusted_evidence,
    format_untrusted_request,
    resolve_model,
)
from app.agents.prompts.research import SYSTEM_INSTRUCTION
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.agents.state import DecisionState
from app.core.limits import DEPTH_SEARCH_BUDGET
from app.llm.base import LLMError
from app.llm.budget import BudgetExhaustedError
from app.llm.executor import execute_structured_call
from app.schemas.evidence import EvidencePack, ResearchOutput


async def run_research(state: DecisionState, runtime: AgentRuntime) -> dict:
    request = state["request"]
    plan = state["plan"]
    mode = state.get("mode", "normal")
    max_items = DEPTH_SEARCH_BUDGET.get(request.depth, 6)

    preloaded = state.get("evidence_pack")
    if preloaded is not None:
        pack = preloaded
    else:
        try:
            pack = await runtime.search_tool.fetch_evidence(
                plan.search_queries,
                case_id=state.get("case_id"),
                max_items=max_items,
            )
        except Exception as exc:
            pack = EvidencePack(
                status="failed",
                items=[],
                disclosure=(
                    f"Evidence provider failed ({type(exc).__name__}); report is unverified."
                ),
                is_synthetic=mode == "evaluation",
                gaps=["Search tool raised an exception."],
            )

    # Honest short-circuit when no evidence items exist: never spend LLM tokens fabricating facts.
    if not pack.items:
        research = ResearchOutput(
            findings_summary=pack.disclosure,
            key_facts=[],
            evidence_gaps=pack.gaps or ["No evidence sources available."],
            false_premise_alerts=[],
            injection_warnings=[],
        )
        flags = ["research_unavailable"] if pack.status in ("unavailable", "failed") else []
        return {
            "evidence_pack": pack,
            "research": research,
            "degraded_flags": flags,
            "execution_log": [
                {
                    "agent_key": "research",
                    "status": "succeeded" if pack.status != "failed" else "failed",
                    "research_status": pack.status,
                    "source_count": 0,
                }
            ],
        }

    model = resolve_model("research", mode, runtime.settings)
    prompt = (
        f"{format_untrusted_request(request)}\n\n"
        f"Plan summary: {plan.decision_summary}\n"
        f"Sub-questions: {plan.sub_questions}\n\n"
        f"{format_untrusted_evidence(pack)}\n\n"
        "Synthesize ONLY the evidence above into a ResearchOutput JSON object."
    )
    try:
        parsed, _raw, attempts = await execute_structured_call(
            provider=runtime.provider,
            budget=runtime.budget,
            agent_key="research",
            prompt_version=PROMPT_VERSIONS["research"],
            model=model,
            system_instruction=SYSTEM_INSTRUCTION,
            prompt=prompt,
            schema=ResearchOutput,
            max_output_tokens=runtime.settings.max_output_tokens_research,
            max_repair_tokens=runtime.settings.max_output_tokens_repair,
            timeout_seconds=runtime.model_call_timeout_seconds,
            max_transient_retries=runtime.max_transient_retries,
            max_schema_repairs=runtime.max_schema_repairs,
            backoff_base_seconds=runtime.backoff_base_seconds,
            backoff_jitter_seconds=runtime.backoff_jitter_seconds,
            rate_limiter=runtime.rate_limiter,
        )
        return {
            "evidence_pack": pack,
            "research": parsed,
            "execution_log": [
                {
                    "agent_key": "research",
                    "model": model,
                    "prompt_version": PROMPT_VERSIONS["research"],
                    "attempts": attempts,
                    "status": "succeeded",
                    "research_status": pack.status,
                    "source_count": len(pack.items),
                }
            ],
        }
    except asyncio.CancelledError:
        raise
    except (BudgetExhaustedError, LLMError) as exc:
        code = "budget_exhausted" if isinstance(exc, BudgetExhaustedError) else exc.code
        failed_pack = pack.model_copy(
            update={
                "status": "failed",
                "disclosure": (
                    f"Research synthesis failed ({code}). Proceeding with degraded state; "
                    "confidence is downgraded to low."
                ),
                "gaps": list(dict.fromkeys([*pack.gaps, f"Research synthesis failed: {code}"])),
            }
        )
        failed_research = ResearchOutput(
            findings_summary=failed_pack.disclosure,
            key_facts=[],
            evidence_gaps=failed_pack.gaps,
            false_premise_alerts=[],
            injection_warnings=[],
        )
        return {
            "evidence_pack": failed_pack,
            "research": failed_research,
            "errors": [f"research_failed: {code}"],
            "degraded_flags": ["research_synthesis_failed"],
            "execution_log": [
                {
                    "agent_key": "research",
                    "model": model,
                    "prompt_version": PROMPT_VERSIONS["research"],
                    "status": "failed",
                    "research_status": "failed",
                    "error_code": code,
                    "source_count": len(pack.items),
                }
            ],
        }
