import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal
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

from app.api.v1.analyses import get_analysis_session, get_analysis_session_factory
from app.core.auth import AuthContext, get_current_user
from app.core.config import Settings, get_settings
from app.db.rls import scoped_request_session
from app.main import create_app

USER_A = UUID("aaaaaaaa-1111-1111-1111-111111111111")
USER_B = UUID("bbbbbbbb-2222-2222-2222-222222222222")
QUESTION_TEXT = "Should we expand our product analytics pipeline to track latency tiers?"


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


def test_analytics_requires_auth_and_validates_days(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A)
        app = _make_app(app_sf, {"auth": auth_a})
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Analytics User A")

            pub_app = create_app()
            pub_app.dependency_overrides[get_settings] = _make_settings
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=pub_app), base_url="http://test"
            ) as pub_client:
                assert (await pub_client.get("/v1/analytics")).status_code == 401

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                assert (await client.get("/v1/analytics?days=0")).status_code == 422
                assert (await client.get("/v1/analytics?days=14")).status_code == 422
                assert (await client.get("/v1/analytics?days=180")).status_code == 422
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_analytics_empty_user_returns_zero_counts_and_null_rates(
    pg_config: PgTestConfig,
) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        app = _make_app(app_sf, {"auth": make_auth(USER_A)})
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Analytics Empty User")

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get("/v1/analytics?days=7")
                assert resp.status_code == 200
                body = resp.json()
                assert body["window_days"] == 7
                assert body["total_analyses"] == 0
                assert body["completed_analyses"] == 0
                assert body["failed_analyses"] == 0
                assert body["cancelled_analyses"] == 0
                assert body["degraded_analyses"] == 0
                assert body["completion_rate"] is None
                assert body["total_tokens_in"] == 0
                assert body["total_tokens_out"] == 0
                assert body["total_cost_usd"] == "0.000000"
                assert body["p50_latency_ms"] is None
                assert body["p95_latency_ms"] is None
                assert body["status_breakdown"] == []
                assert body["category_breakdown"] == []
                assert body["depth_breakdown"] == []
                assert body["confidence_breakdown"] == []
                assert body["agent_breakdown"] == []
                assert body["usage_by_model"] == []
                assert len(body["daily_series"]) == 7
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_analytics_aggregates_metrics_and_handles_orphaned_usage(
    pg_config: PgTestConfig,
) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        app = _make_app(app_sf, {"auth": make_auth(USER_A)})
        now = datetime.now(UTC)
        old_ts = now - timedelta(days=45)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Analytics User A")

            a1 = UUID("11111111-aaaa-1111-1111-111111111111")
            a2 = UUID("22222222-aaaa-1111-1111-111111111111")
            a3 = UUID("33333333-aaaa-1111-1111-111111111111")

            async with admin_engine.begin() as conn:
                await conn.execute(
                    text(
                        "INSERT INTO public.analyses "
                        "(id, user_id, title, question, category, depth, "
                        "agents, status, degraded, created_at) "
                        "VALUES "
                        "(:a1, :u, 'Completed Run', :q, 'business', 'standard', "
                        "ARRAY['planner'], 'completed', false, :now), "
                        "(:a2, :u, 'Failed Run', :q, 'technical', 'deep', "
                        "ARRAY['planner'], 'failed', true, :now), "
                        "(:a3, :u, 'Old Run', :q, 'product', 'quick', "
                        "ARRAY['planner'], 'completed', false, :old)"
                    ),
                    {
                        "a1": a1,
                        "a2": a2,
                        "a3": a3,
                        "u": USER_A,
                        "q": QUESTION_TEXT,
                        "now": now,
                        "old": old_ts,
                    },
                )
                await conn.execute(
                    text(
                        "INSERT INTO public.decision_reports "
                        "(analysis_id, content, confidence, created_at) "
                        "VALUES (:a1, '{}'::jsonb, 'high', :now)"
                    ),
                    {"a1": a1, "now": now},
                )
                await conn.execute(
                    text(
                        "INSERT INTO public.agent_executions "
                        "(analysis_id, agent_key, status, created_at) "
                        "VALUES "
                        "(:a1, 'planner', 'succeeded', :now), "
                        "(:a2, 'planner', 'failed', :now)"
                    ),
                    {"a1": a1, "a2": a2, "now": now},
                )
                await conn.execute(
                    text(
                        "INSERT INTO public.usage_records "
                        "(user_id, analysis_id, kind, model, tokens_in, "
                        "tokens_out, cost_usd, latency_ms, created_at) "
                        "VALUES "
                        "(:u, :a1, 'llm', 'gemini-test', 100, 50, 0.001250, 100, :now), "
                        "(:u, NULL, 'llm', 'gemini-test', 200, 100, 0.002500, 500, :now)"
                    ),
                    {"u": USER_A, "a1": a1, "now": now},
                )

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                r30 = await client.get("/v1/analytics?days=30")
                assert r30.status_code == 200
                b30 = r30.json()
                assert b30["total_analyses"] == 2
                assert b30["completed_analyses"] == 1
                assert b30["failed_analyses"] == 1
                assert b30["degraded_analyses"] == 1
                assert b30["completion_rate"] == 0.5
                assert b30["total_tokens_in"] == 300
                assert b30["total_tokens_out"] == 150
                assert Decimal(b30["total_cost_usd"]) == Decimal("0.003750")
                assert b30["p50_latency_ms"] == 300.0
                assert b30["p95_latency_ms"] == 480.0
                assert b30["confidence_breakdown"] == [{"key": "high", "count": 1}]
                assert b30["agent_breakdown"] == [
                    {
                        "agent_key": "planner",
                        "total": 2,
                        "succeeded": 1,
                        "failed": 1,
                        "skipped": 0,
                        "running": 0,
                    }
                ]

                r90 = await client.get("/v1/analytics?days=90")
                assert r90.status_code == 200
                assert r90.json()["total_analyses"] == 3
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_analytics_two_user_rls_isolation(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A)
        auth_b = make_auth(USER_B)
        active = {"auth": auth_b}
        app = _make_app(app_sf, active)
        now = datetime.now(UTC)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "User A")
            await seed_user(admin_engine, USER_B, "User B")

            async with admin_engine.begin() as conn:
                await conn.execute(
                    text(
                        "INSERT INTO public.analyses "
                        "(user_id, title, question, category, depth, agents, status, created_at) "
                        "VALUES (:u, 'Private A', :q, 'business', 'quick', "
                        "ARRAY['planner'], 'completed', :now)"
                    ),
                    {"u": USER_A, "q": QUESTION_TEXT, "now": now},
                )
                await conn.execute(
                    text(
                        "INSERT INTO public.usage_records "
                        "(user_id, kind, tokens_in, tokens_out, cost_usd, latency_ms, created_at) "
                        "VALUES (:u, 'llm', 500, 250, 0.010000, 200, :now)"
                    ),
                    {"u": USER_A, "now": now},
                )

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                b_resp = await client.get("/v1/analytics?days=30")
                assert b_resp.status_code == 200
                b_body = b_resp.json()
                assert b_body["total_analyses"] == 0
                assert b_body["total_tokens_in"] == 0
                assert b_body["total_cost_usd"] == "0.000000"

                active["auth"] = auth_a
                a_resp = await client.get("/v1/analytics?days=30")
                assert a_resp.status_code == 200
                a_body = a_resp.json()
                assert a_body["total_analyses"] == 1
                assert a_body["total_tokens_in"] == 500
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())
