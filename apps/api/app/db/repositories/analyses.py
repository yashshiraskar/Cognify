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

from typing import Any
from uuid import UUID

from sqlalchemy import delete, desc, select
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


class AnalysisRepository:
    """User-scoped persistence operations for decision analyses."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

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
        if idempotency_key is not None and not idempotency_key.strip():
            raise ValueError("idempotency_key must be non-blank when supplied.")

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
            idempotency_key=idempotency_key,
        )
        self._session.add(analysis)
        await self._session.flush()
        return analysis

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
