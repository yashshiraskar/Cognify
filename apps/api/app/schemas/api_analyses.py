"""HTTP DTO schemas for analysis submission, listing, detail, and cancellation."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import AnalysisCategory, AnalysisDepth

AnalysisStatus = Literal["draft", "queued", "running", "completed", "failed", "cancelled"]


class AnalysisSubmitResponse(BaseModel):
    id: UUID
    status: AnalysisStatus
    created_at: datetime | None = None
    idempotent_replay: bool = False


class AnalysisSummaryResponse(BaseModel):
    id: UUID
    title: str
    category: AnalysisCategory
    depth: AnalysisDepth
    status: AnalysisStatus
    degraded: bool = False
    is_saved: bool = False
    project_id: UUID | None = None
    created_at: datetime


class AnalysisDetailResponse(BaseModel):
    id: UUID
    title: str
    question: str
    category: AnalysisCategory
    depth: AnalysisDepth
    agents: list[str]
    context: dict[str, Any] = Field(default_factory=dict)
    status: AnalysisStatus
    degraded: bool = False
    is_saved: bool = False
    attempt: int = 0
    project_id: UUID | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_code: str | None = None
    created_at: datetime
    updated_at: datetime


class AnalysisListResponse(BaseModel):
    items: list[AnalysisSummaryResponse]
    limit: int
    offset: int


class AnalysisCancelResponse(BaseModel):
    id: UUID
    status: AnalysisStatus


class AnalysisReportResponse(BaseModel):
    id: UUID
    analysis_id: UUID
    content: dict[str, Any]
    confidence: Literal["low", "medium", "high"]
    schema_version: int
    created_at: datetime
    updated_at: datetime
