from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.analyses import get_analysis_session
from app.core.auth import AuthContext, get_current_user
from app.core.errors import ApiError
from app.db.repositories.analytics import AnalyticsRepository
from app.schemas.api_analytics import ALLOWED_ANALYTICS_DAYS, AnalyticsSummaryResponse

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("", response_model=AnalyticsSummaryResponse)
async def get_analytics_summary(
    days: int = Query(default=30),
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> AnalyticsSummaryResponse:
    if days not in ALLOWED_ANALYTICS_DAYS:
        raise ApiError(
            status_code=422,
            code="validation_error",
            message="days must be one of 7, 30, or 90.",
        )
    return await AnalyticsRepository(session).get_summary_for_user(
        auth.user_id,
        days=days,
    )
