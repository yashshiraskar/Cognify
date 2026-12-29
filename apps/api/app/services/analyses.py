"""Analysis submission validation, quota accounting, idempotency, and persistence mapping."""

from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.catalog import AGENT_CATALOG
from app.agents.runner import GraphRunResult
from app.core.auth import AuthContext
from app.core.errors import ApiError
from app.db.repositories.analyses import AnalysisRepository, pack_analysis_request_context
from app.db.repositories.worker import WorkerRepository
from app.schemas.analysis import AnalysisRequest
from app.schemas.api_analyses import AnalysisCancelResponse, AnalysisSubmitResponse
from app.schemas.common import AgentCatalogItem, AnalysisDepth

_ALLOWED_EXECUTION_STATUSES = frozenset({"running", "succeeded", "failed", "skipped"})
_CANCELLABLE_STATUSES = frozenset({"draft", "queued", "running"})


def derive_analysis_title(question: str, *, max_length: int = 80) -> str:
    cleaned = " ".join(question.split())
    if len(cleaned) <= max_length:
        return cleaned
    truncated = cleaned[: max_length - 1].rsplit(" ", 1)[0].strip()
    return f"{truncated}…" if truncated else f"{cleaned[: max_length - 1]}…"


def validate_enabled_agents(
    depth: AnalysisDepth,
    enabled_agents: list[str],
    catalog: list[AgentCatalogItem] = AGENT_CATALOG,
) -> list[str]:
    by_key = {item.key: item for item in catalog}
    deduped = list(dict.fromkeys(enabled_agents))
    unknown = [key for key in deduped if key not in by_key]
    if unknown:
        raise ApiError(
            status_code=422,
            code="invalid_agents",
            message="One or more requested agents are not supported.",
            fields={"enabled_agents": f"Unknown agent key(s): {', '.join(unknown)}"},
        )

    enabled_set = set(deduped)
    missing_required = [
        item.key
        for item in catalog
        if (item.required_in_quick if depth == "quick" else item.required_in_standard_deep)
        and item.key not in enabled_set
    ]
    if missing_required:
        raise ApiError(
            status_code=422,
            code="required_agents_missing",
            message="Required agents for the selected depth cannot be disabled.",
            fields={"enabled_agents": f"Missing required: {', '.join(missing_required)}"},
        )
    return deduped


def check_daily_limits(
    *,
    user_runs_today: int,
    daily_run_limit: int,
    recorded_spend_today_usd: Decimal,
    inflight_runs_count: int,
    run_cost_cap_usd: float,
    global_daily_spend_usd: float,
) -> dict[str, Decimal]:
    """Enforce per-user daily run quota and conservative global spend ceiling.

    Distinguishes actual recorded spend (`usage_records`) from estimated
    reserved spend (`inflight_runs_count * run_cost_cap_usd`). This protects
    against concurrent enqueue bursts but is not a billing-provider hard cap.
    """
    if user_runs_today >= daily_run_limit:
        raise ApiError(
            status_code=429,
            code="daily_limit_reached",
            message="Daily analysis limit has been reached.",
        )

    run_cap = Decimal(str(run_cost_cap_usd))
    global_cap = Decimal(str(global_daily_spend_usd))
    reserved_inflight = run_cap * inflight_runs_count
    projected_total = recorded_spend_today_usd + reserved_inflight + run_cap

    if projected_total > global_cap:
        raise ApiError(
            status_code=429,
            code="global_spend_limit_reached",
            message="Daily platform spending limit has been reached.",
        )

    return {
        "recorded_spend_usd": recorded_spend_today_usd,
        "reserved_inflight_usd": reserved_inflight,
        "projected_with_new_run_usd": projected_total,
    }


