"""Concurrency-safe, atomic budget reservation manager.

Guarantees:
- Worst-case cost is reserved before every initial call, parallel branch, retry, and schema repair.
- Unused reservations are released and reconciled when actual token usage is known.
- Cancelled or failed calls release their reservation cleanly without corrupting totals.
- No call is allowed to exceed `cap_usd`.
"""

import asyncio
from datetime import date, datetime
from uuid import uuid4

from app.llm.pricing import compute_cost_usd, estimate_worst_case_cost_usd
from app.schemas.usage import BudgetSummary, ModelCallUsage, TokenUsage


class BudgetExhaustedError(RuntimeError):
    """Raised when a model call cannot reserve its worst-case cost under the run cap."""


class BudgetManager:
    def __init__(self, cap_usd: float = 0.50, *, as_of: date | datetime | None = None) -> None:
        if cap_usd <= 0:
            raise ValueError("cap_usd must be positive.")
        self.cap_usd = round(cap_usd, 8)
        self._as_of = as_of
        self._lock = asyncio.Lock()
        self._active_reservations: dict[str, float] = {}
        self._spent_usd: float = 0.0
        self._records: list[ModelCallUsage] = []
        self._exhausted: bool = False

    async def reserve(
        self,
        *,
        model: str,
        estimated_input_tokens: int,
        max_output_tokens: int,
        call_id: str | None = None,
    ) -> tuple[str, float]:
        """Atomically reserve worst-case cost for one model call."""
        cid = call_id or f"call_{uuid4().hex[:12]}"
        est = estimate_worst_case_cost_usd(
            model,
            estimated_input_tokens,
            max_output_tokens,
            as_of=self._as_of,
        )
        async with self._lock:
            reserved_total = sum(self._active_reservations.values())
            if self._spent_usd + reserved_total + est > self.cap_usd + 1e-12:
                self._exhausted = True
                raise BudgetExhaustedError(
                    f"Cannot reserve ${est:.6f} for '{model}': spent=${self._spent_usd:.6f}, "
                    f"active_reserved=${reserved_total:.6f}, cap=${self.cap_usd:.6f}."
                )
            self._active_reservations[cid] = est
            return cid, est

    async def settle(
        self,
        *,
        call_id: str,
        agent_key: str,
        model: str,
        prompt_version: str,
        attempt: int,
        kind: str,
        tokens: TokenUsage,
        latency_ms: int,
        max_output_tokens: int,
        succeeded: bool = True,
        error_code: str | None = None,
    ) -> ModelCallUsage:
        """Release reservation and record reconciled actual cost atomically."""
        actual = compute_cost_usd(model, tokens, as_of=self._as_of)
        async with self._lock:
            reserved = self._active_reservations.pop(call_id, 0.0)
            self._spent_usd = round(self._spent_usd + actual, 8)
            if self._spent_usd > self.cap_usd + 1e-12:
                self._exhausted = True
            record = ModelCallUsage(
                call_id=call_id,
                agent_key=agent_key,
                model=model,
                prompt_version=prompt_version,
                attempt=attempt,
                kind=kind,
                tokens=tokens,
                reserved_usd=round(reserved, 8),
                actual_cost_usd=actual,
                cumulative_spent_usd=self._spent_usd,
                latency_ms=latency_ms,
                max_output_tokens=max_output_tokens,
                succeeded=succeeded,
                error_code=error_code,
            )
            self._records.append(record)
            return record

    async def release(
        self,
        call_id: str,
        *,
        agent_key: str = "",
        model: str = "",
        prompt_version: str = "",
        attempt: int = 1,
        kind: str = "initial",
        max_output_tokens: int = 0,
        latency_ms: int = 0,
        error_code: str | None = None,
    ) -> float:
        """Release an active reservation without charging when a call never returned usage."""
        async with self._lock:
            released = self._active_reservations.pop(call_id, 0.0)
            if agent_key:
                self._records.append(
                    ModelCallUsage(
                        call_id=call_id,
                        agent_key=agent_key,
                        model=model,
                        prompt_version=prompt_version,
                        attempt=attempt,
                        kind=kind,
                        tokens=TokenUsage(),
                        reserved_usd=round(released, 8),
                        actual_cost_usd=0.0,
                        cumulative_spent_usd=self._spent_usd,
                        latency_ms=latency_ms,
                        max_output_tokens=max(1, max_output_tokens),
                        succeeded=False,
                        error_code=error_code,
                    )
                )
            return released

    def restore_records(self, prior_records: list[ModelCallUsage]) -> None:
        """Restore settled usage records from previously completed cases during safe resume.

        Ensures resumed runs continue deducting against the original global cap instead of
        resetting spend to zero.
        """
        self._records = list(prior_records)
        self._spent_usd = round(sum(r.actual_cost_usd for r in self._records), 8)
        self._active_reservations.clear()
        self._exhausted = self._spent_usd > self.cap_usd + 1e-12

    def records_since(self, offset: int) -> list[ModelCallUsage]:
        return list(self._records[offset:])

    async def can_afford(
        self,
        *,
        model: str,
        estimated_input_tokens: int,
        max_output_tokens: int,
    ) -> bool:
        est = estimate_worst_case_cost_usd(
            model,
            estimated_input_tokens,
            max_output_tokens,
            as_of=self._as_of,
        )
        async with self._lock:
            reserved_total = sum(self._active_reservations.values())
            return self._spent_usd + reserved_total + est <= self.cap_usd + 1e-12

    async def summary(self) -> BudgetSummary:
        async with self._lock:
            active = round(sum(self._active_reservations.values()), 8)
            spent = round(self._spent_usd, 8)
            remaining = round(max(0.0, self.cap_usd - spent - active), 8)
            overrun = round(max(0.0, spent - self.cap_usd), 8)
            return BudgetSummary(
                cap_usd=self.cap_usd,
                spent_usd=spent,
                active_reserved_usd=active,
                remaining_usd=remaining,
                overrun_usd=overrun,
                call_count=len(self._records),
                total_input_tokens=sum(r.tokens.input_tokens for r in self._records),
                total_output_tokens=sum(r.tokens.output_tokens for r in self._records),
                total_thinking_tokens=sum(r.tokens.thinking_tokens for r in self._records),
                exhausted=self._exhausted,
            )

    @property
    def records(self) -> list[ModelCallUsage]:
        return list(self._records)
