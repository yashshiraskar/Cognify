import pytest

from app.agents.catalog import AGENT_CATALOG
from app.core.config import Settings
from app.core.limits import DEFAULT_LIMITS, DEPTH_SEARCH_BUDGET
from app.db.session import validate_database_role_separation


def test_settings_defaults_and_cors_parsing() -> None:
    settings = Settings(
        _env_file=None,
        allowed_origins="http://localhost:3000, https://cognify.example",
    )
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


def test_role_separation_guard_rejects_same_identity_in_production() -> None:
    same_url = "postgresql+asyncpg://cognify_app:placeholder@db.example.com:5432/postgres"
    settings = Settings(
        _env_file=None,
        environment="production",
        database_url=same_url,
        worker_database_url=same_url,
    )
    with pytest.raises(RuntimeError, match="distinct database identities") as exc_info:
        validate_database_role_separation(settings)
    assert "placeholder" not in str(exc_info.value)


def test_role_separation_guard_accepts_distinct_identities_in_production() -> None:
    settings = Settings(
        _env_file=None,
        environment="production",
        database_url="postgresql+asyncpg://cognify_app:pw1@db.example.com:5432/postgres",
        worker_database_url="postgresql+asyncpg://cognify_worker:pw2@db.example.com:5432/postgres",
    )
    validate_database_role_separation(settings)


def test_role_separation_guard_allows_same_identity_in_local_and_test() -> None:
    same_url = "postgresql+asyncpg://postgres:pw@127.0.0.1:54329/cognify_test"
    for env in ("local", "test"):
        settings = Settings(
            _env_file=None,
            environment=env,
            database_url=same_url,
            worker_database_url=same_url,
        )
        validate_database_role_separation(settings)


def test_role_separation_guard_ignores_missing_or_blank_urls() -> None:
    for req_url, worker_url in (("", ""), ("   ", "postgresql+asyncpg://w:pw@h:5432/d")):
        settings = Settings(
            _env_file=None,
            environment="production",
            database_url=req_url,
            worker_database_url=worker_url,
        )
        validate_database_role_separation(settings)

