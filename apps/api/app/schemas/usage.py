from datetime import UTC, datetime

from pydantic import BaseModel, Field


class TokenUsage(BaseModel):
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    thinking_tokens: int = Field(default=0, ge=0)

    @property
    def billable_output_tokens(self) -> int:
        # Gemini bills hidden thinking tokens at the output token rate.
        return self.output_tokens + self.thinking_tokens


class ModelCallUsage(BaseModel):
    call_id: str
    agent_key: str
    model: str
    prompt_version: str
    attempt: int = 1
    kind: str = "initial"  # initial | retry | repair
    tokens: TokenUsage
    reserved_usd: float = Field(ge=0)
    actual_cost_usd: float = Field(ge=0)
    cumulative_spent_usd: float = Field(default=0.0, ge=0)
    latency_ms: int = Field(ge=0)
    max_output_tokens: int = Field(ge=1)
    succeeded: bool = True
    error_code: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class BudgetSummary(BaseModel):
    cap_usd: float
    spent_usd: float
    active_reserved_usd: float
    remaining_usd: float
    overrun_usd: float = 0.0
    call_count: int
    total_input_tokens: int
    total_output_tokens: int
    total_thinking_tokens: int
    exhausted: bool = False
