"""Worker-only PostgreSQL repository methods (NEVER used for ordinary user reads).

Uses `WORKER_DATABASE_URL` sessions with explicit `user_id` ownership checks on
every mutation and transaction-scoped advisory locks for quota/spend checks.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.analysis import (
    AgentExecution,
    Analysis,
    AnalysisEvent,
    DecisionReportModel,
    ReportEvidence,
    UsageRecord,
)

_GLOBAL_SPEND_LOCK_SQL = text(
    "SELECT pg_advisory_xact_lock(hashtextextended('cognify:global_daily_spend', 0))"
)
_USER_QUOTA_LOCK_SQL = text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))")
_GLOBAL_SPEND_STATE_SQL = text(
    "SELECT recorded_spend_usd, inflight_count FROM public.get_global_daily_spend_state()"
)


def _utc_day_start() -> datetime:
    now = datetime.now(UTC)
    return datetime(now.year, now.month, now.day, tzinfo=UTC)


class WorkerRepository:
    """Atomic queue claiming, locks, heartbeats, and result persistence for the worker role."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @property
    def session(self) -> AsyncSession:
        return self._session

    async def acquire_user_quota_lock(self, user_id: UUID) -> None:
        await self._session.execute(
            _USER_QUOTA_LOCK_SQL,
            {"lock_key": f"cognify:user_quota:{user_id}"},
        )

    async def acquire_global_spend_lock(self) -> None:
        await self._session.execute(_GLOBAL_SPEND_LOCK_SQL)

    async def get_global_daily_spend_state(self) -> tuple[Decimal, int]:
        """Read global daily spend and in-flight count via the restricted SECURITY DEFINER fn."""
        result = await self._session.execute(_GLOBAL_SPEND_STATE_SQL)
        row = result.one()
        spend = row[0] if isinstance(row[0], Decimal) else Decimal(str(row[0] or 0))
        return spend, int(row[1] or 0)

    async def count_user_runs_today(
        self,
        user_id: UUID,
        *,
        since: datetime | None = None,
    ) -> int:
        cutoff = since or _utc_day_start()
        stmt = select(func.count(Analysis.id)).where(
            Analysis.user_id == user_id,
            Analysis.created_at >= cutoff,
            Analysis.status != "draft",
        )
        result = await self._session.execute(stmt)
        return int(result.scalar_one() or 0)

    async def sum_global_spend_today(self, *, since: datetime | None = None) -> Decimal:
        cutoff = since or _utc_day_start()
        stmt = select(func.coalesce(func.sum(UsageRecord.cost_usd), 0)).where(
            UsageRecord.created_at >= cutoff
        )
        result = await self._session.execute(stmt)
        value = result.scalar_one()
        return value if isinstance(value, Decimal) else Decimal(str(value or 0))

    async def count_inflight_runs(self) -> int:
        stmt = select(func.count(Analysis.id)).where(
            Analysis.status.in_(("queued", "running"))
        )
        result = await self._session.execute(stmt)
        return int(result.scalar_one() or 0)

    async def claim_next_queued(self) -> Analysis | None:
        now = datetime.now(UTC)
        select_stmt = (
            select(Analysis.id)
            .where(Analysis.status == "queued")
            .order_by(Analysis.created_at.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        claimed_id = (await self._session.execute(select_stmt)).scalar_one_or_none()
        if claimed_id is None:
            return None

        update_stmt = (
            update(Analysis)
            .where(Analysis.id == claimed_id, Analysis.status == "queued")
            .values(
                status="running",
                attempt=Analysis.attempt + 1,
                started_at=now,
                heartbeat_at=now,
                updated_at=now,
            )
            .returning(Analysis)
        )
        return (await self._session.execute(update_stmt)).scalar_one_or_none()

    async def reclaim_stale_jobs(
        self,
        *,
        stale_after_seconds: int = 90,
        max_attempts: int = 2,
    ) -> tuple[int, int]:
        now = datetime.now(UTC)
        cutoff = now - timedelta(seconds=stale_after_seconds)

        requeue_stmt = (
            update(Analysis)
            .where(
                Analysis.status == "running",
                Analysis.heartbeat_at < cutoff,
                Analysis.attempt < max_attempts,
            )
            .values(status="queued", heartbeat_at=None, updated_at=now)
        )
        fail_stmt = (
            update(Analysis)
            .where(
                Analysis.status == "running",
                Analysis.heartbeat_at < cutoff,
                Analysis.attempt >= max_attempts,
            )
            .values(
                status="failed",
                error_code="worker_timeout",
                completed_at=now,
                updated_at=now,
            )
        )
        requeued = int((await self._session.execute(requeue_stmt)).rowcount or 0)
        failed = int((await self._session.execute(fail_stmt)).rowcount or 0)
        return requeued, failed

    async def update_heartbeat(self, analysis_id: UUID) -> None:
        now = datetime.now(UTC)
        stmt = (
            update(Analysis)
            .where(Analysis.id == analysis_id, Analysis.status == "running")
            .values(heartbeat_at=now, updated_at=now)
        )
        await self._session.execute(stmt)

    async def is_cancelled(self, analysis_id: UUID) -> bool:
        stmt = select(Analysis.status).where(Analysis.id == analysis_id)
        status = (await self._session.execute(stmt)).scalar_one_or_none()
        return status == "cancelled"

    async def append_event(
        self,
        analysis_id: UUID,
        event_type: str,
        payload: dict[str, Any],
    ) -> AnalysisEvent:
        seq_stmt = select(func.coalesce(func.max(AnalysisEvent.seq), 0)).where(
            AnalysisEvent.analysis_id == analysis_id
        )
        next_seq = int((await self._session.execute(seq_stmt)).scalar_one() or 0) + 1
        event = AnalysisEvent(
            analysis_id=analysis_id,
            seq=next_seq,
            type=event_type,
            payload=payload,
        )
        self._session.add(event)
        await self._session.flush()
        return event

    async def save_persisted_results(
        self,
        *,
        analysis_id: UUID,
        user_id: UUID,
        degraded: bool,
        report_payload: dict[str, Any],
        confidence_level: str,
        schema_version: int,
        evidence_rows: list[dict[str, Any]],
        execution_rows: list[dict[str, Any]],
        usage_rows: list[dict[str, Any]],
    ) -> bool:
        now = datetime.now(UTC)
        for row in usage_rows:
            self._session.add(UsageRecord(user_id=user_id, analysis_id=analysis_id, **row))

        stmt = (
            update(Analysis)
            .where(
                Analysis.id == analysis_id,
                Analysis.user_id == user_id,
                Analysis.status == "running",
            )
            .values(
                status="completed",
                degraded=degraded,
                completed_at=now,
                updated_at=now,
            )
        )
        result = await self._session.execute(stmt)
        if not result.rowcount:
            await self._session.flush()
            return False

        report = DecisionReportModel(
            analysis_id=analysis_id,
            content=report_payload,
            confidence=confidence_level,
            schema_version=schema_version,
        )
        self._session.add(report)
        await self._session.flush()

        for row in evidence_rows:
            self._session.add(ReportEvidence(report_id=report.id, **row))
        for row in execution_rows:
            self._session.add(AgentExecution(analysis_id=analysis_id, **row))

        await self.append_event(
            analysis_id,
            "report.ready",
            {
                "analysis_id": str(analysis_id),
                "confidence": confidence_level,
                "degraded": degraded,
            },
        )
        await self.append_event(
            analysis_id,
            "run.status",
            {"status": "completed", "degraded": degraded},
        )
        await self._session.flush()
        return True

    async def mark_failed(
        self,
        *,
        analysis_id: UUID,
        user_id: UUID,
        error_code: str,
        usage_rows: list[dict[str, Any]] | None = None,
    ) -> bool:
        now = datetime.now(UTC)
        for row in usage_rows or ():
            self._session.add(UsageRecord(user_id=user_id, analysis_id=analysis_id, **row))

        stmt = (
            update(Analysis)
            .where(
                Analysis.id == analysis_id,
                Analysis.user_id == user_id,
                Analysis.status == "running",
            )
            .values(
                status="failed",
                error_code=error_code,
                completed_at=now,
                updated_at=now,
            )
        )
        result = await self._session.execute(stmt)
        if not result.rowcount:
            await self._session.flush()
            return False

        await self.append_event(
            analysis_id,
            "run.failed",
            {"error_code": error_code},
        )
        await self.append_event(
            analysis_id,
            "run.status",
            {"status": "failed", "error_code": error_code},
        )
        await self._session.flush()
        return True
