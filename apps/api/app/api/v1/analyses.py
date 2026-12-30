"""Authenticated FastAPI endpoints for decision analyses."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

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
logger = logging.getLogger(__name__)

_TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})
SSE_POLL_INTERVAL_SECONDS = 1.0
SSE_HEARTBEAT_INTERVAL_SECONDS = 15.0


def get_analysis_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the request-role session factory; never uses worker credentials."""
    return get_request_session_factory()


def _parse_after_seq(last_event_id: str | None, after_seq_query: int | None) -> int:
    if last_event_id is not None:
        raw = last_event_id.strip()
        if not raw:
            raise ApiError(
                status_code=422,
                code="validation_error",
                message="Last-Event-ID header must be a non-negative integer.",
            )
        try:
            parsed = int(raw)
        except ValueError as exc:
            raise ApiError(
                status_code=422,
                code="validation_error",
                message="Last-Event-ID header must be a non-negative integer.",
            ) from exc
        if parsed < 0:
            raise ApiError(
                status_code=422,
                code="validation_error",
                message="Last-Event-ID header must be a non-negative integer.",
            )
        return parsed

    if after_seq_query is not None:
        if after_seq_query < 0:
            raise ApiError(
                status_code=422,
                code="validation_error",
                message="after_seq must be a non-negative integer.",
            )
        return after_seq_query

    return 0


def _format_sse_event(seq: int, event_type: str, payload: dict) -> str:
    data = json.dumps(payload, separators=(",", ":"))
    return f"id: {seq}\nevent: {event_type}\ndata: {data}\n\n"


async def get_analysis_session(
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session_factory: async_sessionmaker[AsyncSession] = Depends(get_analysis_session_factory),  # noqa: B008
) -> AsyncIterator[AsyncSession]:
    """Yield an RLS-scoped request session; never uses worker credentials."""
    async with scoped_request_session(session_factory, auth) as session:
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


@router.get("/{analysis_id}/events")
async def stream_analysis_events(
    analysis_id: UUID,
    request: Request,
    after_seq: int | None = Query(default=None),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session_factory: async_sessionmaker[AsyncSession] = Depends(get_analysis_session_factory),  # noqa: B008
) -> StreamingResponse:
    """Stream persisted analysis lifecycle events via Server-Sent Events."""
    start_after_seq = _parse_after_seq(last_event_id, after_seq)

    async with scoped_request_session(session_factory, auth) as session:
        existing = await AnalysisRepository(session).get_for_user(analysis_id, auth.user_id)
        if existing is None:
            raise ApiError(
                status_code=404,
                code="analysis_not_found",
                message="The requested analysis does not exist.",
            )

    async def _event_stream() -> AsyncIterator[str]:
        loop = asyncio.get_running_loop()
        cursor = start_after_seq
        last_emit = loop.time()

        try:
            while True:
                if await request.is_disconnected():
                    return

                emitted = False
                is_terminal_state = False
                async with scoped_request_session(session_factory, auth) as session:
                    events = await ReportRepository(session).list_events_after(
                        analysis_id,
                        auth.user_id,
                        after_seq=cursor,
                        limit=200,
                    )
                    if not events:
                        current = await AnalysisRepository(session).get_for_user(
                            analysis_id, auth.user_id
                        )
                        is_terminal_state = (
                            current is None or current.status in _TERMINAL_STATUSES
                        )

                for event in events:
                    cursor = event.seq
                    emitted = True
                    last_emit = loop.time()
                    payload = dict(event.payload or {})
                    yield _format_sse_event(event.seq, event.type, payload)
                    if (
                        event.type == "run.status"
                        and payload.get("status") in _TERMINAL_STATUSES
                    ):
                        return

                if is_terminal_state:
                    return

                if await request.is_disconnected():
                    return

                if not emitted and (loop.time() - last_emit) >= SSE_HEARTBEAT_INTERVAL_SECONDS:
                    last_emit = loop.time()
                    yield ": heartbeat\n\n"

                await asyncio.sleep(SSE_POLL_INTERVAL_SECONDS)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning(
                "SSE stream error for analysis_id=%s (%s)",
                analysis_id,
                type(exc).__name__,
            )
            return

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{analysis_id}/cancel", response_model=AnalysisCancelResponse)
async def cancel_analysis(
    analysis_id: UUID,
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> AnalysisCancelResponse:
    service = AnalysisService.from_session(session, enable_quota_locks=False)
    return await service.cancel_analysis(analysis_id, auth)
