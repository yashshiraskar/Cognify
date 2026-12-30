"""Real PostgreSQL 16 tests for two-user RLS isolation, grants, and SECURITY DEFINER fns."""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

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
from sqlalchemy.exc import DBAPIError, ProgrammingError

from app.db.repositories.analyses import AnalysisRepository
from app.db.repositories.reports import ReportRepository
from app.db.repositories.worker import WorkerRepository
from app.db.rls import scoped_request_session

USER_A = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
USER_B = UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
QUESTION_TEXT = "Should our team adopt PostgreSQL 16 for the isolated integration suite?"
DEFAULT_AGENTS = [
    "planner",
    "research",
    "financial",
    "strategist",
    "devils_advocate",
    "judge",
    "verifier",
]


def test_two_user_rls_isolation_across_all_tables(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        worker_engine = make_engine(pg_config.worker_url)
        app_sf = make_session_factory(app_engine)
        worker_sf = make_session_factory(worker_engine)
        auth_a = make_auth(USER_A)
        auth_b = make_auth(USER_B)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")
            await seed_user(admin_engine, USER_B, "Synthetic User B")

            async with scoped_request_session(app_sf, auth_a) as session:
                repo = AnalysisRepository(session)
                analysis_a = await repo.create_queued(
                    USER_A,
                    title="User A Decision",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="standard",
                    agents=DEFAULT_AGENTS,
                )
                analysis_a_id = analysis_a.id

            async with scoped_request_session(app_sf, auth_b) as session:
                repo = AnalysisRepository(session)
                analysis_b = await repo.create_queued(
                    USER_B,
                    title="User B Decision",
                    question=QUESTION_TEXT,
                    category="business",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )
                analysis_b_id = analysis_b.id

            async with worker_sf() as session:
                async with session.begin():
                    wrepo = WorkerRepository(session)
                    claimed_a = await wrepo.claim_next_queued()
                    assert claimed_a is not None
                    assert await wrepo.save_persisted_results(
                        analysis_id=claimed_a.id,
                        user_id=claimed_a.user_id,
                        degraded=False,
                        report_payload={"summary": "ok"},
                        confidence_level="medium",
                        schema_version=1,
                        evidence_rows=[
                            {
                                "source_ref": "S1",
                                "url": "https://example.test/s1",
                                "title": "Source 1",
                                "excerpt": "Excerpt 1",
                                "retrieved_at": datetime.now(UTC),
                            }
                        ],
                        execution_rows=[
                            {
                                "agent_key": "planner",
                                "round": 0,
                                "attempt": 1,
                                "status": "succeeded",
                            }
                        ],
                        usage_rows=[
                            {
                                "kind": "llm",
                                "model": "stub-model",
                                "tokens_in": 100,
                                "tokens_out": 50,
                                "cost_usd": Decimal("0.012500"),
                                "latency_ms": 10,
                            }
                        ],
                    )

            async with scoped_request_session(app_sf, auth_b) as session:
                repo = AnalysisRepository(session)
                rrepo = ReportRepository(session)
                assert await repo.get_for_user(analysis_a_id, USER_B) is None
                listed = await repo.list_for_user(USER_B)
                assert [row.id for row in listed] == [analysis_b_id]
                assert await rrepo.get_report_for_user(analysis_a_id, USER_B) is None
                assert await rrepo.list_events_after(analysis_a_id, USER_B) == []
                assert await rrepo.list_executions_for_user(analysis_a_id, USER_B) == []

                raw_counts = {}
                for tbl in (
                    "profiles",
                    "user_settings",
                    "projects",
                    "analyses",
                    "agent_executions",
                    "analysis_events",
                    "decision_reports",
                    "report_evidence",
                    "usage_records",
                ):
                    result = await session.execute(text(f"SELECT count(*) FROM public.{tbl}"))
                    raw_counts[tbl] = result.scalar_one()

                assert raw_counts["profiles"] == 1
                assert raw_counts["user_settings"] == 1
                assert raw_counts["analyses"] == 1
                assert raw_counts["analysis_events"] == 1
                assert raw_counts["agent_executions"] == 0
                assert raw_counts["decision_reports"] == 0
                assert raw_counts["report_evidence"] == 0
                assert raw_counts["usage_records"] == 0
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_authenticated_write_restrictions_and_cancel_trigger(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        worker_engine = make_engine(pg_config.worker_url)
        app_sf = make_session_factory(app_engine)
        worker_sf = make_session_factory(worker_engine)
        auth_a = make_auth(USER_A)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")

            async with scoped_request_session(app_sf, auth_a) as session:
                repo = AnalysisRepository(session)
                analysis = await repo.create_queued(
                    USER_A,
                    title="Protected Analysis",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )
                analysis_id = analysis.id

            with pytest.raises(ProgrammingError):
                async with scoped_request_session(app_sf, auth_a) as session:
                    await session.execute(
                        text(
                            "INSERT INTO public.analysis_events (analysis_id, seq, type, payload) "
                            "VALUES (:id, 99, 'run.status', '{}'::jsonb)"
                        ),
                        {"id": analysis_id},
                    )

            with pytest.raises(DBAPIError):
                async with scoped_request_session(app_sf, auth_a) as session:
                    await session.execute(
                        text(
                            "UPDATE public.analyses "
                            "SET status = 'cancelled', title = 'Tampered' "
                            "WHERE id = :id"
                        ),
                        {"id": analysis_id},
                    )

            async with worker_sf() as session:
                async with session.begin():
                    wrepo = WorkerRepository(session)
                    claimed = await wrepo.claim_next_queued()
                    assert claimed is not None
                    await wrepo.mark_failed(
                        analysis_id=claimed.id,
                        user_id=claimed.user_id,
                        error_code="provider_error",
                    )

            async with scoped_request_session(app_sf, auth_a) as session:
                repo = AnalysisRepository(session)
                assert await repo.cancel_for_user(analysis_id, USER_A) is None
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_delete_project_preserves_analysis_user_id(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")

            async with scoped_request_session(app_sf, auth_a) as session:
                project_id = (
                    await session.execute(
                        text(
                            "INSERT INTO public.projects (user_id, name) "
                            "VALUES (:uid, 'Alpha Project') RETURNING id"
                        ),
                        {"uid": USER_A},
                    )
                ).scalar_one()
                repo = AnalysisRepository(session)
                analysis = await repo.create_draft(
                    USER_A,
                    title="Project Linked",
                    question=QUESTION_TEXT,
                    category="product",
                    depth="standard",
                    agents=DEFAULT_AGENTS,
                    project_id=project_id,
                )
                analysis_id = analysis.id

            async with scoped_request_session(app_sf, auth_a) as session:
                await session.execute(
                    text("DELETE FROM public.projects WHERE id = :pid"),
                    {"pid": project_id},
                )

            async with scoped_request_session(app_sf, auth_a) as session:
                repo = AnalysisRepository(session)
                fetched = await repo.get_for_user(analysis_id, USER_A)
                assert fetched is not None
                assert fetched.user_id == USER_A
                assert fetched.project_id is None
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_global_daily_spend_state_and_worker_least_privilege(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        worker_engine = make_engine(pg_config.worker_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A)
        auth_b = make_auth(USER_B)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")
            await seed_user(admin_engine, USER_B, "Synthetic User B")

            async with admin_engine.begin() as conn:
                await conn.execute(
                    text(
                        "INSERT INTO public.usage_records (user_id, kind, cost_usd) VALUES "
                        "(:ua, 'llm', 0.250000), (:ub, 'llm', 0.750000)"
                    ),
                    {"ua": USER_A, "ub": USER_B},
                )

            async with scoped_request_session(app_sf, auth_a) as session:
                repo = AnalysisRepository(session)
                await repo.create_queued(
                    USER_A,
                    title="Inflight A",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )

            async with scoped_request_session(app_sf, auth_b) as session:
                repo = AnalysisRepository(session)
                await repo.create_queued(
                    USER_B,
                    title="Inflight B",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )
                wrepo = WorkerRepository(session)
                spend, inflight = await wrepo.get_global_daily_spend_state()
                assert spend == Decimal("1.000000")
                assert inflight == 2

            async with admin_engine.begin() as conn:
                await conn.execute(text("SET LOCAL ROLE anon"))
                with pytest.raises(ProgrammingError):
                    await conn.execute(text("SELECT * FROM public.get_global_daily_spend_state()"))

            for forbidden_sql in (
                "SELECT count(*) FROM auth.users",
                "SELECT count(*) FROM public.profiles",
                "SELECT count(*) FROM public.user_settings",
                "SELECT count(*) FROM public.projects",
                "DELETE FROM public.analyses",
                (
                    "INSERT INTO public.analyses "
                    "(user_id, title, question, category, depth, agents) VALUES "
                    f"('{USER_A}', 'Bad', '{QUESTION_TEXT}', 'technical', 'quick', "
                    "ARRAY['planner'])"
                ),
            ):
                with pytest.raises(ProgrammingError):
                    async with worker_engine.begin() as conn:
                        await conn.execute(text(forbidden_sql))
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())