def map_graph_result_to_persistence(result: GraphRunResult) -> dict[str, Any]:
    """Map frozen `GraphRunResult` into existing migration table row payloads."""
    report = result.report

    evidence_rows = [
        {
            "source_ref": item.source_id,
            "url": item.url or "",
            "title": item.title,
            "excerpt": item.excerpt[:1000],
            "retrieved_at": item.retrieved_at,
        }
        for item in report.sources
    ]

    execution_rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, int, int]] = set()
    for entry in result.execution_log:
        agent_key = str(entry.get("agent_key") or "unknown")
        raw_status = str(entry.get("status") or "failed")
        status = raw_status if raw_status in _ALLOWED_EXECUTION_STATUSES else "failed"
        round_num = 1 if agent_key == "revision" else 0
        raw_attempt = entry.get("attempts", 1)
        attempt = raw_attempt if isinstance(raw_attempt, int) and raw_attempt >= 1 else 1
        while (agent_key, round_num, attempt) in seen_keys:
            attempt += 1
        seen_keys.add((agent_key, round_num, attempt))
        execution_rows.append(
            {
                "agent_key": agent_key,
                "round": round_num,
                "attempt": attempt,
                "status": status,
                "error_code": entry.get("error_code"),
                "model": entry.get("model"),
                "prompt_version": entry.get("prompt_version"),
                "output": None,
                "started_at": None,
                "ended_at": None,
            }
        )

    usage_rows: list[dict[str, Any]] = []
    for item in result.usage_records:
        tokens = item.get("tokens") or {}
        tokens_in = int(tokens.get("input_tokens") or 0)
        tokens_out = int(tokens.get("output_tokens") or 0) + int(
            tokens.get("thinking_tokens") or 0
        )
        usage_rows.append(
            {
                "kind": "llm",
                "model": item.get("model"),
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "cost_usd": Decimal(str(item.get("actual_cost_usd") or 0)),
                "latency_ms": int(item.get("latency_ms") or 0),
            }
        )

    return {
        "degraded": bool(report.degraded),
        "report_payload": report.model_dump(mode="json"),
        "confidence_level": report.confidence.level,
        "schema_version": report.schema_version,
        "evidence_rows": evidence_rows,
        "execution_rows": execution_rows,
        "usage_rows": usage_rows,
    }


def _is_idempotency_conflict(exc: IntegrityError) -> bool:
    orig = getattr(exc, "orig", None)
    constraint_name = getattr(orig, "constraint_name", None)
    if constraint_name == "idx_analyses_idempotency":
        return True
    detail = f"{orig or ''} {exc}".lower()
    return "idx_analyses_idempotency" in detail


