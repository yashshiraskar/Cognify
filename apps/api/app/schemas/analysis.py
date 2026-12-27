from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import AnalysisCategory, AnalysisDepth


class ClarifyingQuestion(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    text: str = Field(min_length=5, max_length=300)


class ClarifyingAnswer(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    text: str = Field(min_length=1, max_length=1000)


class AnalysisRequest(BaseModel):
    """Canonical decision input contract shared by baseline, graph, and evals."""

    question: str = Field(min_length=20, max_length=4000)
    category: AnalysisCategory
    depth: AnalysisDepth = "standard"
    context: str = Field(default="", max_length=2000)
    constraints: list[str] = Field(default_factory=list, max_length=10)
    clarifications: list[ClarifyingAnswer] = Field(default_factory=list, max_length=3)
    project_context: str = Field(default="", max_length=2000)
    enabled_agents: list[str] = Field(
        default_factory=lambda: [
            "planner",
            "research",
            "financial",
            "strategist",
            "devils_advocate",
            "judge",
            "verifier",
        ]
    )


class PlanOutput(BaseModel):
    """Structured output of the Planner node."""

    decision_summary: str = Field(min_length=10, max_length=500)
    sub_questions: list[str] = Field(min_length=1, max_length=6)
    search_queries: list[str] = Field(default_factory=list, max_length=10)
    evaluation_criteria: list[str] = Field(min_length=2, max_length=6)
    needs_financial: bool = False
    financial_focus: str = Field(default="", max_length=300)
    detected_premises: list[str] = Field(default_factory=list, max_length=6)
    clarifying_questions: list[ClarifyingQuestion] = Field(default_factory=list, max_length=3)
    scope_note: str = Field(default="", max_length=400)


ExecutionMode = Literal["normal", "evaluation"]
