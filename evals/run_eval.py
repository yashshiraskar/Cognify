"""Reproducible Phase 2 evaluation runner (baseline vs LangGraph DAG).

Fairness guarantees:
- Forces EVERY graph agent (including Planner) and the baseline to use `llm_model_eval`
  (`gemini-3.8-flash`).
- Forces `depth="standard"` on every evaluation case.
- Uses identical `AnalysisRequest` and identical synthetic `FixtureEvidenceProvider`
  evidence pack for both systems.
- Never allows live web search during evaluation.
- Counts invented citations on RAW outputs BEFORE verifier cleanup.
- Writes raw outputs, normalized blind outputs, and separate identity mapping.
"""

import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.agents.runner import run_baseline_pipeline, run_decision_pipeline
from app.core.config import Settings, get_settings
from app.llm.base import LLMProvider
from app.llm.factory import build_provider
from app.schemas.analysis import AnalysisRequest
from app.tools.search import FixtureEvidenceProvider
from evals.blind import (
    audit_blind_leakage,
    build_blind_packet,
    render_blind_markdown,
    save_json,
    verify_rubric_frozen,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES_PATH = REPO_ROOT / "evals" / "cases" / "decisions_v1.json"
DEFAULT_EVIDENCE_DIR = REPO_ROOT / "evals" / "evidence"
DEFAULT_RUBRIC_PATH = REPO_ROOT / "evals" / "rubrics" / "decision_rubric_v1.md"
DEFAULT_RUBRIC_LOCK = REPO_ROOT / "evals" / "rubrics" / "decision_rubric_v1.sha256"
DEFAULT_RESULTS_DIR = REPO_ROOT / "evals" / "results"
DEFAULT_PRIVATE_DIR = REPO_ROOT / "evals" / "private"


def load_eval_cases(cases_path: Path = DEFAULT_CASES_PATH) -> list[dict[str, Any]]:
    payload = json.loads(cases_path.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = payload["cases"]
    for case in cases:
        # Enforce Standard depth on every evaluation case.
        if case.get("depth") != "standard":
            raise ValueError(f"Evaluation case '{case['case_id']}' must use depth='standard'.")
    return cases


async def run_evaluation(
    *,
    provider: LLMProvider,
    settings: Settings | None = None,
    cases_path: Path = DEFAULT_CASES_PATH,
    evidence_dir: Path = DEFAULT_EVIDENCE_DIR,
    rubric_path: Path = DEFAULT_RUBRIC_PATH,
    rubric_lock_path: Path = DEFAULT_RUBRIC_LOCK,
    output_dir: Path | None = None,
    private_dir: Path | None = None,
    seed: int = 20261228,
) -> dict[str, Any]:
    rubric_sha256 = verify_rubric_frozen(rubric_path, rubric_lock_path)
    cfg = settings or get_settings()
    cases = load_eval_cases(cases_path)
    evidence_provider = FixtureEvidenceProvider(evidence_dir)

    case_records: list[dict[str, Any]] = []
    blind_inputs: list[dict[str, Any]] = []

    for case in cases:
        cid = case["case_id"]
        request = AnalysisRequest(
            question=case["question"],
            category=case["category"],
            depth="standard",
            context=case.get("context", ""),
            constraints=case.get("constraints", []),
        )
        # Fetch the exact same synthetic fixture evidence pack for BOTH systems.
        shared_pack = await evidence_provider.fetch_evidence([], case_id=cid, max_items=6)

        # Single-prompt baseline (forced to llm_model_eval)
        base_res, base_budget, base_usage = await run_baseline_pipeline(
            request,
            provider=provider,
            search_tool=evidence_provider,
            evidence_pack=shared_pack,
            settings=cfg,
            mode="evaluation",
            case_id=cid,
        )

        # LangGraph multi-agent workflow (forced to llm_model_eval on ALL agents incl. Planner)
        # Reuses the EXACT same `shared_pack` object passed to baseline.
        graph_res = await run_decision_pipeline(
            request,
            provider=provider,
            search_tool=evidence_provider,
            evidence_pack=shared_pack,
            settings=cfg,
            mode="evaluation",
            case_id=cid,
        )

        case_records.append(
            {
                "case_id": cid,
                "tag": case.get("tag", "normal"),
                "depth": "standard",
                "eval_model": cfg.llm_model_eval,
                "evidence_source_ids": [i.source_id for i in shared_pack.items],
                "is_synthetic_evidence": shared_pack.is_synthetic,
                "baseline": {
                    "model": base_res.model,
                    "raw_json": base_res.raw_json,
                    "raw_invented_citations": base_res.raw_invented_citations,
                    "report": base_res.report.model_dump(mode="json"),
                    "budget": base_budget.model_dump(mode="json"),
                    "usage_records": base_usage,
                },
                "graph": {
                    "raw_judge_json": graph_res.raw_judge_json,
                    "raw_invented_citations": graph_res.raw_invented_citations,
                    "report": graph_res.report.model_dump(mode="json"),
                    "budget": graph_res.budget_summary.model_dump(mode="json"),
                    "execution_log": graph_res.execution_log,
                    "usage_records": graph_res.usage_records,
                },
            }
        )
        blind_inputs.append(
            {
                "case_id": cid,
                "question": request.question,
                "context": request.context,
                "constraints": request.constraints,
                "baseline_report": base_res.report,
                "graph_report": graph_res.report,
            }
        )

    blind_packet, secret_mapping = build_blind_packet(case_reports=blind_inputs, seed=seed)
    blind_md = render_blind_markdown(blind_packet)
    leakage_findings = audit_blind_leakage(blind_packet)

    result_bundle = {
        "eval_version": "phase2_eval_v1",
        "timestamp": datetime.now(UTC).isoformat(),
        "rubric_sha256": rubric_sha256,
        "seed": seed,
        "eval_model": cfg.llm_model_eval,
        "depth": "standard",
        "case_count": len(case_records),
        "raw_invented_citations_summary": {
            "baseline_total": sum(
                len(r["baseline"]["raw_invented_citations"]) for r in case_records
            ),
            "graph_total": sum(len(r["graph"]["raw_invented_citations"]) for r in case_records),
        },
        "leakage_audit_flag_count": len(leakage_findings),
        "cases": case_records,
    }

    if output_dir is not None:
        # Blind scoring packet lives in output_dir (NO private mapping or raw results here).
        output_dir.mkdir(parents=True, exist_ok=True)
        save_json(output_dir / "blind_packet.json", blind_packet)
        (output_dir / "blind_packet.md").write_text(blind_md, encoding="utf-8")

        # Raw audit outputs, leakage report, and private identity mapping live separately.
        protected_dir = private_dir or (DEFAULT_PRIVATE_DIR / output_dir.name)
        protected_dir.mkdir(parents=True, exist_ok=True)
        save_json(protected_dir / "audit_raw_results.json", result_bundle)
        save_json(protected_dir / "leakage_audit.json", leakage_findings)
        save_json(protected_dir / "private_identity_mapping.json", secret_mapping)

    return {
        "bundle": result_bundle,
        "blind_packet": blind_packet,
        "secret_mapping": secret_mapping,
        "leakage_findings": leakage_findings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Cognify Phase 2 evaluation.")
    parser.add_argument("--seed", type=int, default=20261228)
    parser.add_argument(
        "--out",
        default=str(DEFAULT_RESULTS_DIR / "latest"),
        help="Output directory for blind scoring packets only.",
    )
    parser.add_argument(
        "--private-out",
        default=None,
        help="Protected directory for raw audit results and private identity mappings.",
    )
    args = parser.parse_args()
    settings = get_settings()
    provider = build_provider(settings)
    asyncio.run(
        run_evaluation(
            provider=provider,
            settings=settings,
            output_dir=Path(args.out),
            private_dir=Path(args.private_out) if args.private_out else None,
            seed=args.seed,
        )
    )


if __name__ == "__main__":
    main()
