import asyncio
from uuid import UUID

import httpx
from conftest import (
    PgTestConfig,
    make_auth,
    make_engine,
    make_session_factory,
    reset_database,
    seed_user,
)
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from app.api.v1.analyses import get_analysis_session, get_analysis_session_factory
from app.core.auth import AuthContext, get_current_user
from app.core.config import Settings, get_settings
from app.db.rls import scoped_request_session
from app.main import create_app

USER_A = UUID("aaaa1111-1111-1111-1111-111111111111")
USER_B = UUID("bbbb2222-2222-2222-2222-222222222222")
USER_MISSING = UUID("cccc3333-3333-3333-3333-333333333333")
QUICK_AGENTS = ["planner", "research", "strategist", "judge", "verifier"]
ALL_AGENTS = [
    "planner",
    "research",
    "financial",
    "strategist",
    "devils_advocate",
    "judge",
    "verifier",
]


def _make_settings() -> Settings:
    return Settings(_env_file=None, supabase_url="https://example.supabase.co")


def _make_app(app_sf, active_user: dict[str, AuthContext]):
    app = create_app()
    settings = _make_settings()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_current_user] = lambda: active_user["auth"]

    async def _override_session():
        async with scoped_request_session(app_sf, active_user["auth"]) as session:
            yield session

    app.dependency_overrides[get_analysis_session] = _override_session
    app.dependency_overrides[get_analysis_session_factory] = lambda: app_sf
    return app


def test_settings_requires_authentication(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        app = create_app()
        settings = _make_settings()
        app.dependency_overrides[get_settings] = lambda: settings
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            get_resp = await client.get("/v1/settings")
            patch_resp = await client.patch("/v1/settings", json={"display_name": "Nope"})
        assert get_resp.status_code == 401
        assert patch_resp.status_code == 401

    asyncio.run(_run())


def test_settings_get_and_patch_lifecycle(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A, email="user-a@example.com")
        app = _make_app(app_sf, {"auth": auth_a})
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "User A Initial")

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                fetched = await client.get("/v1/settings")
                assert fetched.status_code == 200
                body = fetched.json()
                assert body["user_id"] == str(USER_A)
                assert body["email"] == "user-a@example.com"
                assert body["display_name"] == str(USER_A)
                assert body["default_depth"] == "standard"
                assert body["default_agents"] == ALL_AGENTS
                assert body["daily_limit"] == 10

                patched_profile = await client.patch(
                    "/v1/settings",
                    json={"display_name": "  User A Updated  "},
                )
                assert patched_profile.status_code == 200
                assert patched_profile.json()["display_name"] == "User A Updated"
                assert patched_profile.json()["default_depth"] == "standard"

                patched_quick = await client.patch(
                    "/v1/settings",
                    json={
                        "default_depth": "quick",
                        "default_agents": list(reversed(QUICK_AGENTS)),
                    },
                )
                assert patched_quick.status_code == 200
                quick_body = patched_quick.json()
                assert quick_body["default_depth"] == "quick"
                assert quick_body["default_agents"] == QUICK_AGENTS

                patched_both = await client.patch(
                    "/v1/settings",
                    json={
                        "display_name": "User A Final",
                        "default_depth": "deep",
                        "default_agents": ALL_AGENTS,
                    },
                )
                assert patched_both.status_code == 200
                final_body = patched_both.json()
                assert final_body["display_name"] == "User A Final"
                assert final_body["default_depth"] == "deep"
                assert final_body["default_agents"] == ALL_AGENTS
                assert final_body["daily_limit"] == 10

                persisted = await client.get("/v1/settings")
                assert persisted.status_code == 200
                assert persisted.json()["display_name"] == "User A Final"
                assert persisted.json()["default_depth"] == "deep"
                assert persisted.json()["default_agents"] == ALL_AGENTS
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_settings_rejects_invalid_merged_depth_and_server_owned_fields(
    pg_config: PgTestConfig,
) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A, email="user-a@example.com")
        app = _make_app(app_sf, {"auth": auth_a})
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "User A")

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                ok_quick = await client.patch(
                    "/v1/settings",
                    json={"default_depth": "quick", "default_agents": QUICK_AGENTS},
                )
                assert ok_quick.status_code == 200

                bad_depth_only = await client.patch(
                    "/v1/settings",
                    json={"default_depth": "standard"},
                )
                assert bad_depth_only.status_code == 422
                assert bad_depth_only.json()["code"] == "validation_error"

                bad_agents = await client.patch(
                    "/v1/settings",
                    json={"default_agents": [*QUICK_AGENTS, "bogus"]},
                )
                assert bad_agents.status_code == 422

                bad_daily_limit = await client.patch(
                    "/v1/settings",
                    json={"daily_limit": 999},
                )
                assert bad_daily_limit.status_code == 422

                bad_empty = await client.patch("/v1/settings", json={})
                assert bad_empty.status_code == 422

                after = await client.get("/v1/settings")
                assert after.status_code == 200
                assert after.json()["default_depth"] == "quick"
                assert after.json()["default_agents"] == QUICK_AGENTS
                assert after.json()["daily_limit"] == 10
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_settings_rls_isolation_missing_row_and_column_grants(
    pg_config: PgTestConfig,
) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A, email="user-a@example.com")
        auth_b = make_auth(USER_B, email="user-b@example.com")
        auth_missing = make_auth(USER_MISSING, email="missing@example.com")
        active_user = {"auth": auth_a}
        app = _make_app(app_sf, active_user)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "User A")
            await seed_user(admin_engine, USER_B, "User B")

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                update_a = await client.patch(
                    "/v1/settings",
                    json={"display_name": "Alice Only", "default_depth": "quick"},
                )
                assert update_a.status_code == 200

                active_user["auth"] = auth_b
                get_b = await client.get("/v1/settings")
                assert get_b.status_code == 200
                assert get_b.json()["user_id"] == str(USER_B)
                assert get_b.json()["display_name"] == str(USER_B)
                assert get_b.json()["default_depth"] == "standard"

                active_user["auth"] = auth_missing
                get_missing = await client.get("/v1/settings")
                assert get_missing.status_code == 404
                assert get_missing.json()["code"] == "settings_not_found"

            try:
                async with scoped_request_session(app_sf, auth_a) as session:
                    await session.execute(
                        text(
                            "update public.user_settings "
                            "set daily_limit = 999 where user_id = :id"
                        ),
                        {"id": USER_A},
                    )
                raise AssertionError("Expected permission denied updating daily_limit")
            except ProgrammingError as exc:
                assert "permission denied" in str(exc).lower()

            async with scoped_request_session(app_sf, auth_a) as session:
                result = await session.execute(
                    text(
                        "update public.user_settings "
                        "set default_depth = 'deep' where user_id = :id"
                    ),
                    {"id": USER_B},
                )
                assert result.rowcount == 0
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())
