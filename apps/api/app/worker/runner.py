"""Standalone PostgreSQL-backed asynchronous worker for Cognify analyses."""

import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.runner import GraphRunResult, run_decision_pipeline
from app.core.config import Settings, get_settings
from app.core.limits import DEFAULT_LIMITS
from app.core.logging import configure_logging
from app.db.repositories.worker import WorkerRepository
from app.db.session import get_worker_engine, get_worker_session_factory
from app.llm.base import LLMError, LLMProvider
from app.llm.budget import BudgetExhaustedError, BudgetManager
from app.llm.factory import build_provider
from app.schemas.analysis import AnalysisRequest, ClarifyingAnswer
from app.services.analyses import map_graph_result_to_persistence

logger = logging.getLogger(__name__)

PipelineRunner = Callable[..., Awaitable[GraphRunResult]]


@dataclass(frozen=True)
class ClaimedJob:
    id: UUID
    user_id: UUID
    question: str
    category: str
    depth: str
    agents: tuple[str, ...]
    context: dict[str, Any]


def build_analysis_request(job: ClaimedJob) -> AnalysisRequest:
    ctx = job.context or {}
    raw_constraints = ctx.get("constraints")
    constraints = (
        [str(item) for item in raw_constraints] if isinstance(raw_constraints, list) else []
    )
    raw_clarifications = ctx.get("clarifications")
    clarifications = (
        [
            ClarifyingAnswer(id=str(item["id"]), text=str(item["text"]))
            for item in raw_clarifications
            if isinstance(item, dict) and "id" in item and "text" in item
        ]
        if isinstance(raw_clarifications, list)
        else []
    )
    return AnalysisRequest(
        question=job.question,
        category=job.category,
        depth=job.depth,
        context=str(ctx.get("text") or ""),
        constraints=constraints,
        clarifications=clarifications,
        project_context=str(ctx.get("project_context") or ""),
        enabled_agents=list(job.agents),
    )


def classify_worker_error_code(exc: BaseException) -> str:
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return "run_timeout"
    if isinstance(exc, BudgetExhaustedError):
        return "budget_exhausted"
    if isinstance(exc, LLMError):
        return "provider_error"
    return "worker_error"


def _budget_records_to_usage_rows(budget: BudgetManager) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record in budget.records:
        tokens = record.tokens
        rows.append(
            {
                "kind": "llm",
                "model": record.model,
                "tokens_in": int(tokens.input_tokens),
                "tokens_out": int(tokens.output_tokens) + int(tokens.thinking_tokens),
                "cost_usd": Decimal(str(record.actual_cost_usd)),
                "latency_ms": int(record.latency_ms),
            }
        )
    return rows


