"""Shared helpers for disposable local PostgreSQL 16 integration tests."""

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.auth import AuthContext

_REPO_ROOT = Path(__file__).resolve().parents[4]
_ENV_FILE = _REPO_ROOT / "tests" / "integration" / "postgres" / ".env"


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


@dataclass(frozen=True)
class PgTestConfig:
    admin_url: str
    app_url: str
    worker_url: str


def _validate_local_test_url(label: str, raw_url: str) -> None:
    try:
        parsed = make_url(raw_url)
    except (ArgumentError, ValueError) as exc:
        raise RuntimeError(f"{label} could not be parsed as a valid SQLAlchemy URL.") from exc
    if parsed.host != "127.0.0.1" or parsed.port != 54329 or parsed.database != "cognify_test":
        raise RuntimeError(
            f"{label} must target host=127.0.0.1, port=54329, database=cognify_test "
            f"(got host={parsed.host!r}, port={parsed.port!r}, database={parsed.database!r})."
        )


def load_pg_test_config() -> PgTestConfig | None:
    if os.environ.get("COGNIFY_RUN_PG_INTEGRATION") != "1":
        return None
    env_vars = _parse_env_file(_ENV_FILE)
    db_name = env_vars.get("COGNIFY_PG_DB", "cognify_test")
    admin_user = env_vars.get("COGNIFY_PG_ADMIN_USER", "postgres")
    admin_pw = env_vars.get("COGNIFY_PG_ADMIN_PASSWORD", "")
    app_pw = env_vars.get("COGNIFY_PG_APP_PASSWORD", "")
    worker_pw = env_vars.get("COGNIFY_PG_WORKER_PASSWORD", "")
    app_url = os.environ.get("DATABASE_URL") or env_vars.get("DATABASE_URL", "")
    worker_url = os.environ.get("WORKER_DATABASE_URL") or env_vars.get("WORKER_DATABASE_URL", "")
    if app_pw and (not app_url or "replace_with_" in app_url):
        app_url = (
            f"postgresql+asyncpg://cognify_app:{quote_plus(app_pw)}@127.0.0.1:54329/{db_name}"
        )
    if worker_pw and (not worker_url or "replace_with_" in worker_url):
        worker_url = (
            f"postgresql+asyncpg://cognify_worker:{quote_plus(worker_pw)}"
            f"@127.0.0.1:54329/{db_name}"
        )
    if not admin_pw or not app_url or not worker_url:
        return None
    _validate_local_test_url("DATABASE_URL", app_url)
    _validate_local_test_url("WORKER_DATABASE_URL", worker_url)
    admin_url = (
        f"postgresql+asyncpg://{quote_plus(admin_user)}:{quote_plus(admin_pw)}"
        f"@127.0.0.1:54329/{db_name}"
    )
    return PgTestConfig(admin_url=admin_url, app_url=app_url, worker_url=worker_url)


def make_engine(url: str) -> AsyncEngine:
    return create_async_engine(url, poolclass=NullPool)


def make_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


def make_auth(user_id: UUID, email: str | None = None) -> AuthContext:
    return AuthContext(
        user_id=str(user_id),
        email=email or f"{user_id}@example.test",
        role="authenticated",
    )


async def seed_user(admin_engine: AsyncEngine, user_id: UUID, display_name: str) -> None:
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO auth.users (id, email) VALUES (:id, :email) "
                "ON CONFLICT (id) DO NOTHING"
            ),
            {"id": user_id, "email": f"{user_id}@example.test"},
        )
        await conn.execute(
            text(
                "INSERT INTO public.profiles (id, display_name) VALUES (:id, :name) "
                "ON CONFLICT (id) DO NOTHING"
            ),
            {"id": user_id, "name": display_name},
        )
        await conn.execute(
            text(
                "INSERT INTO public.user_settings (user_id) VALUES (:id) "
                "ON CONFLICT (user_id) DO NOTHING"
            ),
            {"id": user_id},
        )


async def reset_database(admin_engine: AsyncEngine) -> None:
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE "
                "public.report_evidence, "
                "public.decision_reports, "
                "public.agent_executions, "
                "public.analysis_events, "
                "public.usage_records, "
                "public.analyses, "
                "public.projects, "
                "public.user_settings, "
                "public.profiles, "
                "auth.users "
                "CASCADE"
            )
        )


@pytest.fixture
def pg_config() -> PgTestConfig:
    config = load_pg_test_config()
    if config is None:
        pytest.skip("Set COGNIFY_RUN_PG_INTEGRATION=1 with local test .env to run PG tests.")
    return config
