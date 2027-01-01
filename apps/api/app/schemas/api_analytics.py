from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, field_serializer

ALLOWED_ANALYTICS_DAYS = (7, 30, 90)
AnalyticsWindowDays = Literal[7, 30, 90]


class AnalyticsCountItem(BaseModel):
    key: str
    count: int


class AnalyticsAgentBreakdownItem(BaseModel):
    agent_key: str
    total: int
    succeeded: int
    failed: int
    skipped: int
    running: int


class AnalyticsModelUsageItem(BaseModel):
    kind: str
    model: str | None
    calls: int
    tokens_in: int
    tokens_out: int
    cost_usd: Decimal

    @field_serializer("cost_usd")
    def serialize_cost_usd(self, value: Decimal) -> str:
        return f"{value:.6f}"


class AnalyticsDailyPoint(BaseModel):
    date: date
    analyses: int
    tokens_in: int
    tokens_out: int
    cost_usd: Decimal

    @field_serializer("cost_usd")
    def serialize_cost_usd(self, value: Decimal) -> str:
        return f"{value:.6f}"


class AnalyticsSummaryResponse(BaseModel):
    window_days: AnalyticsWindowDays
    window_start: datetime
    window_end: datetime
    total_analyses: int
    completed_analyses: int
    failed_analyses: int
    cancelled_analyses: int
    degraded_analyses: int
    completion_rate: float | None
    total_tokens_in: int
    total_tokens_out: int
    total_cost_usd: Decimal
    p50_latency_ms: float | None
    p95_latency_ms: float | None
    status_breakdown: list[AnalyticsCountItem]
    category_breakdown: list[AnalyticsCountItem]
    depth_breakdown: list[AnalyticsCountItem]
    confidence_breakdown: list[AnalyticsCountItem]
    agent_breakdown: list[AnalyticsAgentBreakdownItem]
    usage_by_model: list[AnalyticsModelUsageItem]
    daily_series: list[AnalyticsDailyPoint]

    @field_serializer("total_cost_usd")
    def serialize_total_cost_usd(self, value: Decimal) -> str:
        return f"{value:.6f}"
