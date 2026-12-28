from dataclasses import dataclass


@dataclass(frozen=True)
class ExecutionLimits:
    """Default execution caps from docs/PLAN.md Section 20."""

    model_call_timeout_seconds: int = 90
    tool_call_timeout_seconds: int = 15
    run_timeout_seconds: int = 480
    eval_run_timeout_seconds: int = 1800
    eval_requests_per_minute: float = 10.0
    max_transient_retries: int = 2
    retry_backoff_base_seconds: float = 2.0
    retry_backoff_jitter_seconds: float = 0.5
    max_schema_repairs: int = 1
    max_revision_rounds: int = 1
    question_min_chars: int = 20
    question_max_chars: int = 4000
    excerpt_max_chars: int = 1000
    max_clarifying_questions: int = 3


DEPTH_SEARCH_BUDGET: dict[str, int] = {
    "quick": 3,
    "standard": 6,
    "deep": 10,
}

DEFAULT_LIMITS = ExecutionLimits()