class AnalysisWorker:
    """Claims queued analyses from PostgreSQL and executes the frozen LangGraph pipeline."""

    def __init__(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        provider: LLMProvider,
        settings: Settings | None = None,
        poll_interval_seconds: float = 2.0,
        heartbeat_interval_seconds: float = 15.0,
        stale_after_seconds: int = 90,
        max_attempts: int = 2,
        cancellation_grace_seconds: float = 5.0,
        pipeline_runner: PipelineRunner = run_decision_pipeline,
    ) -> None:
        self._session_factory = session_factory
        self._provider = provider
        self._settings = settings or get_settings()
        self._poll_interval_seconds = poll_interval_seconds
        self._heartbeat_interval_seconds = heartbeat_interval_seconds
        self._stale_after_seconds = stale_after_seconds
        self._max_attempts = max_attempts
        self._cancellation_grace_seconds = cancellation_grace_seconds
        self._pipeline_runner = pipeline_runner
        self._shutdown_event = asyncio.Event()
        self._active_pipeline_task: asyncio.Task[GraphRunResult] | None = None

    def request_shutdown(self) -> None:
        self._shutdown_event.set()

    async def _claim_job(self) -> ClaimedJob | None:
        async with self._session_factory() as session:
            async with session.begin():
                repo = WorkerRepository(session)
                requeued, failed = await repo.reclaim_stale_jobs(
                    stale_after_seconds=self._stale_after_seconds,
                    max_attempts=self._max_attempts,
                )
                if requeued or failed:
                    logger.info(
                        "Reclaimed stale jobs",
                        extra={"requeued": requeued, "failed": failed},
                    )
                claimed = await repo.claim_next_queued()
                if claimed is None:
                    return None
                return ClaimedJob(
                    id=claimed.id,
                    user_id=claimed.user_id,
                    question=claimed.question,
                    category=claimed.category,
                    depth=claimed.depth,
                    agents=tuple(claimed.agents),
                    context=dict(claimed.context or {}),
                )

    async def _monitor_job(
        self,
        analysis_id: UUID,
        pipeline_task: asyncio.Task[GraphRunResult],
        stop_monitor: asyncio.Event,
        cancelled_by_user: asyncio.Event,
    ) -> None:
        while not stop_monitor.is_set():
            try:
                await asyncio.wait_for(
                    stop_monitor.wait(),
                    timeout=self._heartbeat_interval_seconds,
                )
                return
            except TimeoutError:
                pass

            try:
                async with self._session_factory() as session:
                    async with session.begin():
                        repo = WorkerRepository(session)
                        await repo.update_heartbeat(analysis_id)
                        if await repo.is_cancelled(analysis_id):
                            cancelled_by_user.set()
                            pipeline_task.cancel()
                            return
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning(
                    "Worker heartbeat monitor error for analysis_id=%s (%s)",
                    analysis_id,
                    type(exc).__name__,
                )

    async def _persist_success(
        self,
        job: ClaimedJob,
        result: GraphRunResult,
        budget: BudgetManager,
    ) -> bool:
        mapped = map_graph_result_to_persistence(result)
        budget_usage = _budget_records_to_usage_rows(budget)
        if budget_usage:
            mapped["usage_rows"] = budget_usage
        async with self._session_factory() as session:
            async with session.begin():
                repo = WorkerRepository(session)
                return await repo.save_persisted_results(
                    analysis_id=job.id,
                    user_id=job.user_id,
                    **mapped,
                )

    async def _persist_failure(
        self,
        job: ClaimedJob,
        error_code: str,
        budget: BudgetManager,
    ) -> bool:
        usage_rows = _budget_records_to_usage_rows(budget)
        async with self._session_factory() as session:
            async with session.begin():
                repo = WorkerRepository(session)
                return await repo.mark_failed(
                    analysis_id=job.id,
                    user_id=job.user_id,
                    error_code=error_code,
                    usage_rows=usage_rows,
                )

    async def run_once(self) -> bool:
        if self._active_pipeline_task is not None and not self._active_pipeline_task.done():
            logger.warning("Skipping claim because a previous pipeline task is still active")
            return False

        job = await self._claim_job()
        if job is None:
            return False

        request = build_analysis_request(job)
        budget = BudgetManager(cap_usd=self._settings.run_cost_cap_usd)
        stop_monitor = asyncio.Event()
        cancelled_by_user = asyncio.Event()

        pipeline_task: asyncio.Task[GraphRunResult] = asyncio.create_task(
            self._pipeline_runner(
                request,
                provider=self._provider,
                settings=self._settings,
                budget_manager=budget,
                run_timeout_seconds=DEFAULT_LIMITS.run_timeout_seconds,
            )
        )
        self._active_pipeline_task = pipeline_task
        monitor_task = asyncio.create_task(
            self._monitor_job(job.id, pipeline_task, stop_monitor, cancelled_by_user)
        )

        result: GraphRunResult | None = None
        failure_code: str | None = None
        try:
            result = await pipeline_task
        except asyncio.CancelledError:
            if not cancelled_by_user.is_set():
                raise
            try:
                await asyncio.wait_for(
                    asyncio.shield(pipeline_task),
                    timeout=self._cancellation_grace_seconds,
                )
            except TimeoutError:
                logger.warning(
                    "Cancellation grace period (%.2fs) expired for analysis_id=%s; "
                    "waiting for pipeline task to terminate before persisting usage",
                    self._cancellation_grace_seconds,
                    job.id,
                )
                with suppress(asyncio.CancelledError):
                    await pipeline_task
            except asyncio.CancelledError:
                pass
        except Exception as exc:
            failure_code = classify_worker_error_code(exc)
        finally:
            stop_monitor.set()
            monitor_task.cancel()
            with suppress(asyncio.CancelledError):
                await monitor_task
            if pipeline_task.done():
                self._active_pipeline_task = None

        if cancelled_by_user.is_set():
            await self._persist_failure(job, "cancelled", budget)
            logger.info("Analysis cancelled during execution analysis_id=%s", job.id)
            return True

        if failure_code is not None:
            persisted = await self._persist_failure(job, failure_code, budget)
            logger.info(
                "Analysis failed analysis_id=%s error_code=%s persisted=%s",
                job.id,
                failure_code,
                persisted,
            )
            return True

        assert result is not None
        saved = await self._persist_success(job, result, budget)
        logger.info(
            "Analysis finished analysis_id=%s persisted=%s",
            job.id,
            saved,
        )
        return True

    async def run_forever(self) -> None:
        logger.info("Cognify analysis worker started")
        while not self._shutdown_event.is_set():
            try:
                worked = await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.error("Worker loop iteration failed (%s)", type(exc).__name__)
                worked = False

            if not worked and not self._shutdown_event.is_set():
                with suppress(TimeoutError):
                    await asyncio.wait_for(
                        self._shutdown_event.wait(),
                        timeout=self._poll_interval_seconds,
                    )
        logger.info("Cognify analysis worker stopped cleanly")


def main() -> None:
    """Start the standalone worker process.

    Production worker deployment should use Linux so asyncio SIGINT/SIGTERM
    signal handlers trigger graceful shutdown cleanly; on Windows, Ctrl+C may
    deliver KeyboardInterrupt instead.
    """
    settings = get_settings()
    configure_logging(settings.log_level)
    provider = build_provider(settings)
    session_factory = get_worker_session_factory()
    worker = AnalysisWorker(
        session_factory=session_factory,
        provider=provider,
        settings=settings,
    )

    async def _run() -> None:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            with suppress(NotImplementedError):
                loop.add_signal_handler(sig, worker.request_shutdown)
        try:
            await worker.run_forever()
        finally:
            with suppress(RuntimeError):
                await get_worker_engine().dispose()

    asyncio.run(_run())


if __name__ == "__main__":
    main()
