from app.agents.nodes._helpers import (
    AgentRuntime,
    format_untrusted_request,
    resolve_model,
)
from app.agents.prompts.planner import SYSTEM_INSTRUCTION
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.agents.state import DecisionState
from app.llm.executor import execute_structured_call
from app.schemas.analysis import PlanOutput


async def run_planner(state: DecisionState, runtime: AgentRuntime) -> dict:
    mode = state.get("mode", "normal")
    model = resolve_model("planner", mode, runtime.settings)
    prompt = (
        f"{format_untrusted_request(state['request'])}\n\n"
        "Return a structured PlanOutput JSON object."
    )
    parsed, _raw, attempts = await execute_structured_call(
        provider=runtime.provider,
        budget=runtime.budget,
        agent_key="planner",
        prompt_version=PROMPT_VERSIONS["planner"],
        model=model,
        system_instruction=SYSTEM_INSTRUCTION,
        prompt=prompt,
        schema=PlanOutput,
        max_output_tokens=runtime.settings.max_output_tokens_planner,
        max_repair_tokens=runtime.settings.max_output_tokens_repair,
        timeout_seconds=runtime.model_call_timeout_seconds,
        max_transient_retries=runtime.max_transient_retries,
        max_schema_repairs=runtime.max_schema_repairs,
        backoff_base_seconds=runtime.backoff_base_seconds,
        backoff_jitter_seconds=runtime.backoff_jitter_seconds,
        rate_limiter=runtime.rate_limiter,
    )
    return {
        "plan": parsed,
        "execution_log": [
            {
                "agent_key": "planner",
                "model": model,
                "prompt_version": PROMPT_VERSIONS["planner"],
                "attempts": attempts,
                "status": "succeeded",
            }
        ],
    }
