"""Central, date-aware Standard paid-tier pricing table for Gemini models.

All rates are USD per 1,000,000 tokens (Standard tier only — never Batch/Flex).
Thinking tokens are billed at the output token rate and capped together with
final output tokens by `max_output_tokens`.
"""

import math
from dataclasses import dataclass
from datetime import UTC, date, datetime

from app.schemas.usage import TokenUsage


@dataclass(frozen=True)
class ModelRate:
    model_id: str
    input_usd_per_1m: float
    output_usd_per_1m: float
    effective_from: date
    effective_until: date | None = None


STANDARD_RATES: tuple[ModelRate, ...] = (
    ModelRate(
        model_id="gemini-3.1-flash-lite",
        input_usd_per_1m=0.25,
        output_usd_per_1m=1.50,
        effective_from=date(2026, 1, 1),
        effective_until=None,
    ),
    ModelRate(
        model_id="gemini-3.5-flash-lite",
        input_usd_per_1m=0.30,
        output_usd_per_1m=2.50,
        effective_from=date(2026, 1, 1),
        effective_until=None,
    ),
    ModelRate(
        model_id="gemini-3.8-flash",
        input_usd_per_1m=0.75,
        output_usd_per_1m=3.75,
        effective_from=date(2026, 1, 1),
        effective_until=date(2026, 12, 31),
    ),
    ModelRate(
        model_id="gemini-3.8-flash",
        input_usd_per_1m=1.50,
        output_usd_per_1m=7.50,
        effective_from=date(2027, 1, 1),
        effective_until=None,
    ),
)


class UnknownModelPricingError(KeyError):
    """Raised when no Standard paid-tier rate exists for the requested model/date."""


def _normalize_date(as_of: date | datetime | None) -> date:
    if as_of is None:
        return datetime.now(UTC).date()
    if isinstance(as_of, datetime):
        return as_of.astimezone(UTC).date() if as_of.tzinfo else as_of.date()
    return as_of


def get_model_rate(model_id: str, as_of: date | datetime | None = None) -> ModelRate:
    target = _normalize_date(as_of)
    for rate in STANDARD_RATES:
        if rate.model_id != model_id:
            continue
        if target < rate.effective_from:
            continue
        if rate.effective_until is not None and target > rate.effective_until:
            continue
        return rate
    raise UnknownModelPricingError(
        f"No Standard paid-tier pricing configured for model='{model_id}' on {target.isoformat()}."
    )


def estimate_input_tokens(text: str, *, schema_json: str = "") -> int:
    """Conservative input token estimate covering request payload + serialized response schema.

    Uses ~2.5 chars/token plus a fixed overhead buffer so dense JSON, punctuation,
    and Gemini's injected `response_schema` are safely over-estimated rather than
    under-reserved.
    """
    combined_len = len(text or "") + len(schema_json or "")
    if combined_len == 0:
        return 0
    return math.ceil(combined_len / 2.5) + 128


def compute_cost_usd(
    model_id: str,
    tokens: TokenUsage,
    as_of: date | datetime | None = None,
) -> float:
    """Compute exact Standard-tier USD cost including thinking tokens at output rate."""
    rate = get_model_rate(model_id, as_of=as_of)
    input_cost = (tokens.input_tokens / 1_000_000) * rate.input_usd_per_1m
    output_cost = (tokens.billable_output_tokens / 1_000_000) * rate.output_usd_per_1m
    return round(input_cost + output_cost, 8)


def estimate_worst_case_cost_usd(
    model_id: str,
    estimated_input_tokens: int,
    max_output_tokens: int,
    as_of: date | datetime | None = None,
) -> float:
    """Compute worst-case cost reservation assuming full `max_output_tokens` consumption.

    Because `max_output_tokens` caps thinking + final output tokens combined,
    reserving it at the output rate bounds total billable output cost.
    """
    return compute_cost_usd(
        model_id,
        TokenUsage(input_tokens=estimated_input_tokens, output_tokens=max_output_tokens),
        as_of=as_of,
    )
