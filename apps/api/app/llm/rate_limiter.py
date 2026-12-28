"""Shared async model-scoped request-rate limiter with RetryInfo cooldown support.

Guarantees:
- Enforces at most `requests_per_minute` requests per model across concurrent branches.
- Synchronizes all waiting/retrying callers behind a shared cooldown after HTTP 429.
- Parses Google's `RetryInfo.retryDelay` from structured error details or error messages.
- Releases no budget slots while waiting because callers acquire slots BEFORE reserving budget.
- Propagates `asyncio.CancelledError` cleanly when cancelled during wait.
"""

import asyncio
import re
import time
from collections.abc import Awaitable, Callable
from typing import Any

_DURATION_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*s\s*$", re.IGNORECASE)
_MSG_RETRY_RE = re.compile(
    r"(?:retry(?:Delay)?[\s\"':=]+|please retry in\s+)(\d+(?:\.\d+)?)\s*s\b",
    re.IGNORECASE,
)


def _parse_duration_token(value: Any) -> float | None:
    if isinstance(value, (int, float)) and value > 0:
        return float(value)
    if isinstance(value, str):
        match = _DURATION_RE.match(value)
        if match:
            seconds = float(match.group(1))
            return seconds if seconds > 0 else None
    return None


def _extract_retry_delay_from_details(details: Any) -> float | None:
    if not isinstance(details, list):
        return None
    for entry in details:
        if not isinstance(entry, dict):
            continue
        entry_type = str(entry.get("@type", ""))
        if "RetryInfo" in entry_type or "retryDelay" in entry:
            parsed = _parse_duration_token(entry.get("retryDelay"))
            if parsed is not None:
                return parsed
    return None


def parse_retry_delay_seconds(exc: Any) -> float | None:
    """Extract RetryInfo retryDelay (in seconds) from a Google APIError or message."""
    if exc is None:
        return None

    # 1. Direct `details` attribute (dict or list)
    details = getattr(exc, "details", None)
    if isinstance(details, dict):
        err_obj = details.get("error", details)
        if isinstance(err_obj, dict):
            found = _extract_retry_delay_from_details(err_obj.get("details"))
            if found is not None:
                return found
    elif isinstance(details, list):
        found = _extract_retry_delay_from_details(details)
        if found is not None:
            return found

    # 2. `response_json` attribute if exposed by SDK
    resp_json = getattr(exc, "response_json", None)
    if isinstance(resp_json, dict):
        err_obj = resp_json.get("error", resp_json)
        if isinstance(err_obj, dict):
            found = _extract_retry_delay_from_details(err_obj.get("details"))
            if found is not None:
                return found

    # 3. Fallback regex against message text
    message = str(getattr(exc, "message", "") or exc)
    match = _MSG_RETRY_RE.search(message)
    if match:
        seconds = float(match.group(1))
        return seconds if seconds > 0 else None
    return None


class ModelRateLimiter:
    """Concurrency-safe, model-scoped RPM limiter with shared 429 cooldown synchronization."""

    def __init__(
        self,
        *,
        requests_per_minute: float = 10.0,
        clock: Callable[[], float] | None = None,
        sleep_fn: Callable[[float], Awaitable[None]] | None = None,
    ) -> None:
        if requests_per_minute <= 0:
            raise ValueError("requests_per_minute must be positive.")
        self.requests_per_minute = float(requests_per_minute)
        self.min_interval_seconds = 60.0 / self.requests_per_minute
        self._clock: Callable[[], float] = clock or time.monotonic
        self._sleep: Callable[[float], Awaitable[None]] = sleep_fn or asyncio.sleep
        self._lock = asyncio.Lock()
        self._next_allowed: dict[str, float] = {}
        self._cooldown_until: dict[str, float] = {}
        self._acquired_count: int = 0
        self._cooldown_events: int = 0

    @property
    def acquired_count(self) -> int:
        return self._acquired_count

    @property
    def cooldown_events(self) -> int:
        return self._cooldown_events

    async def acquire(self, model: str) -> float:
        """Wait until a request slot for `model` is permitted and claim it atomically.

        Returns total seconds waited before acquiring the slot.
        Raises `asyncio.CancelledError` promptly if cancelled while waiting.
        """
        total_waited = 0.0
        while True:
            async with self._lock:
                now = self._clock()
                next_ok = max(
                    self._next_allowed.get(model, 0.0),
                    self._cooldown_until.get(model, 0.0),
                )
                if now >= next_ok:
                    self._next_allowed[model] = now + self.min_interval_seconds
                    self._acquired_count += 1
                    return total_waited
                wait_seconds = next_ok - now

            # Sleep outside the lock so concurrent waiters stay cancellable and
            # re-check any newly recorded 429 cooldown before proceeding.
            await self._sleep(wait_seconds)
            total_waited += wait_seconds

    async def record_rate_limit(
        self,
        model: str,
        retry_after_seconds: float | None = None,
    ) -> float:
        """Push the shared cooldown forward for `model` after an HTTP 429 response.

        Returns the effective cooldown duration applied from now.
        """
        effective = (
            float(retry_after_seconds)
            if retry_after_seconds is not None and retry_after_seconds > 0
            else self.min_interval_seconds
        )
        async with self._lock:
            now = self._clock()
            target = now + effective
            current = self._cooldown_until.get(model, 0.0)
            if target > current:
                self._cooldown_until[model] = target
            self._cooldown_events += 1
            return max(0.0, self._cooldown_until[model] - now)
