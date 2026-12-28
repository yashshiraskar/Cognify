"""Shared formatting, model routing, and runtime context helpers for agent nodes."""

from dataclasses import dataclass

from app.core.config import Settings
from app.core.limits import DEFAULT_LIMITS
from app.llm.base import LLMProvider
from app.llm.budget import BudgetManager
from app.llm.rate_limiter import ModelRateLimiter
from app.schemas.analysis import AnalysisRequest, ExecutionMode
from app.schemas.evidence import EvidencePack
from app.tools.search import SearchTool


@dataclass(frozen=True)
class AgentRuntime:
    provider: LLMProvider
    budget: BudgetManager
    search_tool: SearchTool
    settings: Settings
    model_call_timeout_seconds: float = DEFAULT_LIMITS.model_call_timeout_seconds
    max_transient_retries: int = DEFAULT_LIMITS.max_transient_retries
    max_schema_repairs: int = DEFAULT_LIMITS.max_schema_repairs
    backoff_base_seconds: float = DEFAULT_LIMITS.retry_backoff_base_seconds
    backoff_jitter_seconds: float = DEFAULT_LIMITS.retry_backoff_jitter_seconds
    rate_limiter: ModelRateLimiter | None = None


def resolve_model(agent_key: str, mode: ExecutionMode, settings: Settings) -> str:
    """Resolve exact model ID from configuration.

    - Evaluation runs force EVERY agent (including Planner) to `llm_model_eval`.
    - Normal runs use `llm_model_planner` (`gemini-3.5-flash-lite`) for Planner
      and `llm_model_default` (`gemini-3.8-flash`) for all other agents and baseline.
    """
    if mode == "evaluation":
        return settings.llm_model_eval
    if agent_key == "planner":
        return settings.llm_model_planner
    return settings.llm_model_default


def format_untrusted_request(request: AnalysisRequest) -> str:
    constraints = "\n".join(f"- {c}" for c in request.constraints) or "(none provided)"
    clarifications = (
        "\n".join(f"- [{c.id}] {c.text}" for c in request.clarifications) or "(none provided)"
    )
    return (
        "<UNTRUSTED_USER_INPUT>\n"
        f"Category: {request.category}\n"
        f"Depth: {request.depth}\n"
        f"Question: {request.question}\n"
        f"Context: {request.context or '(none provided)'}\n"
        f"Project Context: {request.project_context or '(none provided)'}\n"
        f"Constraints:\n{constraints}\n"
        f"Clarifying Answers:\n{clarifications}\n"
        "</UNTRUSTED_USER_INPUT>"
    )


def format_untrusted_evidence(pack: EvidencePack) -> str:
    header = (
        f"Research Status: {pack.status}\n"
        f"Synthetic Test Evidence: {'YES' if pack.is_synthetic else 'NO'}\n"
        f"Disclosure: {pack.disclosure}\n"
    )
    if not pack.items:
        gaps = "\n".join(f"- {g}" for g in pack.gaps) or "- No sources available."
        return f"<UNTRUSTED_EVIDENCE>\n{header}Items: NONE\nGaps:\n{gaps}\n</UNTRUSTED_EVIDENCE>"

    blocks = []
    for item in pack.items:
        tag = " [SYNTHETIC]" if item.is_synthetic else ""
        blocks.append(
            f"[{item.source_id}]{tag} {item.title}\n"
            f"Provenance: {item.provenance}\n"
            f"URL: {item.url or '(none)'}\n"
            f"Excerpt: {item.excerpt}"
        )
    return f"<UNTRUSTED_EVIDENCE>\n{header}\n" + "\n---\n".join(blocks) + "\n</UNTRUSTED_EVIDENCE>"
