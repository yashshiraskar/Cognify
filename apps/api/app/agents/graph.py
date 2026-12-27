"""Fixed LangGraph execution pipeline with conditional routing and bounded revision.

Topology:
Planner -> Research -> [Financial (if relevant) | Strategist] (parallel)
        -> Devil's Advocate (skipped in Quick mode)
        -> [Revise Once if high objection AND revision_count == 0 AND budget allows]
        -> Judge -> Verifier (code-only) -> Final Report
"""

from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.agents.nodes._helpers import AgentRuntime
from app.agents.nodes.devils_advocate import run_devils_advocate
from app.agents.nodes.financial import run_financial
from app.agents.nodes.judge import run_judge
from app.agents.nodes.planner import run_planner
from app.agents.nodes.research import run_research
from app.agents.nodes.revision import run_revision
from app.agents.nodes.strategist import run_strategist
from app.agents.nodes.verifier import run_verifier
from app.agents.state import DecisionState
from app.core.limits import DEFAULT_LIMITS


def _should_run_financial(state: DecisionState) -> bool:
    request = state["request"]
    if request.depth == "quick":
        return False
    if "financial" not in request.enabled_agents:
        return False
    return bool(state["plan"].needs_financial)


def _route_after_research(state: DecisionState) -> list[str]:
    targets = ["strategist"]
    if _should_run_financial(state):
        targets.append("financial")
    return targets


def _route_after_analysis(state: DecisionState) -> Literal["devils_advocate", "judge"]:
    if state["request"].depth == "quick":
        return "judge"
    return "devils_advocate"


def _route_after_devils_advocate(state: DecisionState) -> Literal["revision", "judge"]:
    if state["request"].depth == "quick":
        return "judge"
    if state.get("revision_count", 0) >= DEFAULT_LIMITS.max_revision_rounds:
        return "judge"
    da = state.get("devils_advocate")
    if da is None:
        return "judge"
    has_high = any(obj.severity == "high" and obj.status != "addressed" for obj in da.objections)
    if has_high:
        return "revision"
    return "judge"


def build_decision_graph(runtime: AgentRuntime):
    """Compile the fixed Cognify LangGraph DAG bound to the provided runtime."""
    graph = StateGraph(DecisionState)

    async def planner_node(state: DecisionState) -> dict:
        return await run_planner(state, runtime)

    async def research_node(state: DecisionState) -> dict:
        return await run_research(state, runtime)

    async def financial_node(state: DecisionState) -> dict:
        return await run_financial(state, runtime)

    async def strategist_node(state: DecisionState) -> dict:
        return await run_strategist(state, runtime)

    async def join_analysis_node(state: DecisionState) -> dict:
        return {}

    async def devils_advocate_node(state: DecisionState) -> dict:
        return await run_devils_advocate(state, runtime)

    async def revision_node(state: DecisionState) -> dict:
        return await run_revision(state, runtime)

    async def judge_node(state: DecisionState) -> dict:
        return await run_judge(state, runtime)

    async def verifier_node(state: DecisionState) -> dict:
        return await run_verifier(state)

    graph.add_node("planner", planner_node)
    graph.add_node("research", research_node)
    graph.add_node("financial", financial_node)
    graph.add_node("strategist", strategist_node)
    graph.add_node("join_analysis", join_analysis_node)
    graph.add_node("devils_advocate", devils_advocate_node)
    graph.add_node("revision", revision_node)
    graph.add_node("judge", judge_node)
    graph.add_node("verifier", verifier_node)

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "research")

    graph.add_conditional_edges(
        "research",
        _route_after_research,
        ["strategist", "financial"],
    )
    graph.add_edge("strategist", "join_analysis")
    graph.add_edge("financial", "join_analysis")

    graph.add_conditional_edges(
        "join_analysis",
        _route_after_analysis,
        {"devils_advocate": "devils_advocate", "judge": "judge"},
    )
    graph.add_conditional_edges(
        "devils_advocate",
        _route_after_devils_advocate,
        {"revision": "revision", "judge": "judge"},
    )
    graph.add_edge("revision", "judge")
    graph.add_edge("judge", "verifier")
    graph.add_edge("verifier", END)

    return graph.compile()
