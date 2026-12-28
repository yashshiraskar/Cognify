"""Provider-agnostic LLM interface and typed error hierarchy."""

from dataclasses import dataclass
from typing import Protocol, TypeVar

from pydantic import BaseModel

from app.schemas.usage import TokenUsage

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Base error for LLM provider failures."""

    def __init__(self, message: str, *, code: str = "llm_error", retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable


class LLMTransientError(LLMError):
    """Transient network, 429 rate-limit, or 5xx upstream failure (eligible for explicit retry)."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "llm_transient",
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message, code=code, retryable=True)
        self.retry_after_seconds = retry_after_seconds


class LLMTimeoutError(LLMTransientError):
    """Model call exceeded configured timeout."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="llm_timeout")


class LLMAuthError(LLMError):
    """Invalid credentials or permission failure (never retried)."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="llm_auth", retryable=False)


class LLMSchemaError(LLMError):
    """Response failed JSON parsing or Pydantic validation (eligible for 1 repair call)."""

    def __init__(
        self,
        message: str,
        *,
        raw_text: str = "",
        tokens: TokenUsage | None = None,
    ) -> None:
        super().__init__(message, code="llm_schema_error", retryable=False)
        self.raw_text = raw_text
        self.tokens = tokens or TokenUsage()


@dataclass(frozen=True)
class LLMRequest:
    system_instruction: str
    prompt: str
    model: str
    max_output_tokens: int
    temperature: float = 0.2
    timeout_seconds: float = 90.0


@dataclass(frozen=True)
class LLMResult:
    raw_text: str
    tokens: TokenUsage
    latency_ms: int
    model: str
    finish_reason: str | None = None


class LLMProvider(Protocol):
    """Single replaceable interface isolating all SDK-specific code."""

    @property
    def auto_retries_disabled(self) -> bool: ...

    async def generate_json(
        self,
        request: LLMRequest,
        schema: type[BaseModel],
    ) -> LLMResult: ...
