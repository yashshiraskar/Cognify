"""Authenticated FastAPI CRUD endpoints for decision projects."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.analyses import get_analysis_session
from app.core.auth import AuthContext, get_current_user
from app.core.errors import ApiError
from app.db.models.core import Project
from app.db.repositories.projects import ProjectRepository
from app.schemas.api_projects import (
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdateRequest,
)

router = APIRouter(prefix="/projects", tags=["projects"])


def _to_response(project: Project) -> ProjectResponse:
    return ProjectResponse(
        id=project.id,
        name=project.name,
        context_summary=project.context_summary,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _not_found() -> ApiError:
    return ApiError(
        status_code=404,
        code="project_not_found",
        message="The requested project does not exist.",
    )


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> ProjectListResponse:
    rows = await ProjectRepository(session).list_for_user(
        auth.user_id,
        limit=limit,
        offset=offset,
    )
    return ProjectListResponse(
        items=[_to_response(row) for row in rows],
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=ProjectResponse, status_code=201)
async def create_project(
    payload: ProjectCreateRequest,
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> ProjectResponse:
    project = await ProjectRepository(session).create_for_user(
        auth.user_id,
        name=payload.name,
        context_summary=payload.context_summary,
    )
    return _to_response(project)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> ProjectResponse:
    project = await ProjectRepository(session).get_for_user(project_id, auth.user_id)
    if project is None:
        raise _not_found()
    return _to_response(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    payload: ProjectUpdateRequest,
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> ProjectResponse:
    fields = payload.model_fields_set
    kwargs: dict[str, str | None] = {}
    if "name" in fields:
        kwargs["name"] = payload.name
    if "context_summary" in fields:
        kwargs["context_summary"] = payload.context_summary

    project = await ProjectRepository(session).update_for_user(
        project_id,
        auth.user_id,
        **kwargs,
    )
    if project is None:
        raise _not_found()
    return _to_response(project)


@router.delete("/{project_id}", status_code=204)
async def delete_project(
    project_id: UUID,
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> Response:
    deleted = await ProjectRepository(session).delete_for_user(project_id, auth.user_id)
    if not deleted:
        raise _not_found()
    return Response(status_code=204)
