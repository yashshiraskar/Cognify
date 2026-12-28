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


def validate_judge_output(
    out: JudgeOutput,
    *,
    open_objection_ids: set[str],
    has_upstream_assumptions: bool = False,
    has_upstream_risks: bool = False,
    has_upstream_missing_evidence: bool = False,
) -> list[str]:
    """Semantic validation ensuring Judge rules on objections and does not silently drop
    material upstream assumptions, risks/opportunities, or missing evidence."""
    errors: list[str] = []

    if open_objection_ids:
        ruled = {r.objection_id for r in out.rulings}
        missing = sorted(open_objection_ids - ruled)
        if missing:
            errors.append(f"Judge must rule on every open objection; missing: {missing}.")

    na_categories = {note.category for note in out.not_applicable_notes}
    if has_upstream_assumptions and not out.assumptions and "assumptions" not in na_categories:
        errors.append(
            "Judge returned empty 'assumptions' despite upstream assumptions; synthesize them "
            "with impact_if_wrong or record a 'not_applicable_notes' reason for 'assumptions'."
        )
    if (
        has_upstream_risks
        and not out.risks_and_opportunities
        and "risks_and_opportunities" not in na_categories
    ):
        errors.append(
            "Judge returned empty 'risks_and_opportunities' despite upstream risks/opportunities; "
            "preserve material risks and opportunities or record a 'not_applicable_notes' "
            "reason for 'risks_and_opportunities'."
        )
    if (
        has_upstream_missing_evidence
        and not out.missing_evidence
        and "missing_evidence" not in na_categories
    ):
        errors.append(
            "Judge returned empty 'missing_evidence' despite upstream evidence gaps; include "
            "material gaps or record a 'not_applicable_notes' reason for 'missing_evidence'."
        )
    return errors


async def run_judge(state: DecisionState, runtime: AgentRuntime) -> dict:
    mode = state.get("mode", "normal")
    model = resolve_model("judge", mode, runtime.settings)

    da = state.get("devils_advocate")
    open_obj_ids = {o.id for o in da.objections} if da else set()
    strat = state.get("strategist")
    fin_raw = state.get("financial_raw")
    research = state.get("research")
    rev = state.get("revision")
    pack = state.get("evidence_pack")

    upstream_claims = [
        *(research.key_facts if research else ()),
        *(strat.claims if strat else ()),
        *(fin_raw.claims if fin_raw else ()),
        *(rev.revised_claims if rev else ()),
    ]
    has_upstream_assumptions = bool(
        (strat and strat.assumptions)
        or (fin_raw and fin_raw.assumptions)
        or (fin_raw and any(s.assumptions for s in fin_raw.scenarios))
        or any(c.claim_type == "assumption" for c in upstream_claims)
    )
    has_upstream_risks = bool(
        (strat and strat.risks_and_opportunities)
        or (fin_raw and fin_raw.risks)
        or (da and da.blind_spots)
    )
    has_upstream_missing_evidence = bool(
        (pack and pack.gaps)
        or (research and research.evidence_gaps)
        or (da and da.missing_evidence)
        or (rev and rev.remaining_gaps)
    )

    def _validate(out: JudgeOutput) -> list[str]:
        return validate_judge_output(
            out,
            open_objection_ids=open_obj_ids,
            has_upstream_assumptions=has_upstream_assumptions,
            has_upstream_risks=has_upstream_risks,
            has_upstream_missing_evidence=has_upstream_missing_evidence,
        )

    revision_block = rev.model_dump_json() if rev is not None else "{}"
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
        "Return a JudgeOutput JSON object. Rule on every open objection, synthesize upstream "
        "`assumptions` (with concrete `impact_if_wrong`), preserve material "
        "`risks_and_opportunities` (both risks and opportunities), include `missing_evidence` "
        "gaps, and mark every claim the recommendation relies on with `is_key_claim=true`. "
        "If a category is genuinely not applicable, explain why in `not_applicable_notes`."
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
        semantic_validator=_validate,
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
