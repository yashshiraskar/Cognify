"""Minimal user-scoped read repository for reports, events, and agent executions."""

from uuid import UUID

from sqlalchemy import asc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.analysis import (
    AgentExecution,
    Analysis,
    AnalysisEvent,
    DecisionReportModel,
)
from app.db.repositories.analyses import _require_user_id

MAX_EVENTS_LIMIT = 500


class ReportRepository:
    """User-scoped read operations establishing ownership through `analyses.user_id`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_report_for_user(
        self,
        analysis_id: UUID,
        user_id: UUID | str,
    ) -> DecisionReportModel | None:
        owner_id = _require_user_id(user_id)
        stmt = (
            select(DecisionReportModel)
            .join(Analysis, Analysis.id == DecisionReportModel.analysis_id)
            .where(
                DecisionReportModel.analysis_id == analysis_id,
                Analysis.user_id == owner_id,
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_events_after(
        self,
        analysis_id: UUID,
        user_id: UUID | str,
        *,
        after_seq: int = 0,
        limit: int = 200,
    ) -> list[AnalysisEvent]:
        owner_id = _require_user_id(user_id)
        if after_seq < 0:
            raise ValueError("after_seq must be non-negative.")
        if limit < 1 or limit > MAX_EVENTS_LIMIT:
            raise ValueError(f"limit must be between 1 and {MAX_EVENTS_LIMIT}.")

        stmt = (
            select(AnalysisEvent)
            .join(Analysis, Analysis.id == AnalysisEvent.analysis_id)
            .where(
                AnalysisEvent.analysis_id == analysis_id,
                Analysis.user_id == owner_id,
                AnalysisEvent.seq > after_seq,
            )
            .order_by(asc(AnalysisEvent.seq))
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_executions_for_user(
        self,
        analysis_id: UUID,
        user_id: UUID | str,
    ) -> list[AgentExecution]:
        owner_id = _require_user_id(user_id)
        stmt = (
            select(AgentExecution)
            .join(Analysis, Analysis.id == AgentExecution.analysis_id)
            .where(
                AgentExecution.analysis_id == analysis_id,
                Analysis.user_id == owner_id,
            )
            .order_by(asc(AgentExecution.started_at), asc(AgentExecution.created_at))
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
