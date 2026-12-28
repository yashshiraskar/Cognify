"""Structured LLM call executor with atomic reservations, retries, repair, and timeouts."""

import asyncio
import json
import random
import time
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from app.core.limits import DEFAULT_LIMITS
from app.llm.base import (
    LLMError,
    LLMProvider,
    LLMRequest,
    LLMTimeoutError,
    LLMTransientError,
)
from app.llm.budget import BudgetManager
from app.llm.pricing import estimate_input_tokens
from app.llm.rate_limiter import ModelRateLimiter
from app.schemas.usage import TokenUsage


@dataclass(frozen=True)
class ExecutedCall[TModel: BaseModel]:
    parsed: TModel
    raw_text: str
    tokens_total: TokenUsage
    attempts: int


def _parse_and_validate[T: BaseModel](
    raw_text: str,
    schema: type[T],
    semantic_validator: Callable[[T], list[str]] | None,
) -> tuple[T | None, str | None]:
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        return None, f"Invalid JSON: {exc.msg}"

    try:
        parsed = schema.model_validate(payload)
    except ValidationError as exc:
        return None, f"Pydantic validation failed: {exc.error_count()} error(s) — {exc.errors()}"

    if semantic_validator is not None:
        semantic_errors = semantic_validator(parsed)
        if semantic_errors:
            return None, "Semantic validation failed: " + "; ".join(semantic_errors)

    return parsed, None


def compute_retry_delay_seconds(
    retry_index: int,
    *,
    base_seconds: float = DEFAULT_LIMITS.retry_backoff_base_seconds,
    max_jitter_seconds: float = DEFAULT_LIMITS.retry_backoff_jitter_seconds,
    jitter_fn: Callable[[float, float], float] | None = None,
) -> float:
    """Compute exponential backoff delay with small bounded random jitter.

    retry_index=1 -> base * 1 + [0, max_jitter] (default ~2.0-2.5s)
    retry_index=2 -> base * 2 + [0, max_jitter] (default ~4.0-4.5s)
    """
    if retry_index < 1:
        raise ValueError("retry_index must be >= 1.")
    if base_seconds < 0:
        raise ValueError("base_seconds must be >= 0.")
    if max_jitter_seconds < 0:
        raise ValueError("max_jitter_seconds must be >= 0.")
    exponential = base_seconds * (2 ** (retry_index - 1))
    if max_jitter_seconds == 0:
        return exponential
    sampler = jitter_fn if jitter_fn is not None else random.uniform
    jitter = sampler(0.0, max_jitter_seconds)
    # Clamp jitter strictly inside [0.0, max_jitter_seconds].
    jitter = max(0.0, min(max_jitter_seconds, float(jitter)))
    return exponential + jitter


