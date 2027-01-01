from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.agents.catalog import AGENT_CATALOG
from app.schemas.common import AnalysisDepth

DISPLAY_NAME_MAX_LENGTH = 80
CANONICAL_AGENT_KEYS: tuple[str, ...] = tuple(item.key for item in AGENT_CATALOG)
_AGENT_KEY_SET: frozenset[str] = frozenset(CANONICAL_AGENT_KEYS)
REQUIRED_AGENTS_BY_DEPTH: dict[str, tuple[str, ...]] = {
    "quick": tuple(item.key for item in AGENT_CATALOG if item.required_in_quick),
    "standard": tuple(item.key for item in AGENT_CATALOG if item.required_in_standard_deep),
    "deep": tuple(item.key for item in AGENT_CATALOG if item.required_in_standard_deep),
}


def canonicalize_agents(agents: list[str]) -> list[str]:
    selected = set(agents)
    return [key for key in CANONICAL_AGENT_KEYS if key in selected]


def missing_required_agents(depth: str, agents: list[str]) -> list[str]:
    selected = set(agents)
    required = REQUIRED_AGENTS_BY_DEPTH.get(depth, ())
    return [key for key in required if key not in selected]


class SettingsResponse(BaseModel):
    user_id: UUID
    email: str | None = None
    display_name: str
    default_depth: AnalysisDepth
    default_agents: list[str]
    daily_limit: int
    created_at: datetime
    updated_at: datetime


class SettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = None
    default_depth: AnalysisDepth | None = None
    default_agents: list[str] | None = None

    @field_validator("display_name", mode="before")
    @classmethod
    def _validate_display_name(cls, value: object) -> str:
        if value is None:
            raise ValueError("display_name cannot be null.")
        if not isinstance(value, str):
            raise ValueError("display_name must be a string.")
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("display_name cannot be blank.")
        if len(trimmed) > DISPLAY_NAME_MAX_LENGTH:
            raise ValueError(f"display_name must be at most {DISPLAY_NAME_MAX_LENGTH} characters.")
        return trimmed

    @field_validator("default_depth", mode="before")
    @classmethod
    def _validate_default_depth(cls, value: object) -> object:
        if value is None:
            raise ValueError("default_depth cannot be null.")
        return value

    @field_validator("default_agents", mode="before")
    @classmethod
    def _validate_default_agents(cls, value: object) -> list[str]:
        if value is None:
            raise ValueError("default_agents cannot be null.")
        if not isinstance(value, list):
            raise ValueError("default_agents must be a list of agent keys.")
        unknown: list[str] = []
        cleaned: list[str] = []
        for item in value:
            if not isinstance(item, str):
                raise ValueError("Each agent key must be a string.")
            key = item.strip()
            if key not in _AGENT_KEY_SET:
                if key not in unknown:
                    unknown.append(key)
            else:
                cleaned.append(key)
        if unknown:
            raise ValueError(f"Unknown agent keys: {', '.join(unknown)}.")
        return canonicalize_agents(cleaned)

    @model_validator(mode="after")
    def _validate_non_empty_patch(self) -> "SettingsUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one setting field must be provided.")
        if "default_depth" in self.model_fields_set and "default_agents" in self.model_fields_set:
            assert self.default_depth is not None
            assert self.default_agents is not None
            missing = missing_required_agents(self.default_depth, self.default_agents)
            if missing:
                raise ValueError(
                    f"Missing required agents for depth '{self.default_depth}': "
                    f"{', '.join(missing)}."
                )
        return self
