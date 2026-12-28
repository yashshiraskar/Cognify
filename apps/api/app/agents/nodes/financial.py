import asyncio

from app.agents.nodes._helpers import (
    AgentRuntime,
    format_untrusted_evidence,
    format_untrusted_request,
    resolve_model,
)
from app.agents.prompts.financial import SYSTEM_INSTRUCTION
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.agents.state import DecisionState
from app.llm.budget import BudgetExhaustedError
from app.llm.executor import execute_structured_call
from app.schemas.report import FinancialLLMOutput
from app.tools.calculator import calculate_scenarios


async def run_financial(state: DecisionState, runtime: AgentRuntime) -> dict:
    mode = state.get("mode", "normal")
    model = resolve_model("financial", mode, runtime.settings)
    prompt = (
        f"{format_untrusted_request(state['request'])}\n\n"
        f"Financial focus: {state['plan'].financial_focus}\n\n"
        f"{format_untrusted_evidence(state['evidence_pack'])}\n\n"
        "Return a FinancialLLMOutput JSON object with numeric scenario inputs. "
        "Python computes all derived metrics."
    )
    try:
        parsed, _raw, attempts = await execute_structured_call(
            provider=runtime.provider,
            budget=runtime.budget,
            agent_key="financial",
            prompt_version=PROMPT_VERSIONS["financial"],
            model=model,
            system_instruction=SYSTEM_INSTRUCTION,
            prompt=prompt,
            schema=FinancialLLMOutput,
            max_output_tokens=runtime.settings.max_output_tokens_financial,
            max_repair_tokens=runtime.settings.max_output_tokens_repair,
            timeout_seconds=runtime.model_call_timeout_seconds,
            max_transient_retries=runtime.max_transient_retries,
            max_schema_repairs=runtime.max_schema_repairs,
            backoff_base_seconds=runtime.backoff_base_seconds,
            backoff_jitter_seconds=runtime.backoff_jitter_seconds,
            rate_limiter=runtime.rate_limiter,
        )
        computed = calculate_scenarios(parsed.scenarios)
        return {
            "financial_raw": parsed,
            "financial_results": computed,
            "execution_log": [
                {
                    "agent_key": "financial",
                    "model": model,
                    "prompt_version": PROMPT_VERSIONS["financial"],
                    "attempts": attempts,
                    "status": "succeeded",
                }
            ],
        }
    except asyncio.CancelledError:
        raise
    except (BudgetExhaustedError, Exception) as exc:
        # Optional agent failure is disclosed honestly and never silently swallowed.
        code = "budget_exhausted" if isinstance(exc, BudgetExhaustedError) else type(exc).__name__
        return {
            "errors": [f"financial_failed: {code}"],
            "degraded_flags": ["optional_financial_failed"],
            "execution_log": [
                {
                    "agent_key": "financial",
                    "model": model,
                    "prompt_version": PROMPT_VERSIONS["financial"],
                    "status": "failed",
                    "error_code": code,
                }
            ],
        }
