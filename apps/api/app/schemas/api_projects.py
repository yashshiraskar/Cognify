"""HTTP DTO schemas for authenticated Projects CRUD endpoints."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


def _strip_required_name(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("Project name must not be blank.")
    if len(stripped) > 100:
        raise ValueError("Project name must not exceed 100 characters.")
    return stripped


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    context_summary: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _strip_required_name(value)


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    context_summary: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Project name cannot be null.")
        return _strip_required_name(value)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "ProjectUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update.")
        return self


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    context_summary: str | None = None
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    limit: int
    offset: int