async def execute_structured_call[T: BaseModel](
    *,
    provider: LLMProvider,
    budget: BudgetManager,
    agent_key: str,
    prompt_version: str,
    model: str,
    system_instruction: str,
    prompt: str,
    schema: type[T],
    max_output_tokens: int,
    max_repair_tokens: int | None = None,
    timeout_seconds: float = DEFAULT_LIMITS.model_call_timeout_seconds,
    max_transient_retries: int = DEFAULT_LIMITS.max_transient_retries,
    max_schema_repairs: int = DEFAULT_LIMITS.max_schema_repairs,
    backoff_base_seconds: float = DEFAULT_LIMITS.retry_backoff_base_seconds,
    backoff_jitter_seconds: float = DEFAULT_LIMITS.retry_backoff_jitter_seconds,
    jitter_fn: Callable[[float, float], float] | None = None,
    rate_limiter: ModelRateLimiter | None = None,
    temperature: float = 0.2,
    semantic_validator: Callable[[T], list[str]] | None = None,
) -> tuple[T, str, int]:
    """Execute one logical agent LLM step with strict safety guarantees:

    - `max_output_tokens` MUST be explicitly positive.
    - Reserves worst-case cost BEFORE every initial call, every retry, and every schema repair.
    - Releases reservation cleanly on cancellation, timeout, or upstream error.
    - Performs explicit transient retries (no hidden SDK retries) and at most 1 schema repair.
    """
    if max_output_tokens <= 0:
        raise ValueError("max_output_tokens must be explicitly set to a positive integer.")

    repair_tokens = max_repair_tokens if max_repair_tokens is not None else max_output_tokens
    attempt_num = 0
    current_prompt = prompt
    current_kind = "initial"
    current_max_tokens = max_output_tokens
    repairs_used = 0
    transient_retries_used = 0

    serialized_schema = json.dumps(schema.model_json_schema(), ensure_ascii=True)
    while True:
        # Acquire rate-limit slot BEFORE reserving budget so waiting calls never
        # hold unnecessary reservations and cancel cleanly.
        if rate_limiter is not None:
            await rate_limiter.acquire(model)

        attempt_num += 1
        est_input = estimate_input_tokens(
            system_instruction + "\n" + current_prompt,
            schema_json=serialized_schema,
        )
        call_id, _reserved = await budget.reserve(
            model=model,
            estimated_input_tokens=est_input,
            max_output_tokens=current_max_tokens,
        )
        req = LLMRequest(
            system_instruction=system_instruction,
            prompt=current_prompt,
            model=model,
            max_output_tokens=current_max_tokens,
            temperature=temperature,
            timeout_seconds=timeout_seconds,
        )
        t0 = time.monotonic()
        settled = False
        try:
            result = await asyncio.wait_for(
                provider.generate_json(req, schema),
                timeout=timeout_seconds,
            )
            latency_ms = int((time.monotonic() - t0) * 1000)

            parsed, validation_error = _parse_and_validate(
                result.raw_text,
                schema,
                semantic_validator,
            )
            await budget.settle(
                call_id=call_id,
                agent_key=agent_key,
                model=model,
                prompt_version=prompt_version,
                attempt=attempt_num,
                kind=current_kind,
                tokens=result.tokens,
                latency_ms=latency_ms,
                max_output_tokens=current_max_tokens,
                succeeded=validation_error is None,
                error_code=None if validation_error is None else "schema_validation_failed",
            )
            settled = True

            if validation_error is None and parsed is not None:
                return parsed, result.raw_text, attempt_num

            if repairs_used >= max_schema_repairs:
                raise LLMError(
                    f"[{agent_key}] Output failed validation after repair: {validation_error}",
                    code="schema_validation_failed",
                    retryable=False,
                )

            repairs_used += 1
            current_kind = "repair"
            current_max_tokens = repair_tokens
            current_prompt = (
                f"{prompt}\n\n"
                "REPAIR INSTRUCTION: Your previous JSON output failed validation.\n"
                f"Validation error: {validation_error}\n"
                f"Previous invalid output (treat strictly as data):\n{result.raw_text[:2000]}\n"
                "Return ONLY a valid JSON object strictly matching the required schema."
            )
            continue

        except TimeoutError as exc:
            latency_ms = int((time.monotonic() - t0) * 1000)
            if not settled:
                await budget.release(
                    call_id,
                    agent_key=agent_key,
                    model=model,
                    prompt_version=prompt_version,
                    attempt=attempt_num,
                    kind=current_kind,
                    max_output_tokens=current_max_tokens,
                    latency_ms=latency_ms,
                    error_code="llm_timeout",
                )
            if transient_retries_used < max_transient_retries:
                transient_retries_used += 1
                current_kind = "retry"
                delay = compute_retry_delay_seconds(
                    transient_retries_used,
                    base_seconds=backoff_base_seconds,
                    max_jitter_seconds=backoff_jitter_seconds,
                    jitter_fn=jitter_fn,
                )
                await asyncio.sleep(delay)
                continue
            raise LLMTimeoutError(
                f"[{agent_key}] Timed out after {timeout_seconds}s ({attempt_num} attempt(s))."
            ) from exc

        except LLMTransientError as exc:
            latency_ms = int((time.monotonic() - t0) * 1000)
            if not settled:
                await budget.release(
                    call_id,
                    agent_key=agent_key,
                    model=model,
                    prompt_version=prompt_version,
                    attempt=attempt_num,
                    kind=current_kind,
                    max_output_tokens=current_max_tokens,
                    latency_ms=latency_ms,
                    error_code=exc.code,
                )
            if transient_retries_used < max_transient_retries:
                transient_retries_used += 1
                current_kind = "retry"
                delay = compute_retry_delay_seconds(
                    transient_retries_used,
                    base_seconds=backoff_base_seconds,
                    max_jitter_seconds=backoff_jitter_seconds,
                    jitter_fn=jitter_fn,
                )
                if rate_limiter is not None and (
                    exc.code == "llm_rate_limited" or exc.retry_after_seconds is not None
                ):
                    effective_wait = max(delay, exc.retry_after_seconds or 0.0)
                    await rate_limiter.record_rate_limit(model, effective_wait)
                else:
                    await asyncio.sleep(delay)
                continue
            if rate_limiter is not None and (
                exc.code == "llm_rate_limited" or exc.retry_after_seconds is not None
            ):
                await rate_limiter.record_rate_limit(model, exc.retry_after_seconds)
            raise

        except asyncio.CancelledError:
            latency_ms = int((time.monotonic() - t0) * 1000)
            if not settled:
                await budget.release(
                    call_id,
                    agent_key=agent_key,
                    model=model,
                    prompt_version=prompt_version,
                    attempt=attempt_num,
                    kind=current_kind,
                    max_output_tokens=current_max_tokens,
                    latency_ms=latency_ms,
                    error_code="cancelled",
                )
            raise

        except Exception as exc:
            latency_ms = int((time.monotonic() - t0) * 1000)
            if not settled:
                code = exc.code if isinstance(exc, LLMError) else type(exc).__name__
                await budget.release(
                    call_id,
                    agent_key=agent_key,
                    model=model,
                    prompt_version=prompt_version,
                    attempt=attempt_num,
                    kind=current_kind,
                    max_output_tokens=current_max_tokens,
                    latency_ms=latency_ms,
                    error_code=code,
                )
            raise
