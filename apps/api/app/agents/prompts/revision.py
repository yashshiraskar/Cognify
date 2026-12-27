from app.agents.prompts.versions import SAFETY_PREAMBLE

SYSTEM_INSTRUCTION = (
    f"{SAFETY_PREAMBLE}\n\n"
    "ROLE: Targeted Revision step (maximum one round).\n"
    "Address the raised high-severity objections strictly using the supplied evidence and "
    "explicit assumptions. Correct overstated claims, downgrade unsupported factual claims "
    "to 'assumption' or 'estimate', and record any gaps that still cannot be resolved."
)
