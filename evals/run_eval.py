"""Reproducible Phase 2 evaluation runner (baseline vs LangGraph DAG).

Cost-control & safety guarantees:
- Uses ONE shared evaluation-level BudgetManager (`EVAL_TOTAL_CAP_USD`, default $2.50)
  across all baseline and graph pipeline runs. Never instantiates separate $0.50 caps
  inside evaluation mode.
- Preserves normal non-evaluation per-run $0.50 budgets untouched.
- Supports one-case smoke testing via `--case case_01`.
- Atomically saves each completed case incrementally so a failed later case never
  destroys completed results.
- Safe resume: completed cases are skipped by default unless `--rerun-completed` is
  explicitly requested, and prior settled usage records are restored into the shared
  BudgetManager so resumed spend still counts against the global cap.
- Never silently restarts an interrupted run.
- Forces EVERY graph agent (including Planner) and the baseline to use `llm_model_eval`
  (`gemini-3.8-flash`) at `depth="standard"` with identical fixture evidence.
- Counts invented citations on RAW outputs BEFORE verifier cleanup.
"""

import argparse
import asyncio
import json
import os
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from app.agents.runner import run_baseline_pipeline, run_decision_pipeline
from app.core.config import Settings, get_settings
from app.llm.base import LLMProvider
from app.llm.budget import BudgetExhaustedError, BudgetManager
from app.llm.factory import build_provider
from app.llm.rate_limiter import ModelRateLimiter
from app.schemas.analysis import AnalysisRequest
from app.schemas.report import DecisionReport
from app.schemas.usage import ModelCallUsage
from app.tools.search import FixtureEvidenceProvider
from evals.blind import (
    audit_blind_leakage,
    build_blind_packet,
    render_blind_markdown,
    verify_rubric_frozen,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES_PATH = REPO_ROOT / "evals" / "cases" / "decisions_v1.json"
DEFAULT_EVIDENCE_DIR = REPO_ROOT / "evals" / "evidence"
DEFAULT_RUBRIC_PATH = REPO_ROOT / "evals" / "rubrics" / "decision_rubric_v1.md"
DEFAULT_RUBRIC_LOCK = REPO_ROOT / "evals" / "rubrics" / "decision_rubric_v1.sha256"
DEFAULT_RESULTS_DIR = REPO_ROOT / "evals" / "results"
DEFAULT_PRIVATE_DIR = REPO_ROOT / "evals" / "private"


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(text, encoding="utf-8")
    os.replace(tmp_path, path)


def _write_json_atomic(path: Path, data: Any) -> None:
    _write_text_atomic(path, json.dumps(data, indent=2, ensure_ascii=True))


def load_eval_cases(
    cases_path: Path = DEFAULT_CASES_PATH,
    *,
    case_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    payload = json.loads(cases_path.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = payload["cases"]
    for case in cases:
        if case.get("depth") != "standard":
            raise ValueError(f"Evaluation case '{case['case_id']}' must use depth='standard'.")

    if case_ids:
        requested = list(dict.fromkeys(case_ids))
        by_id = {c["case_id"]: c for c in cases}
        missing = [cid for cid in requested if cid not in by_id]
        if missing:
            raise ValueError(f"Unknown evaluation case_id(s): {missing}")
        return [by_id[cid] for cid in requested]
    return cases


def _load_prior_bundle(
    audit_path: Path,
    *,
    expected_rubric_sha256: str,
    expected_eval_model: str,
) -> dict[str, Any] | None:
    if not audit_path.exists():
        return None
    bundle = json.loads(audit_path.read_text(encoding="utf-8"))
    prior_sha = bundle.get("rubric_sha256")
    if prior_sha != expected_rubric_sha256:
        raise ValueError(
            "Cannot resume evaluation: rubric SHA-256 mismatch "
            f"(prior={prior_sha}, current={expected_rubric_sha256})."
        )
    prior_model = bundle.get("eval_model")
    if prior_model != expected_eval_model:
        raise ValueError(
            "Cannot resume evaluation: eval_model mismatch "
            f"(prior={prior_model}, current={expected_eval_model})."
        )
    return bundle


def _build_blind_inputs_from_records(
    case_records: list[dict[str, Any]],
    all_cases_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    blind_inputs: list[dict[str, Any]] = []
    for rec in case_records:
        cid = rec["case_id"]
        case = all_cases_by_id[cid]
        blind_inputs.append(
            {
                "case_id": cid,
                "question": case["question"],
                "context": case.get("context", ""),
                "constraints": case.get("constraints", []),
                "baseline_report": DecisionReport.model_validate(rec["baseline"]["report"]),
                "graph_report": DecisionReport.model_validate(rec["graph"]["report"]),
            }
        )
    return blind_inputs


def _persist_snapshot(
    *,
    case_records: list[dict[str, Any]],
    all_cases_by_id: dict[str, dict[str, Any]],
    rubric_sha256: str,
    seed: int,
    eval_model: str,
    budget_summary: dict[str, Any],
    run_status: str,
    selected_case_ids: list[str],
    skipped_case_ids: list[str],
    failed_case_id: str | None,
    failure_error: str | None,
    output_dir: Path | None,
    protected_dir: Path | None,
    prior_attempts_usage: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, dict[str, str]], list[dict[str, str]]]:
    blind_inputs = _build_blind_inputs_from_records(case_records, all_cases_by_id)
    blind_packet, secret_mapping = build_blind_packet(case_reports=blind_inputs, seed=seed)
    blind_md = render_blind_markdown(blind_packet)
    leakage_findings = audit_blind_leakage(blind_packet)

    result_bundle: dict[str, Any] = {
        "eval_version": "phase2_eval_v2",
        "run_status": run_status,
        "timestamp": datetime.now(UTC).isoformat(),
        "rubric_sha256": rubric_sha256,
        "seed": seed,
        "eval_model": eval_model,
        "depth": "standard",
        "selected_case_ids": selected_case_ids,
        "completed_case_ids": [r["case_id"] for r in case_records],
        "skipped_case_ids": skipped_case_ids,
        "failed_case_id": failed_case_id,
        "failure_error": failure_error,
        "case_count": len(case_records),
        "budget_summary": budget_summary,
        "raw_invented_citations_summary": {
            "baseline_total": sum(
                len(r["baseline"]["raw_invented_citations"]) for r in case_records
            ),
            "graph_total": sum(len(r["graph"]["raw_invented_citations"]) for r in case_records),
        },
        "leakage_audit_flag_count": len(leakage_findings),
        "prior_attempts_usage": prior_attempts_usage,
        "cases": case_records,
    }

    if output_dir is not None:
        _write_json_atomic(output_dir / "blind_packet.json", blind_packet)
        _write_text_atomic(output_dir / "blind_packet.md", blind_md)

    if protected_dir is not None:
        _write_json_atomic(protected_dir / "audit_raw_results.json", result_bundle)
        _write_json_atomic(protected_dir / "leakage_audit.json", leakage_findings)
        _write_json_atomic(protected_dir / "private_identity_mapping.json", secret_mapping)

    return result_bundle, blind_packet, secret_mapping, leakage_findings


def _extract_settled_usage(
    case_records: list[dict[str, Any]],
    prior_attempts_usage: list[dict[str, Any]],
) -> list[ModelCallUsage]:
    records: list[ModelCallUsage] = []
    for rec in case_records:
        for item in rec.get("baseline", {}).get("usage_records", []):
            records.append(ModelCallUsage.model_validate(item))
        for item in rec.get("graph", {}).get("usage_records", []):
            records.append(ModelCallUsage.model_validate(item))
    for item in prior_attempts_usage:
        records.append(ModelCallUsage.model_validate(item))
    return records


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
    case_ids: list[str] | None = None,
    total_cap_usd: float | None = None,
    budget_manager: BudgetManager | None = None,
    requests_per_minute: float | None = None,
    rate_limiter: ModelRateLimiter | None = None,
    run_timeout_seconds: float | None = None,
    rerun_completed: bool = False,
    pricing_date: date | datetime | None = None,
) -> dict[str, Any]:
    rubric_sha256 = verify_rubric_frozen(rubric_path, rubric_lock_path)
    cfg = settings or get_settings()
    all_cases = load_eval_cases(cases_path)
    all_cases_by_id = {c["case_id"]: c for c in all_cases}
    selected_cases = load_eval_cases(cases_path, case_ids=case_ids)
    selected_case_ids = [c["case_id"] for c in selected_cases]

    protected_dir = (
        private_dir
        if private_dir is not None
        else (DEFAULT_PRIVATE_DIR / output_dir.name if output_dir is not None else None)
    )

    # Single shared evaluation-level BudgetManager (default EVAL_TOTAL_CAP_USD = $2.50).
    effective_cap = total_cap_usd if total_cap_usd is not None else cfg.eval_total_cap_usd
    shared_budget = (
        budget_manager
        if budget_manager is not None
        else BudgetManager(cap_usd=effective_cap, as_of=pricing_date)
    )
    # Single shared model-scoped rate limiter (default 10 RPM for eval).
    effective_rpm = (
        requests_per_minute if requests_per_minute is not None else cfg.eval_requests_per_minute
    )
    shared_limiter = (
        rate_limiter
        if rate_limiter is not None
        else ModelRateLimiter(requests_per_minute=effective_rpm)
    )
    # Evaluation-specific run timeout (default 1800s); normal runs keep 480s.
    effective_timeout = (
        run_timeout_seconds if run_timeout_seconds is not None else cfg.eval_run_timeout_seconds
    )

    # Load prior completed cases for safe resume if present.
    case_records: list[dict[str, Any]] = []
    prior_attempts_usage: list[dict[str, Any]] = []
    skipped_case_ids: list[str] = []

    if protected_dir is not None:
        prior_bundle = _load_prior_bundle(
            protected_dir / "audit_raw_results.json",
            expected_rubric_sha256=rubric_sha256,
            expected_eval_model=cfg.llm_model_eval,
        )
        if prior_bundle is not None:
            prior_attempts_usage = list(prior_bundle.get("prior_attempts_usage", []))
            for rec in prior_bundle.get("cases", []):
                cid = rec["case_id"]
                if rerun_completed and cid in selected_case_ids:
                    # Preserve prior spend even when explicitly rerunning a case.
                    prior_attempts_usage.extend(rec.get("baseline", {}).get("usage_records", []))
                    prior_attempts_usage.extend(rec.get("graph", {}).get("usage_records", []))
                else:
                    case_records.append(rec)

            # Restore prior spend into the shared budget only if caller did not supply one.
            if budget_manager is None:
                restored = _extract_settled_usage(case_records, prior_attempts_usage)
                shared_budget.restore_records(restored)

    completed_ids = {r["case_id"] for r in case_records}
    evidence_provider = FixtureEvidenceProvider(evidence_dir)

    run_status = "completed"
    failed_case_id: str | None = None
    failure_error: str | None = None
    last_snapshot: tuple[
        dict[str, Any], dict[str, Any], dict[str, dict[str, str]], list[dict[str, str]]
    ] | None = None

    for case in selected_cases:
        cid = case["case_id"]
        if cid in completed_ids and not rerun_completed:
            skipped_case_ids.append(cid)
            continue

        request = AnalysisRequest(
            question=case["question"],
            category=case["category"],
            depth="standard",
            context=case.get("context", ""),
            constraints=case.get("constraints", []),
        )
        # Fetch the exact same synthetic fixture evidence pack ONCE for BOTH systems.
        shared_pack = await evidence_provider.fetch_evidence([], case_id=cid, max_items=6)
        case_usage_start = len(shared_budget.records)

        try:
            # Single-prompt baseline (forced to llm_model_eval, sharing budget & rate limiter)
            base_res, _base_budget, base_usage = await run_baseline_pipeline(
                request,
                provider=provider,
                search_tool=evidence_provider,
                evidence_pack=shared_pack,
                settings=cfg,
                mode="evaluation",
                case_id=cid,
                budget_manager=shared_budget,
                rate_limiter=shared_limiter,
                run_timeout_seconds=effective_timeout,
                pricing_date=pricing_date,
            )

            # LangGraph multi-agent workflow (forced to llm_model_eval, sharing budget & limiter)
            graph_res = await run_decision_pipeline(
                request,
                provider=provider,
                search_tool=evidence_provider,
                evidence_pack=shared_pack,
                settings=cfg,
                mode="evaluation",
                case_id=cid,
                budget_manager=shared_budget,
                rate_limiter=shared_limiter,
                run_timeout_seconds=effective_timeout,
                pricing_date=pricing_date,
            )
        except BudgetExhaustedError as exc:
            run_status = "budget_exhausted"
            failed_case_id = cid
            failure_error = f"BudgetExhaustedError: {exc}"
            partial_usage = [
                r.model_dump(mode="json") for r in shared_budget.records_since(case_usage_start)
            ]
            prior_attempts_usage.extend(partial_usage)
            summary = (await shared_budget.summary()).model_dump(mode="json")
            _persist_snapshot(
                case_records=case_records,
                all_cases_by_id=all_cases_by_id,
                rubric_sha256=rubric_sha256,
                seed=seed,
                eval_model=cfg.llm_model_eval,
                budget_summary=summary,
                run_status=run_status,
                selected_case_ids=selected_case_ids,
                skipped_case_ids=skipped_case_ids,
                failed_case_id=failed_case_id,
                failure_error=failure_error,
                output_dir=output_dir,
                protected_dir=protected_dir,
                prior_attempts_usage=prior_attempts_usage,
            )
            raise
        except Exception as exc:
            run_status = "failed"
            failed_case_id = cid
            failure_error = f"{type(exc).__name__}: {exc}"
            partial_usage = [
                r.model_dump(mode="json") for r in shared_budget.records_since(case_usage_start)
            ]
            prior_attempts_usage.extend(partial_usage)
            summary = (await shared_budget.summary()).model_dump(mode="json")
            _persist_snapshot(
                case_records=case_records,
                all_cases_by_id=all_cases_by_id,
                rubric_sha256=rubric_sha256,
                seed=seed,
                eval_model=cfg.llm_model_eval,
                budget_summary=summary,
                run_status=run_status,
                selected_case_ids=selected_case_ids,
                skipped_case_ids=skipped_case_ids,
                failed_case_id=failed_case_id,
                failure_error=failure_error,
                output_dir=output_dir,
                protected_dir=protected_dir,
                prior_attempts_usage=prior_attempts_usage,
            )
            raise

        summary = (await shared_budget.summary()).model_dump(mode="json")
        case_records.append(
            {
                "case_id": cid,
                "status": "completed",
                "tag": case.get("tag", "normal"),
                "depth": "standard",
                "eval_model": cfg.llm_model_eval,
                "evidence_source_ids": [i.source_id for i in shared_pack.items],
                "is_synthetic_evidence": shared_pack.is_synthetic,
                "cumulative_budget_after_case": summary,
                "baseline": {
                    "model": base_res.model,
                    "raw_json": base_res.raw_json,
                    "raw_invented_citations": base_res.raw_invented_citations,
                    "report": base_res.report.model_dump(mode="json"),
                    "usage_records": base_usage,
                },
                "graph": {
                    "raw_judge_json": graph_res.raw_judge_json,
                    "raw_invented_citations": graph_res.raw_invented_citations,
                    "report": graph_res.report.model_dump(mode="json"),
                    "execution_log": graph_res.execution_log,
                    "usage_records": graph_res.usage_records,
                },
            }
        )
        completed_ids.add(cid)

        # Incrementally persist after EVERY completed case.
        last_snapshot = _persist_snapshot(
            case_records=case_records,
            all_cases_by_id=all_cases_by_id,
            rubric_sha256=rubric_sha256,
            seed=seed,
            eval_model=cfg.llm_model_eval,
            budget_summary=summary,
            run_status="in_progress",
            selected_case_ids=selected_case_ids,
            skipped_case_ids=skipped_case_ids,
            failed_case_id=None,
            failure_error=None,
            output_dir=output_dir,
            protected_dir=protected_dir,
            prior_attempts_usage=prior_attempts_usage,
        )

    final_summary = (await shared_budget.summary()).model_dump(mode="json")
    result_bundle, blind_packet, secret_mapping, leakage_findings = _persist_snapshot(
        case_records=case_records,
        all_cases_by_id=all_cases_by_id,
        rubric_sha256=rubric_sha256,
        seed=seed,
        eval_model=cfg.llm_model_eval,
        budget_summary=final_summary,
        run_status=run_status,
        selected_case_ids=selected_case_ids,
        skipped_case_ids=skipped_case_ids,
        failed_case_id=failed_case_id,
        failure_error=failure_error,
        output_dir=output_dir,
        protected_dir=protected_dir,
        prior_attempts_usage=prior_attempts_usage,
    )
    del last_snapshot

    return {
        "bundle": result_bundle,
        "blind_packet": blind_packet,
        "secret_mapping": secret_mapping,
        "leakage_findings": leakage_findings,
        "budget_summary": final_summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Cognify Phase 2 evaluation.")
    parser.add_argument("--seed", type=int, default=20261228)
    parser.add_argument(
        "--case",
        action="append",
        dest="cases",
        default=None,
        help="Run only specific case_id(s), e.g. --case case_01 (repeatable).",
    )
    parser.add_argument(
        "--total-cap-usd",
        type=float,
        default=None,
        help="Override global evaluation cap USD (defaults to EVAL_TOTAL_CAP_USD = 2.50).",
    )
    parser.add_argument(
        "--rpm",
        type=float,
        default=None,
        help="Override shared model requests-per-minute limit (defaults to 10.0 RPM).",
    )
    parser.add_argument(
        "--eval-timeout-seconds",
        type=float,
        default=None,
        help="Override per-case evaluation timeout in seconds (defaults to 1800).",
    )
    parser.add_argument(
        "--rerun-completed",
        action="store_true",
        help="Explicitly rerun cases already marked completed in private audit_raw_results.json.",
    )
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
            case_ids=args.cases,
            total_cap_usd=args.total_cap_usd,
            requests_per_minute=args.rpm,
            run_timeout_seconds=args.eval_timeout_seconds,
            rerun_completed=args.rerun_completed,
        )
    )


if __name__ == "__main__":
    main()
