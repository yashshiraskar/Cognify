import asyncio
import json

from app.agents.nodes._helpers import (
    AgentRuntime,
    format_untrusted_evidence,
    format_untrusted_request,
    resolve_model,
)
from app.agents.prompts.revision import SYSTEM_INSTRUCTION
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.agents.state import DecisionState
from app.llm.base import LLMError
from app.llm.budget import BudgetExhaustedError
from app.llm.executor import execute_structured_call
from app.schemas.report import RevisionOutput


async def run_revision(state: DecisionState, runtime: AgentRuntime) -> dict:
    mode = state.get("mode", "normal")
    model = resolve_model("revision", mode, runtime.settings)
    high_objections = [
        o.model_dump()
        for o in state["devils_advocate"].objections
        if o.severity == "high" and o.status != "addressed"
    ]
    high_json = json.dumps(high_objections, ensure_ascii=True)
    prompt = (
        f"{format_untrusted_request(state['request'])}\n\n"
        f"{format_untrusted_evidence(state['evidence_pack'])}\n\n"
        f"High-severity objections to address:\n{high_json}\n\n"
        "Return a RevisionOutput JSON object revising only affected claims."
    )
    try:
        parsed, _raw, attempts = await execute_structured_call(
            provider=runtime.provider,
            budget=runtime.budget,
            agent_key="revision",
            prompt_version=PROMPT_VERSIONS["revision"],
            model=model,
            system_instruction=SYSTEM_INSTRUCTION,
            prompt=prompt,
            schema=RevisionOutput,
            max_output_tokens=runtime.settings.max_output_tokens_revision,
            max_repair_tokens=runtime.settings.max_output_tokens_repair,
            timeout_seconds=runtime.model_call_timeout_seconds,
            max_transient_retries=runtime.max_transient_retries,
            max_schema_repairs=runtime.max_schema_repairs,
            backoff_base_seconds=runtime.backoff_base_seconds,
            backoff_jitter_seconds=runtime.backoff_jitter_seconds,
            rate_limiter=runtime.rate_limiter,
        )
        return {
            "revision": parsed,
            "revision_count": state.get("revision_count", 0) + 1,
            "execution_log": [
                {
                    "agent_key": "revision",
                    "model": model,
                    "prompt_version": PROMPT_VERSIONS["revision"],
                    "attempts": attempts,
                    "status": "succeeded",
                }
            ],
        }
    except asyncio.CancelledError:
        raise
    except BudgetExhaustedError:
        return {
            "revision_count": state.get("revision_count", 0),
            "degraded_flags": ["revision_skipped_budget_cap"],
            "errors": ["revision_skipped: budget_cap"],
            "execution_log": [
                {
                    "agent_key": "revision",
                    "model": model,
                    "prompt_version": PROMPT_VERSIONS["revision"],
                    "status": "skipped",
                    "error_code": "budget_cap",
                }
            ],
        }
    except LLMError as exc:
        return {
            "revision_count": state.get("revision_count", 0),
            "degraded_flags": ["revision_skipped_llm_error"],
            "errors": [f"revision_skipped: {exc.code}"],
            "execution_log": [
                {
                    "agent_key": "revision",
                    "model": model,
                    "prompt_version": PROMPT_VERSIONS["revision"],
                    "status": "skipped",
                    "error_code": exc.code,
                }
            ],
        }
