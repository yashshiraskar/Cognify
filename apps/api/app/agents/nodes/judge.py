import json

from app.agents.nodes._helpers import (
    AgentRuntime,
    format_untrusted_evidence,
    format_untrusted_request,
    resolve_model,
)
from app.agents.prompts.judge import SYSTEM_INSTRUCTION
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.agents.state import DecisionState
from app.llm.executor import execute_structured_call
from app.schemas.report import JudgeOutput


async def run_judge(state: DecisionState, runtime: AgentRuntime) -> dict:
    mode = state.get("mode", "normal")
    model = resolve_model("judge", mode, runtime.settings)

    da = state.get("devils_advocate")
    open_obj_ids = {o.id for o in da.objections} if da else set()

    def _validate_rulings(out: JudgeOutput) -> list[str]:
        if not open_obj_ids:
            return []
        ruled = {r.objection_id for r in out.rulings}
        missing = sorted(open_obj_ids - ruled)
        if missing:
            return [f"Judge must rule on every open objection; missing: {missing}."]
        return []

    revision_block = state["revision"].model_dump_json() if "revision" in state else "{}"
    fin_block = json.dumps(
        [f.model_dump() for f in state.get("financial_results", [])],
        ensure_ascii=True,
    )
    da_block = da.model_dump_json() if da else "{}"

    prompt = (
        f"{format_untrusted_request(state['request'])}\n\n"
        f"Evaluation criteria: {state['plan'].evaluation_criteria}\n\n"
        f"{format_untrusted_evidence(state['evidence_pack'])}\n\n"
        f"Research:\n{state['research'].model_dump_json()}\n\n"
        f"Strategist:\n{state['strategist'].model_dump_json()}\n\n"
        f"Financial calculations (Python):\n{fin_block}\n\n"
        f"Devil's Advocate:\n{da_block}\n\n"
        f"Revision:\n{revision_block}\n\n"
        "Return a JudgeOutput JSON object. Rule on every open objection and mark every claim "
        "the recommendation relies on with `is_key_claim=true`."
    )
    parsed, raw_text, attempts = await execute_structured_call(
        provider=runtime.provider,
        budget=runtime.budget,
        agent_key="judge",
        prompt_version=PROMPT_VERSIONS["judge"],
        model=model,
        system_instruction=SYSTEM_INSTRUCTION,
        prompt=prompt,
        schema=JudgeOutput,
        max_output_tokens=runtime.settings.max_output_tokens_judge,
        max_repair_tokens=runtime.settings.max_output_tokens_repair,
        timeout_seconds=runtime.model_call_timeout_seconds,
        max_transient_retries=runtime.max_transient_retries,
        max_schema_repairs=runtime.max_schema_repairs,
        backoff_base_seconds=runtime.backoff_base_seconds,
        backoff_jitter_seconds=runtime.backoff_jitter_seconds,
        rate_limiter=runtime.rate_limiter,
        semantic_validator=_validate_rulings,
    )
    return {
        "judge": parsed,
        "judge_raw_json": raw_text,
        "execution_log": [
            {
                "agent_key": "judge",
                "model": model,
                "prompt_version": PROMPT_VERSIONS["judge"],
                "attempts": attempts,
                "status": "succeeded",
            }
        ],
    }
