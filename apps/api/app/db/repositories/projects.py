"""User-scoped repository for `public.projects`."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.core import Project
from app.db.repositories.analyses import _require_user_id

MAX_PROJECTS_LIST_LIMIT = 100
_UNSET = object()


class ProjectRepository:
    """User-scoped CRUD operations for decision projects under PostgreSQL RLS."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_for_user(
        self,
        user_id: UUID | str,
        *,
        name: str,
        context_summary: str | None = None,
    ) -> Project:
        owner_id = _require_user_id(user_id)
        project = Project(
            user_id=owner_id,
            name=name,
            context_summary=context_summary,
        )
        self._session.add(project)
        await self._session.flush()
        return project

    async def list_for_user(
        self,
        user_id: UUID | str,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Project]:
        owner_id = _require_user_id(user_id)
        if limit < 1 or limit > MAX_PROJECTS_LIST_LIMIT:
            raise ValueError(f"limit must be between 1 and {MAX_PROJECTS_LIST_LIMIT}.")
        if offset < 0:
            raise ValueError("offset must be non-negative.")

        stmt = (
            select(Project)
            .where(Project.user_id == owner_id)
            .order_by(desc(Project.created_at))
            .offset(offset)
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_for_user(self, project_id: UUID, user_id: UUID | str) -> Project | None:
        owner_id = _require_user_id(user_id)
        stmt = select(Project).where(
            Project.id == project_id,
            Project.user_id == owner_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_for_user(
        self,
        project_id: UUID,
        user_id: UUID | str,
        *,
        name: str | object = _UNSET,
        context_summary: str | None | object = _UNSET,
    ) -> Project | None:
        project = await self.get_for_user(project_id, user_id)
        if project is None:
            return None

        if name is not _UNSET:
            project.name = name  # type: ignore[assignment]
        if context_summary is not _UNSET:
            project.context_summary = context_summary  # type: ignore[assignment]
        project.updated_at = datetime.now(UTC)
        await self._session.flush()
        return project

    async def delete_for_user(self, project_id: UUID, user_id: UUID | str) -> bool:
        owner_id = _require_user_id(user_id)
        stmt = delete(Project).where(
            Project.id == project_id,
            Project.user_id == owner_id,
        )
        result = await self._session.execute(stmt)
        return bool(result.rowcount)
