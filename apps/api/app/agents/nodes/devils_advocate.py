import json

from app.agents.nodes._helpers import (
    AgentRuntime,
    format_untrusted_evidence,
    format_untrusted_request,
    resolve_model,
)
from app.agents.prompts.devils_advocate import SYSTEM_INSTRUCTION
from app.agents.prompts.versions import PROMPT_VERSIONS
from app.agents.state import DecisionState
from app.llm.executor import execute_structured_call
from app.schemas.report import DevilsAdvocateOutput


async def run_devils_advocate(state: DecisionState, runtime: AgentRuntime) -> dict:
    mode = state.get("mode", "normal")
    model = resolve_model("devils_advocate", mode, runtime.settings)

    all_claims = list(state["research"].key_facts)
    if "strategist" in state:
        all_claims.extend(state["strategist"].claims)
    if "financial_raw" in state:
        all_claims.extend(state["financial_raw"].claims)
    valid_claim_ids = {c.id for c in all_claims}

    def _validate_targets(out: DevilsAdvocateOutput) -> list[str]:
        if not valid_claim_ids:
            return []
        errors: list[str] = []
        for obj in out.objections:
            if obj.target_claim_id not in valid_claim_ids:
                errors.append(
                    f"Objection '{obj.id}' targets unknown claim_id '{obj.target_claim_id}'."
                )
        return errors

    claims_json = json.dumps([c.model_dump() for c in all_claims], ensure_ascii=True)
    fin_json = (
        json.dumps([f.model_dump() for f in state.get("financial_results", [])], ensure_ascii=True)
        if state.get("financial_results")
        else "[]"
    )
    strat_json = state["strategist"].model_dump_json() if "strategist" in state else "{}"

    prompt = (
        f"{format_untrusted_request(state['request'])}\n\n"
        f"{format_untrusted_evidence(state['evidence_pack'])}\n\n"
        f"Claims to audit:\n{claims_json}\n\n"
        f"Strategist output:\n{strat_json}\n\n"
        f"Python-computed financial results:\n{fin_json}\n\n"
        "Return a DevilsAdvocateOutput JSON object with severities strictly 'low', 'medium', "
        "or 'high'."
    )
    parsed, _raw, attempts = await execute_structured_call(
        provider=runtime.provider,
        budget=runtime.budget,
        agent_key="devils_advocate",
        prompt_version=PROMPT_VERSIONS["devils_advocate"],
        model=model,
        system_instruction=SYSTEM_INSTRUCTION,
        prompt=prompt,
        schema=DevilsAdvocateOutput,
        max_output_tokens=runtime.settings.max_output_tokens_devils_advocate,
        max_repair_tokens=runtime.settings.max_output_tokens_repair,
        timeout_seconds=runtime.model_call_timeout_seconds,
        max_transient_retries=runtime.max_transient_retries,
        max_schema_repairs=runtime.max_schema_repairs,
        backoff_base_seconds=runtime.backoff_base_seconds,
        backoff_jitter_seconds=runtime.backoff_jitter_seconds,
        rate_limiter=runtime.rate_limiter,
        semantic_validator=_validate_targets,
    )
    return {
        "devils_advocate": parsed,
        "execution_log": [
            {
                "agent_key": "devils_advocate",
                "model": model,
                "prompt_version": PROMPT_VERSIONS["devils_advocate"],
                "attempts": attempts,
                "status": "succeeded",
                "objection_count": len(parsed.objections),
            }
        ],
    }
