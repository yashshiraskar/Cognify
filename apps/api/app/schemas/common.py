from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

ConfidenceLevel = Literal["low", "medium", "high"]
AnalysisDepth = Literal["quick", "standard", "deep"]
AnalysisCategory = Literal["business", "product", "technical", "financial", "career", "other"]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str
    version: str
    environment: str
    database_configured: bool
    timestamp: datetime


class ErrorResponse(BaseModel):
    code: str
    message: str
    request_id: str
    fields: dict[str, Any] | None = None


class AgentCatalogItem(BaseModel):
    key: str
    name: str
    description: str
    tools: list[str]
    required_in_quick: bool
    required_in_standard_deep: bool
    code_only: bool = False

