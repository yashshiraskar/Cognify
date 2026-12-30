"""Real PostgreSQL 16 integration tests for authenticated /v1/projects CRUD API."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from conftest import (
    PgTestConfig,
    make_auth,
    make_engine,
    make_session_factory,
    reset_database,
    seed_user,
)
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.api.v1.analyses import get_analysis_session, get_analysis_session_factory
from app.core.auth import AuthContext, get_current_user
from app.core.config import Settings, get_settings
from app.db.repositories.analyses import AnalysisRepository
from app.db.rls import scoped_request_session
from app.main import create_app

USER_A = UUID("77777777-1111-1111-1111-111111111111")
USER_B = UUID("88888888-2222-2222-2222-222222222222")
QUESTION_TEXT = "Should we group related strategic evaluations inside dedicated projects?"
DEFAULT_AGENTS = ["planner", "research", "strategist", "judge", "verifier"]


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


def test_projects_crud_lifecycle_and_explicit_null_clear(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A)
        app = _make_app(app_sf, {"auth": auth_a})
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                created = await client.post(
                    "/v1/projects",
                    json={"name": "  EU Expansion  ", "context_summary": "Initial context"},
                )
                assert created.status_code == 201
                body = created.json()
                project_id = body["id"]
                assert body["name"] == "EU Expansion"
                assert body["context_summary"] == "Initial context"
                assert "user_id" not in body

                listed = await client.get("/v1/projects")
                assert listed.status_code == 200
                assert [item["id"] for item in listed.json()["items"]] == [project_id]

                fetched = await client.get(f"/v1/projects/{project_id}")
                assert fetched.status_code == 200
                assert fetched.json()["name"] == "EU Expansion"

                updated = await client.patch(
                    f"/v1/projects/{project_id}",
                    json={"name": "EU Launch 2027", "context_summary": None},
                )
                assert updated.status_code == 200
                updated_body = updated.json()
                assert updated_body["name"] == "EU Launch 2027"
                assert updated_body["context_summary"] is None

                deleted = await client.delete(f"/v1/projects/{project_id}")
                assert deleted.status_code == 204
                assert deleted.content == b""

                missing = await client.get(f"/v1/projects/{project_id}")
                assert missing.status_code == 404
                assert missing.json()["code"] == "project_not_found"
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_projects_two_user_isolation_and_auth_required(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A)
        auth_b = make_auth(USER_B)
        active_user = {"auth": auth_a}
        app = _make_app(app_sf, active_user)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")
            await seed_user(admin_engine, USER_B, "Synthetic User B")

            pub_app = create_app()
            pub_app.dependency_overrides[get_settings] = _make_settings
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=pub_app), base_url="http://test"
            ) as pub_client:
                pid = uuid4()
                assert (await pub_client.get("/v1/projects")).status_code == 401
                assert (
                    await pub_client.post("/v1/projects", json={"name": "X"})
                ).status_code == 401
                assert (await pub_client.get(f"/v1/projects/{pid}")).status_code == 401
                assert (
                    await pub_client.patch(f"/v1/projects/{pid}", json={"name": "Y"})
                ).status_code == 401
                assert (await pub_client.delete(f"/v1/projects/{pid}")).status_code == 401

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                created = await client.post("/v1/projects", json={"name": "User A Private"})
                assert created.status_code == 201
                project_id = created.json()["id"]

                active_user["auth"] = auth_b
                assert (await client.get("/v1/projects")).json()["items"] == []
                foreign_get = await client.get(f"/v1/projects/{project_id}")
                missing_get = await client.get(f"/v1/projects/{uuid4()}")
                assert foreign_get.status_code == 404
                assert missing_get.status_code == 404
                assert foreign_get.json()["code"] == missing_get.json()["code"] == (
                    "project_not_found"
                )
                assert (
                    await client.patch(f"/v1/projects/{project_id}", json={"name": "Tampered"})
                ).status_code == 404
                assert (await client.delete(f"/v1/projects/{project_id}")).status_code == 404
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_projects_validation_errors(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        app = _make_app(app_sf, {"auth": make_auth(USER_A)})
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                assert (await client.post("/v1/projects", json={"name": "   "})).status_code == 422
                assert (
                    await client.post("/v1/projects", json={"name": "a" * 101})
                ).status_code == 422
                assert (
                    await client.post(
                        "/v1/projects",
                        json={"name": "Valid", "context_summary": "x" * 2001},
                    )
                ).status_code == 422

                created = await client.post("/v1/projects", json={"name": "Valid"})
                pid = created.json()["id"]
                assert (await client.patch(f"/v1/projects/{pid}", json={})).status_code == 422
                assert (
                    await client.patch(f"/v1/projects/{pid}", json={"name": "   "})
                ).status_code == 422
                assert (
                    await client.patch(f"/v1/projects/{pid}", json={"name": None})
                ).status_code == 422
                assert (await client.get("/v1/projects?limit=101")).status_code == 422
                assert (await client.get("/v1/projects?offset=-1")).status_code == 422
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_projects_fk_ownership_delete_set_null_and_pagination(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A)
        auth_b = make_auth(USER_B)
        app = _make_app(app_sf, {"auth": auth_a})
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")
            await seed_user(admin_engine, USER_B, "Synthetic User B")

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                p1 = UUID((await client.post("/v1/projects", json={"name": "Older"})).json()["id"])
                p2 = UUID((await client.post("/v1/projects", json={"name": "Newer"})).json()["id"])

                older_ts = datetime.now(UTC) - timedelta(hours=1)
                async with admin_engine.begin() as conn:
                    await conn.execute(
                        text("UPDATE public.projects SET created_at = :ts WHERE id = :id"),
                        {"ts": older_ts, "id": p1},
                    )

                page = (await client.get("/v1/projects?limit=1&offset=0")).json()
                assert [item["id"] for item in page["items"]] == [str(p2)]
                page2 = (await client.get("/v1/projects?limit=1&offset=1")).json()
                assert [item["id"] for item in page2["items"]] == [str(p1)]

                with pytest.raises(IntegrityError):
                    async with scoped_request_session(app_sf, auth_b) as session:
                        await AnalysisRepository(session).create_draft(
                            USER_B,
                            title="Cross User FK",
                            question=QUESTION_TEXT,
                            category="business",
                            depth="quick",
                            agents=DEFAULT_AGENTS,
                            project_id=p1,
                        )

                async with scoped_request_session(app_sf, auth_a) as session:
                    linked = await AnalysisRepository(session).create_draft(
                        USER_A,
                        title="Linked Analysis",
                        question=QUESTION_TEXT,
                        category="business",
                        depth="quick",
                        agents=DEFAULT_AGENTS,
                        project_id=p1,
                    )
                    linked_id = linked.id

                assert (await client.delete(f"/v1/projects/{p1}")).status_code == 204

                async with scoped_request_session(app_sf, auth_a) as session:
                    fetched = await AnalysisRepository(session).get_for_user(linked_id, USER_A)
                    assert fetched is not None
                    assert fetched.user_id == USER_A
                    assert fetched.project_id is None
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())
