"""Versioned catalogue of Cognify's fixed pipeline agents.

Agent definitions live in versioned code rather than a database table
(per docs/PLAN.md Section 1 & Section 18).
"""

from app.schemas.common import AgentCatalogItem

AGENT_CATALOG: list[AgentCatalogItem] = [
    AgentCatalogItem(
        key="planner",
        name="Planner",
        description="Scopes sub-questions, applicable agents, and up to three clarifications.",
        tools=[],
        required_in_quick=True,
        required_in_standard_deep=True,
    ),
    AgentCatalogItem(
        key="research",
        name="Research",
        description="Gathers shared public evidence excerpts with stable source IDs.",
        tools=["search", "page_fetch"],
        required_in_quick=True,
        required_in_standard_deep=True,
    ),
    AgentCatalogItem(
        key="financial",
        name="Financial Analyst",
        description="Proposes cost/return inputs and scenarios; Python executes the arithmetic.",
        tools=["calculator"],
        required_in_quick=False,
        required_in_standard_deep=False,
    ),
    AgentCatalogItem(
        key="strategist",
        name="Strategist",
        description="Frames options, explicit trade-offs, and second-order effects.",
        tools=[],
        required_in_quick=True,
        required_in_standard_deep=True,
    ),
    AgentCatalogItem(
        key="devils_advocate",
        name="Devil's Advocate",
        description="Raises claim-linked objections with explicit severity levels.",
        tools=[],
        required_in_quick=False,
        required_in_standard_deep=True,
    ),
    AgentCatalogItem(
        key="judge",
        name="Judge",
        description="Rules on objections by evidence and synthesizes options and recommendation.",
        tools=[],
        required_in_quick=True,
        required_in_standard_deep=True,
    ),
    AgentCatalogItem(
        key="verifier",
        name="Code Verifier",
        description="Rejects unknown citations and computes rule-based confidence.",
        tools=[],
        required_in_quick=True,
        required_in_standard_deep=True,
        code_only=True,
    ),
]

