from app.agents.catalog import AGENT_CATALOG
from app.core.config import Settings
from app.core.limits import DEFAULT_LIMITS, DEPTH_SEARCH_BUDGET


def test_settings_defaults_and_cors_parsing() -> None:
    settings = Settings(allowed_origins="http://localhost:3000, https://cognify.example")
    assert settings.environment == "local"
    assert settings.cors_origins == ["http://localhost:3000", "https://cognify.example"]
    assert settings.run_cost_cap_usd == 0.50
    assert settings.database_configured is False


def test_depth_search_budgets_match_plan() -> None:
    assert DEPTH_SEARCH_BUDGET == {"quick": 3, "standard": 6, "deep": 10}
    assert DEFAULT_LIMITS.max_revision_rounds == 1
    assert DEFAULT_LIMITS.max_clarifying_questions == 3


def test_required_agents_locked_in_standard_and_deep() -> None:
    by_key = {agent.key: agent for agent in AGENT_CATALOG}
    assert by_key["devils_advocate"].required_in_standard_deep is True
    assert by_key["judge"].required_in_standard_deep is True
    assert by_key["verifier"].code_only is True

