"""Authenticated FastAPI endpoints for decision analyses."""

from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthContext, get_current_user
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.db.repositories.analyses import AnalysisRepository
from app.db.repositories.reports import ReportRepository
from app.db.rls import scoped_request_session
from app.db.session import get_request_session_factory
from app.schemas.analysis import AnalysisRequest
from app.schemas.api_analyses import (
    AnalysisCancelResponse,
    AnalysisDetailResponse,
    AnalysisListResponse,
    AnalysisReportResponse,
    AnalysisStatus,
    AnalysisSubmitResponse,
    AnalysisSummaryResponse,
)
from app.schemas.common import AnalysisCategory
from app.services.analyses import AnalysisService

router = APIRouter(prefix="/analyses", tags=["analyses"])


async def get_analysis_session(
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
) -> AsyncIterator[AsyncSession]:
    """Yield an RLS-scoped request session; never uses worker credentials."""
    async with scoped_request_session(get_request_session_factory(), auth) as session:
        yield session


@router.post("", response_model=AnalysisSubmitResponse)
async def submit_analysis(
    payload: AnalysisRequest,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AnalysisSubmitResponse:
    service = AnalysisService.from_session(
        session,
        enable_quota_locks=True,
        daily_run_limit=settings.daily_run_limit,
        global_daily_spend_usd=settings.global_daily_spend_usd,
        run_cost_cap_usd=settings.run_cost_cap_usd,
    )
    try:
        result, status_code = await service.submit_analysis(
            payload,
            auth,
            idempotency_key=idempotency_key,
        )
    except ValueError as exc:
        raise ApiError(
            status_code=422,
            code="validation_error",
            message=str(exc),
        ) from exc
    response.status_code = status_code
    return result


@router.get("", response_model=AnalysisListResponse)
async def list_analyses(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    category: AnalysisCategory | None = Query(default=None),  # noqa: B008
    status: AnalysisStatus | None = Query(default=None),  # noqa: B008
    saved: bool | None = Query(default=None),
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> AnalysisListResponse:
    repo = AnalysisRepository(session)
    rows = await repo.list_for_user(
        auth.user_id,
        limit=limit,
        offset=offset,
        category=category,
        status=status,
        saved=saved,
    )
    return AnalysisListResponse(
        items=[
            AnalysisSummaryResponse(
                id=row.id,
                title=row.title,
                category=row.category,
                depth=row.depth,
                status=row.status,
                degraded=row.degraded,
                is_saved=row.is_saved,
                project_id=row.project_id,
                created_at=row.created_at,
            )
            for row in rows
        ],
        limit=limit,
        offset=offset,
    )


@router.get("/{analysis_id}", response_model=AnalysisDetailResponse)
async def get_analysis(
    analysis_id: UUID,
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> AnalysisDetailResponse:
    repo = AnalysisRepository(session)
    row = await repo.get_for_user(analysis_id, auth.user_id)
    if row is None:
        raise ApiError(
            status_code=404,
            code="analysis_not_found",
            message="The requested analysis does not exist.",
        )
    return AnalysisDetailResponse(
        id=row.id,
        title=row.title,
        question=row.question,
        category=row.category,
        depth=row.depth,
        agents=list(row.agents),
        context=dict(row.context or {}),
        status=row.status,
        degraded=row.degraded,
        is_saved=row.is_saved,
        attempt=row.attempt,
        project_id=row.project_id,
        started_at=row.started_at,
        completed_at=row.completed_at,
        error_code=row.error_code,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("/{analysis_id}/report", response_model=AnalysisReportResponse)
async def get_analysis_report(
    analysis_id: UUID,
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> AnalysisReportResponse:
    report = await ReportRepository(session).get_report_for_user(analysis_id, auth.user_id)
    if report is None:
        raise ApiError(
            status_code=404,
            code="report_not_found",
            message="The requested decision report does not exist.",
        )
    return AnalysisReportResponse(
        id=report.id,
        analysis_id=report.analysis_id,
        content=dict(report.content),
        confidence=report.confidence,
        schema_version=report.schema_version,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


@router.post("/{analysis_id}/cancel", response_model=AnalysisCancelResponse)
async def cancel_analysis(
    analysis_id: UUID,
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> AnalysisCancelResponse:
    service = AnalysisService.from_session(session, enable_quota_locks=False)
    return await service.cancel_analysis(analysis_id, auth)
