from app.agents.nodes._helpers import (
    AgentRuntime,
    format_untrusted_evidence,
    format_untrusted_request,
    resolve_model,
)
from app.agents.prompts.strategist import SYSTEM_INSTRUCTION
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.agents.state import DecisionState
from app.llm.executor import execute_structured_call
from app.schemas.report import StrategistOutput


async def run_strategist(state: DecisionState, runtime: AgentRuntime) -> dict:
    mode = state.get("mode", "normal")
    model = resolve_model("strategist", mode, runtime.settings)
    research = state["research"]
    prompt = (
        f"{format_untrusted_request(state['request'])}\n\n"
        f"Evaluation criteria: {state['plan'].evaluation_criteria}\n"
        f"Research summary: {research.findings_summary}\n"
        f"Evidence gaps: {research.evidence_gaps}\n\n"
        f"{format_untrusted_evidence(state['evidence_pack'])}\n\n"
        "Return a StrategistOutput JSON object with at least 2 distinct options."
    )
    parsed, _raw, attempts = await execute_structured_call(
        provider=runtime.provider,
        budget=runtime.budget,
        agent_key="strategist",
        prompt_version=PROMPT_VERSIONS["strategist"],
        model=model,
        system_instruction=SYSTEM_INSTRUCTION,
        prompt=prompt,
        schema=StrategistOutput,
        max_output_tokens=runtime.settings.max_output_tokens_strategist,
        max_repair_tokens=runtime.settings.max_output_tokens_repair,
        timeout_seconds=runtime.model_call_timeout_seconds,
        max_transient_retries=runtime.max_transient_retries,
        max_schema_repairs=runtime.max_schema_repairs,
        backoff_base_seconds=runtime.backoff_base_seconds,
        backoff_jitter_seconds=runtime.backoff_jitter_seconds,
        rate_limiter=runtime.rate_limiter,
    )
    return {
        "strategist": parsed,
        "execution_log": [
            {
                "agent_key": "strategist",
                "model": model,
                "prompt_version": PROMPT_VERSIONS["strategist"],
                "attempts": attempts,
                "status": "succeeded",
            }
        ],
    }
