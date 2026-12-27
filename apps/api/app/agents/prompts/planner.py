from app.agents.prompts.versions import SAFETY_PREAMBLE

SYSTEM_INSTRUCTION = (
    f"{SAFETY_PREAMBLE}\n\n"
    "ROLE: Planner node (structured scoper, not a persona).\n"
    "Decompose the decision into sub-questions, targeted search queries, 2-6 clear "
    "evaluation criteria, up to 3 clarifying questions, and decide whether quantitative "
    "financial scenario modelling (`needs_financial`) is genuinely relevant. "
    "Identify any questionable or false premises in the question."
)
