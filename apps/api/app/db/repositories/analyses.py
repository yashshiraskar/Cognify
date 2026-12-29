"""Minimal user-scoped repository for `public.analyses`.

Mapping contract for future API/service layers converting `AnalysisRequest`
into `analyses.context` (JSONB) without adding migration columns:
    {
        "text": request.context,
        "constraints": list(request.constraints),
        "clarifications": [item.model_dump() for item in request.clarifications],
        "project_context": request.project_context,
    }
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import delete, desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.analysis import Analysis
from app.schemas.analysis import AnalysisRequest

MAX_LIST_LIMIT = 100


def _require_user_id(user_id: UUID | str | None) -> UUID:
    if isinstance(user_id, UUID):
        return user_id
    if not isinstance(user_id, str) or not user_id.strip() or user_id != user_id.strip():
        raise ValueError("A non-blank authenticated user_id is required.")
    return UUID(user_id)


def pack_analysis_request_context(request: AnalysisRequest) -> dict[str, Any]:
    """Serialize `AnalysisRequest` supplementary fields into `analyses.context` JSONB."""
    return {
        "text": request.context,
        "constraints": list(request.constraints),
        "clarifications": [item.model_dump() for item in request.clarifications],
        "project_context": request.project_context,
    }


def _normalize_idempotency_key(idempotency_key: str | None) -> str | None:
    if idempotency_key is None:
        return None
    if not idempotency_key.strip() or idempotency_key != idempotency_key.strip():
        raise ValueError("idempotency_key must be non-blank without surrounding whitespace.")
    return idempotency_key


def _utc_day_start() -> datetime:
    now = datetime.now(UTC)
    return datetime(now.year, now.month, now.day, tzinfo=UTC)


class AnalysisRepository:
    """User-scoped persistence operations for decision analyses."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @property
    def session(self) -> AsyncSession:
        return self._session

    async def create_draft(
        self,
        user_id: UUID | str,
        *,
        title: str,
        question: str,
        category: str,
        depth: str,
        agents: list[str],
        context: dict[str, Any] | None = None,
        project_id: UUID | None = None,
        idempotency_key: str | None = None,
    ) -> Analysis:
        owner_id = _require_user_id(user_id)
        normalized_key = _normalize_idempotency_key(idempotency_key)

        analysis = Analysis(
            user_id=owner_id,
            project_id=project_id,
            title=title,
            question=question,
            category=category,
            context=dict(context) if context is not None else {},
            depth=depth,
            agents=list(agents),
            status="draft",
            idempotency_key=normalized_key,
        )
        self._session.add(analysis)
        await self._session.flush()
        return analysis

    async def create_queued(
        self,
        user_id: UUID | str,
        *,
        title: str,
        question: str,
        category: str,
        depth: str,
        agents: list[str],
        context: dict[str, Any] | None = None,
        project_id: UUID | None = None,
        idempotency_key: str | None = None,
    ) -> Analysis:
        owner_id = _require_user_id(user_id)
        normalized_key = _normalize_idempotency_key(idempotency_key)

        analysis = Analysis(
            user_id=owner_id,
            project_id=project_id,
            title=title,
            question=question,
            category=category,
            context=dict(context) if context is not None else {},
            depth=depth,
            agents=list(agents),
            status="queued",
            idempotency_key=normalized_key,
        )
        self._session.add(analysis)
        await self._session.flush()
        return analysis

    async def get_by_idempotency_key_for_user(
        self,
        user_id: UUID | str,
        idempotency_key: str,
    ) -> Analysis | None:
        owner_id = _require_user_id(user_id)
        normalized_key = _normalize_idempotency_key(idempotency_key)
        stmt = select(Analysis).where(
            Analysis.user_id == owner_id,
            Analysis.idempotency_key == normalized_key,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def count_user_runs_today(
        self,
        user_id: UUID | str,
        *,
        since: datetime | None = None,
    ) -> int:
        owner_id = _require_user_id(user_id)
        cutoff = since or _utc_day_start()
        stmt = select(func.count(Analysis.id)).where(
            Analysis.user_id == owner_id,
            Analysis.created_at >= cutoff,
            Analysis.status != "draft",
        )
        result = await self._session.execute(stmt)
        return int(result.scalar_one() or 0)

    async def cancel_for_user(self, analysis_id: UUID, user_id: UUID | str) -> Analysis | None:
        owner_id = _require_user_id(user_id)
        stmt = (
            update(Analysis)
            .where(
                Analysis.id == analysis_id,
                Analysis.user_id == owner_id,
                Analysis.status.in_(("draft", "queued", "running")),
            )
            .values(status="cancelled")
            .returning(Analysis)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_for_user(self, analysis_id: UUID, user_id: UUID | str) -> Analysis | None:
        owner_id = _require_user_id(user_id)
        stmt = select(Analysis).where(
            Analysis.id == analysis_id,
            Analysis.user_id == owner_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: UUID | str,
        *,
        limit: int = 20,
        offset: int = 0,
        category: str | None = None,
        status: str | None = None,
        saved: bool | None = None,
    ) -> list[Analysis]:
        owner_id = _require_user_id(user_id)
        if limit < 1 or limit > MAX_LIST_LIMIT:
            raise ValueError(f"limit must be between 1 and {MAX_LIST_LIMIT}.")
        if offset < 0:
            raise ValueError("offset must be non-negative.")

        stmt = select(Analysis).where(Analysis.user_id == owner_id)
        if category is not None:
            stmt = stmt.where(Analysis.category == category)
        if status is not None:
            stmt = stmt.where(Analysis.status == status)
        if saved is not None:
            stmt = stmt.where(Analysis.is_saved.is_(saved))

        stmt = stmt.order_by(desc(Analysis.created_at)).offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def delete_for_user(self, analysis_id: UUID, user_id: UUID | str) -> bool:
        owner_id = _require_user_id(user_id)
        stmt = delete(Analysis).where(
            Analysis.id == analysis_id,
            Analysis.user_id == owner_id,
        )
        result = await self._session.execute(stmt)
        return bool(result.rowcount)