class AnalysisService:
    """Coordinates submission validation, idempotency, quotas, and cancellation.

    M3B transaction contract:
    - Always construct via `AnalysisService.from_session(session, ...)` on a
      single RLS-scoped request session (`scoped_request_session`) so advisory
      locks, quota/spend reads, and `create_queued()` execute on the exact same
      connection and outer transaction until commit.
    """

    def __init__(
        self,
        analysis_repo: AnalysisRepository,
        worker_repo: WorkerRepository | None = None,
        *,
        daily_run_limit: int = 10,
        global_daily_spend_usd: float = 10.00,
        run_cost_cap_usd: float = 0.50,
    ) -> None:
        if worker_repo is not None and worker_repo.session is not analysis_repo.session:
            raise ValueError(
                "analysis_repo and worker_repo must share the same AsyncSession transaction."
            )
        self._analysis_repo = analysis_repo
        self._worker_repo = worker_repo
        self._daily_run_limit = daily_run_limit
        self._global_daily_spend_usd = global_daily_spend_usd
        self._run_cost_cap_usd = run_cost_cap_usd

    @classmethod
    def from_session(
        cls,
        session: AsyncSession,
        *,
        enable_quota_locks: bool = True,
        daily_run_limit: int = 10,
        global_daily_spend_usd: float = 10.00,
        run_cost_cap_usd: float = 0.50,
    ) -> "AnalysisService":
        analysis_repo = AnalysisRepository(session)
        worker_repo = WorkerRepository(session) if enable_quota_locks else None
        return cls(
            analysis_repo,
            worker_repo,
            daily_run_limit=daily_run_limit,
            global_daily_spend_usd=global_daily_spend_usd,
            run_cost_cap_usd=run_cost_cap_usd,
        )

    async def submit_analysis(
        self,
        request: AnalysisRequest,
        auth: AuthContext,
        *,
        idempotency_key: str | None = None,
        project_id: UUID | None = None,
    ) -> tuple[AnalysisSubmitResponse, int]:
        enabled_agents = validate_enabled_agents(request.depth, request.enabled_agents)
        title = derive_analysis_title(request.question)
        context_payload = pack_analysis_request_context(request)

        if idempotency_key is not None:
            existing = await self._analysis_repo.get_by_idempotency_key_for_user(
                auth.user_id,
                idempotency_key,
            )
            if existing is not None:
                return (
                    AnalysisSubmitResponse(
                        id=existing.id,
                        status=existing.status,
                        created_at=existing.created_at,
                        idempotent_replay=True,
                    ),
                    200,
                )

        if self._worker_repo is not None:
            owner_uuid = UUID(auth.user_id)
            await self._worker_repo.acquire_global_spend_lock()
            await self._worker_repo.acquire_user_quota_lock(owner_uuid)
            user_runs_today = await self._worker_repo.count_user_runs_today(owner_uuid)
            recorded_spend = await self._worker_repo.sum_global_spend_today()
            inflight_count = await self._worker_repo.count_inflight_runs()
            check_daily_limits(
                user_runs_today=user_runs_today,
                daily_run_limit=self._daily_run_limit,
                recorded_spend_today_usd=recorded_spend,
                inflight_runs_count=inflight_count,
                run_cost_cap_usd=self._run_cost_cap_usd,
                global_daily_spend_usd=self._global_daily_spend_usd,
            )

        try:
            async with self._analysis_repo.session.begin_nested():
                analysis = await self._analysis_repo.create_queued(
                    auth.user_id,
                    title=title,
                    question=request.question,
                    category=request.category,
                    depth=request.depth,
                    agents=enabled_agents,
                    context=context_payload,
                    project_id=project_id,
                    idempotency_key=idempotency_key,
                )
        except IntegrityError as exc:
            if idempotency_key is not None and _is_idempotency_conflict(exc):
                existing = await self._analysis_repo.get_by_idempotency_key_for_user(
                    auth.user_id,
                    idempotency_key,
                )
                if existing is not None:
                    return (
                        AnalysisSubmitResponse(
                            id=existing.id,
                            status=existing.status,
                            created_at=existing.created_at,
                            idempotent_replay=True,
                        ),
                        200,
                    )
            raise

        return (
            AnalysisSubmitResponse(
                id=analysis.id,
                status=analysis.status,
                created_at=analysis.created_at,
                idempotent_replay=False,
            ),
            202,
        )

    async def cancel_analysis(
        self,
        analysis_id: UUID,
        auth: AuthContext,
    ) -> AnalysisCancelResponse:
        existing = await self._analysis_repo.get_for_user(analysis_id, auth.user_id)
        if existing is None:
            raise ApiError(
                status_code=404,
                code="analysis_not_found",
                message="The requested analysis does not exist.",
            )
        if existing.status not in _CANCELLABLE_STATUSES:
            raise ApiError(
                status_code=409,
                code="invalid_state_transition",
                message="This analysis can no longer be cancelled.",
            )
        updated = await self._analysis_repo.cancel_for_user(analysis_id, auth.user_id)
        if updated is None:
            raise ApiError(
                status_code=409,
                code="invalid_state_transition",
                message="This analysis can no longer be cancelled.",
            )
        return AnalysisCancelResponse(id=updated.id, status=updated.status)
