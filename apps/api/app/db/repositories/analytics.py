from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import cast
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.analysis import (
    AgentExecution,
    Analysis,
    DecisionReportModel,
    UsageRecord,
)
from app.db.repositories.analyses import _require_user_id
from app.schemas.api_analytics import (
    ALLOWED_ANALYTICS_DAYS,
    AnalyticsAgentBreakdownItem,
    AnalyticsCountItem,
    AnalyticsDailyPoint,
    AnalyticsModelUsageItem,
    AnalyticsSummaryResponse,
    AnalyticsWindowDays,
)

_ZERO_COST = Decimal("0.000000")
_QUANT_COST = Decimal("0.000001")


def _to_decimal_cost(value: Decimal | int | float | None) -> Decimal:
    if value is None:
        return _ZERO_COST
    return Decimal(str(value)).quantize(_QUANT_COST)


def _to_day_key(raw: datetime | date) -> date:
    if isinstance(raw, datetime):
        return raw.date()
    return raw


class AnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_summary_for_user(
        self,
        user_id: UUID | str,
        *,
        days: int = 30,
    ) -> AnalyticsSummaryResponse:
        owner_id = _require_user_id(user_id)
        if days not in ALLOWED_ANALYTICS_DAYS:
            raise ValueError(f"days must be one of {ALLOWED_ANALYTICS_DAYS}.")

        window_end = datetime.now(UTC)
        window_start = (window_end - timedelta(days=days - 1)).replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        )

        status_rows = (
            await self._session.execute(
                select(
                    Analysis.status,
                    func.count(Analysis.id),
                    func.sum(case((Analysis.degraded.is_(True), 1), else_=0)),
                )
                .where(
                    Analysis.user_id == owner_id,
                    Analysis.created_at >= window_start,
                    Analysis.created_at <= window_end,
                )
                .group_by(Analysis.status)
            )
        ).all()

        status_counts: dict[str, int] = {}
        degraded_analyses = 0
        for status_val, cnt, deg in status_rows:
            status_counts[str(status_val)] = int(cnt)
            degraded_analyses += int(deg or 0)

        total_analyses = sum(status_counts.values())
        completed_analyses = status_counts.get("completed", 0)
        failed_analyses = status_counts.get("failed", 0)
        cancelled_analyses = status_counts.get("cancelled", 0)
        terminal_total = completed_analyses + failed_analyses + cancelled_analyses
        completion_rate = (
            round(completed_analyses / terminal_total, 4) if terminal_total > 0 else None
        )

        status_breakdown = [
            AnalyticsCountItem(key=k, count=v)
            for k, v in sorted(status_counts.items(), key=lambda item: (-item[1], item[0]))
        ]

        category_rows = (
            await self._session.execute(
                select(Analysis.category, func.count(Analysis.id))
                .where(
                    Analysis.user_id == owner_id,
                    Analysis.created_at >= window_start,
                    Analysis.created_at <= window_end,
                )
                .group_by(Analysis.category)
                .order_by(func.count(Analysis.id).desc(), Analysis.category.asc())
            )
        ).all()
        category_breakdown = [
            AnalyticsCountItem(key=str(cat), count=int(cnt)) for cat, cnt in category_rows
        ]

        depth_rows = (
            await self._session.execute(
                select(Analysis.depth, func.count(Analysis.id))
                .where(
                    Analysis.user_id == owner_id,
                    Analysis.created_at >= window_start,
                    Analysis.created_at <= window_end,
                )
                .group_by(Analysis.depth)
                .order_by(func.count(Analysis.id).desc(), Analysis.depth.asc())
            )
        ).all()
        depth_breakdown = [
            AnalyticsCountItem(key=str(dep), count=int(cnt)) for dep, cnt in depth_rows
        ]

        usage_totals_row = (
            await self._session.execute(
                select(
                    func.coalesce(func.sum(UsageRecord.tokens_in), 0),
                    func.coalesce(func.sum(UsageRecord.tokens_out), 0),
                    func.coalesce(func.sum(UsageRecord.cost_usd), 0),
                ).where(
                    UsageRecord.user_id == owner_id,
                    UsageRecord.created_at >= window_start,
                    UsageRecord.created_at <= window_end,
                )
            )
        ).one()

        total_tokens_in = int(usage_totals_row[0] or 0)
        total_tokens_out = int(usage_totals_row[1] or 0)
        total_cost_usd = _to_decimal_cost(usage_totals_row[2])

        latency_row = (
            await self._session.execute(
                select(
                    func.percentile_cont(0.5).within_group(UsageRecord.latency_ms),
                    func.percentile_cont(0.95).within_group(UsageRecord.latency_ms),
                ).where(
                    UsageRecord.user_id == owner_id,
                    UsageRecord.created_at >= window_start,
                    UsageRecord.created_at <= window_end,
                    UsageRecord.latency_ms >= 0,
                )
            )
        ).one()
        p50_latency_ms = (
            round(float(latency_row[0]), 1) if latency_row[0] is not None else None
        )
        p95_latency_ms = (
            round(float(latency_row[1]), 1) if latency_row[1] is not None else None
        )

        model_rows = (
            await self._session.execute(
                select(
                    UsageRecord.kind,
                    UsageRecord.model,
                    func.count(UsageRecord.id),
                    func.coalesce(func.sum(UsageRecord.tokens_in), 0),
                    func.coalesce(func.sum(UsageRecord.tokens_out), 0),
                    func.coalesce(func.sum(UsageRecord.cost_usd), 0),
                )
                .where(
                    UsageRecord.user_id == owner_id,
                    UsageRecord.created_at >= window_start,
                    UsageRecord.created_at <= window_end,
                )
                .group_by(UsageRecord.kind, UsageRecord.model)
                .order_by(func.coalesce(func.sum(UsageRecord.cost_usd), 0).desc())
            )
        ).all()
        usage_by_model = [
            AnalyticsModelUsageItem(
                kind=str(kind),
                model=str(model) if model is not None else None,
                calls=int(calls),
                tokens_in=int(t_in or 0),
                tokens_out=int(t_out or 0),
                cost_usd=_to_decimal_cost(cost),
            )
            for kind, model, calls, t_in, t_out, cost in model_rows
        ]

        agent_rows = (
            await self._session.execute(
                select(
                    AgentExecution.agent_key,
                    func.count(AgentExecution.id),
                    func.sum(case((AgentExecution.status == "succeeded", 1), else_=0)),
                    func.sum(case((AgentExecution.status == "failed", 1), else_=0)),
                    func.sum(case((AgentExecution.status == "skipped", 1), else_=0)),
                    func.sum(case((AgentExecution.status == "running", 1), else_=0)),
                )
                .join(Analysis, Analysis.id == AgentExecution.analysis_id)
                .where(
                    Analysis.user_id == owner_id,
                    AgentExecution.created_at >= window_start,
                    AgentExecution.created_at <= window_end,
                )
                .group_by(AgentExecution.agent_key)
                .order_by(func.count(AgentExecution.id).desc(), AgentExecution.agent_key.asc())
            )
        ).all()
        agent_breakdown = [
            AnalyticsAgentBreakdownItem(
                agent_key=str(agent_key),
                total=int(total),
                succeeded=int(succeeded or 0),
                failed=int(failed or 0),
                skipped=int(skipped or 0),
                running=int(running or 0),
            )
            for agent_key, total, succeeded, failed, skipped, running in agent_rows
        ]

        confidence_rows = (
            await self._session.execute(
                select(DecisionReportModel.confidence, func.count(DecisionReportModel.id))
                .join(Analysis, Analysis.id == DecisionReportModel.analysis_id)
                .where(
                    Analysis.user_id == owner_id,
                    DecisionReportModel.created_at >= window_start,
                    DecisionReportModel.created_at <= window_end,
                )
                .group_by(DecisionReportModel.confidence)
                .order_by(func.count(DecisionReportModel.id).desc(), DecisionReportModel.confidence)
            )
        ).all()
        confidence_breakdown = [
            AnalyticsCountItem(key=str(conf), count=int(cnt)) for conf, cnt in confidence_rows
        ]

        analysis_day_expr = func.date_trunc("day", Analysis.created_at, "UTC")
        analysis_daily_rows = (
            await self._session.execute(
                select(analysis_day_expr, func.count(Analysis.id))
                .where(
                    Analysis.user_id == owner_id,
                    Analysis.created_at >= window_start,
                    Analysis.created_at <= window_end,
                )
                .group_by(analysis_day_expr)
            )
        ).all()
        analyses_by_day: dict[date, int] = {
            _to_day_key(day): int(cnt) for day, cnt in analysis_daily_rows
        }

        usage_day_expr = func.date_trunc("day", UsageRecord.created_at, "UTC")
        usage_daily_rows = (
            await self._session.execute(
                select(
                    usage_day_expr,
                    func.coalesce(func.sum(UsageRecord.tokens_in), 0),
                    func.coalesce(func.sum(UsageRecord.tokens_out), 0),
                    func.coalesce(func.sum(UsageRecord.cost_usd), 0),
                )
                .where(
                    UsageRecord.user_id == owner_id,
                    UsageRecord.created_at >= window_start,
                    UsageRecord.created_at <= window_end,
                )
                .group_by(usage_day_expr)
            )
        ).all()
        usage_by_day: dict[date, tuple[int, int, Decimal]] = {
            _to_day_key(day): (int(t_in or 0), int(t_out or 0), _to_decimal_cost(cost))
            for day, t_in, t_out, cost in usage_daily_rows
        }

        daily_series: list[AnalyticsDailyPoint] = []
        cursor = window_start.date()
        end_date = window_end.date()
        while cursor <= end_date:
            t_in, t_out, cost = usage_by_day.get(cursor, (0, 0, _ZERO_COST))
            daily_series.append(
                AnalyticsDailyPoint(
                    date=cursor,
                    analyses=analyses_by_day.get(cursor, 0),
                    tokens_in=t_in,
                    tokens_out=t_out,
                    cost_usd=cost,
                )
            )
            cursor += timedelta(days=1)

        return AnalyticsSummaryResponse(
            window_days=cast(AnalyticsWindowDays, days),
            window_start=window_start,
            window_end=window_end,
            total_analyses=total_analyses,
            completed_analyses=completed_analyses,
            failed_analyses=failed_analyses,
            cancelled_analyses=cancelled_analyses,
            degraded_analyses=degraded_analyses,
            completion_rate=completion_rate,
            total_tokens_in=total_tokens_in,
            total_tokens_out=total_tokens_out,
            total_cost_usd=total_cost_usd,
            p50_latency_ms=p50_latency_ms,
            p95_latency_ms=p95_latency_ms,
            status_breakdown=status_breakdown,
            category_breakdown=category_breakdown,
            depth_breakdown=depth_breakdown,
            confidence_breakdown=confidence_breakdown,
            agent_breakdown=agent_breakdown,
            usage_by_model=usage_by_model,
            daily_series=daily_series,
        )
