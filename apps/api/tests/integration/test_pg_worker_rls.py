import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from conftest import (
    PgTestConfig,
    make_engine,
    make_session_factory,
    reset_database,
    seed_user,
)
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from app.db.repositories.worker import WorkerRepository

USER_A = UUID("1111aaaa-1111-1111-1111-111111111111")
USER_B = UUID("2222bbbb-2222-2222-2222-222222222222")
QUESTION_A = "Should our team expand into region A during the next fiscal quarter?"
QUESTION_B = "Should our team consolidate cloud infrastructure across two providers?"
AGENTS = ["planner", "research", "strategist", "judge", "verifier"]


async def _seed_analysis(
    admin_engine,
    *,
    user_id: UUID,
    question: str,
    status: str = "queued",
    attempt: int = 0,
    heartbeat_at: datetime | None = None,
) -> UUID:
    async with admin_engine.begin() as conn:
        result = await conn.execute(
            text(
                "INSERT INTO public.analyses "
                "(user_id, title, question, category, depth, agents, "
                "status, attempt, heartbeat_at) "
                "VALUES (:uid, :title, :q, 'business', 'standard', :agents, "
                ":status, :attempt, :hb) "
                "RETURNING id"
            ),
            {
                "uid": user_id,
                "title": question[:40],
                "q": question,
                "agents": AGENTS,
                "status": status,
                "attempt": attempt,
                "hb": heartbeat_at,
            },
        )
        return result.scalar_one()


def test_worker_role_is_genuinely_nobypassrls(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        try:
            async with admin_engine.connect() as conn:
                row = (
                    await conn.execute(
                        text(
                            "SELECT rolbypassrls, rolsuper, rolcreatedb, rolcreaterole "
                            "FROM pg_roles WHERE rolname = 'cognify_worker'"
                        )
                    )
                ).one()
            assert row[0] is False
            assert row[1] is False
            assert row[2] is False
            assert row[3] is False
        finally:
            await admin_engine.dispose()

    asyncio.run(_run())


def test_worker_cross_user_claim_skip_locked_and_lifecycle(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        worker_engine = make_engine(pg_config.worker_url)
        worker_sf = make_session_factory(worker_engine)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "User A")
            await seed_user(admin_engine, USER_B, "User B")

            job_a = await _seed_analysis(admin_engine, user_id=USER_A, question=QUESTION_A)
            job_b = await _seed_analysis(admin_engine, user_id=USER_B, question=QUESTION_B)

            async def _claim_one():
                async with worker_sf() as session:
                    async with session.begin():
                        claimed = await WorkerRepository(session).claim_next_queued()
                        await asyncio.sleep(0.1)
                        return claimed.id if claimed else None

            claimed_ids = await asyncio.gather(_claim_one(), _claim_one())
            assert set(claimed_ids) == {job_a, job_b}

            async with worker_sf() as session:
                async with session.begin():
                    repo = WorkerRepository(session)
                    await repo.update_heartbeat(job_a)
                    saved = await repo.save_persisted_results(
                        analysis_id=job_a,
                        user_id=USER_A,
                        degraded=False,
                        report_payload={"summary": "ok"},
                        confidence_level="high",
                        schema_version=1,
                        evidence_rows=[
                            {
                                "source_ref": "S1",
                                "url": "https://example.com/s1",
                                "title": "Source 1",
                                "excerpt": "Verified excerpt",
                                "retrieved_at": datetime.now(UTC),
                            }
                        ],
                        execution_rows=[
                            {
                                "agent_key": "planner",
                                "round": 0,
                                "attempt": 1,
                                "status": "succeeded",
                                "output": {"ok": True},
                            }
                        ],
                        usage_rows=[
                            {
                                "kind": "llm",
                                "model": "test-model",
                                "tokens_in": 10,
                                "tokens_out": 20,
                                "cost_usd": Decimal("0.001000"),
                                "latency_ms": 50,
                            }
                        ],
                    )
                    assert saved is True

            async with worker_sf() as session:
                async with session.begin():
                    repo = WorkerRepository(session)
                    failed = await repo.mark_failed(
                        analysis_id=job_b,
                        user_id=USER_B,
                        error_code="provider_error",
                        usage_rows=[
                            {
                                "kind": "llm",
                                "model": "test-model",
                                "tokens_in": 5,
                                "tokens_out": 5,
                                "cost_usd": Decimal("0.000500"),
                                "latency_ms": 25,
                            }
                        ],
                    )
                    assert failed is True
        finally:
            await admin_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_worker_stale_recovery_and_state_transition_guards(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        worker_engine = make_engine(pg_config.worker_url)
        worker_sf = make_session_factory(worker_engine)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "User A")
            old_hb = datetime.now(UTC) - timedelta(seconds=180)
            requeue_id = await _seed_analysis(
                admin_engine,
                user_id=USER_A,
                question=QUESTION_A,
                status="running",
                attempt=1,
                heartbeat_at=old_hb,
            )
            fail_id = await _seed_analysis(
                admin_engine,
                user_id=USER_A,
                question=QUESTION_B,
                status="running",
                attempt=2,
                heartbeat_at=old_hb,
            )
            cancelled_id = await _seed_analysis(
                admin_engine,
                user_id=USER_A,
                question="Should we cancel this strategic decision analysis now?",
                status="cancelled",
                attempt=1,
            )

            async with worker_sf() as session:
                async with session.begin():
                    requeued, failed = await WorkerRepository(session).reclaim_stale_jobs(
                        stale_after_seconds=90,
                        max_attempts=2,
                    )
                    assert requeued == 1
                    assert failed == 1

            async with admin_engine.connect() as conn:
                s_requeue = (
                    await conn.execute(
                        text("SELECT status FROM public.analyses WHERE id = :id"),
                        {"id": requeue_id},
                    )
                ).scalar_one()
                s_fail = (
                    await conn.execute(
                        text("SELECT status FROM public.analyses WHERE id = :id"),
                        {"id": fail_id},
                    )
                ).scalar_one()
            assert s_requeue == "queued"
            assert s_fail == "failed"

            async with worker_sf() as session:
                async with session.begin():
                    res = await session.execute(
                        text("UPDATE public.analyses SET status = 'running' WHERE id = :id"),
                        {"id": cancelled_id},
                    )
                    assert res.rowcount == 0

            with pytest.raises(ProgrammingError, match="row-level security"):
                async with worker_sf() as session:
                    async with session.begin():
                        await session.execute(
                            text("UPDATE public.analyses SET status = 'cancelled' WHERE id = :id"),
                            {"id": requeue_id},
                        )
        finally:
            await admin_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_worker_rejects_mismatched_usage_bad_events_and_forbidden_tables(
    pg_config: PgTestConfig,
) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        worker_engine = make_engine(pg_config.worker_url)
        worker_sf = make_session_factory(worker_engine)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "User A")
            await seed_user(admin_engine, USER_B, "User B")
            running_a = await _seed_analysis(
                admin_engine,
                user_id=USER_A,
                question=QUESTION_A,
                status="running",
                attempt=1,
            )
            draft_a = await _seed_analysis(
                admin_engine,
                user_id=USER_A,
                question=QUESTION_B,
                status="draft",
            )

            with pytest.raises(ProgrammingError, match="row-level security"):
                async with worker_sf() as session:
                    async with session.begin():
                        await session.execute(
                            text(
                                "INSERT INTO public.usage_records "
                                "(user_id, analysis_id, kind, cost_usd) "
                                "VALUES (:wrong_uid, :aid, 'llm', 0.01)"
                            ),
                            {"wrong_uid": USER_B, "aid": running_a},
                        )

            with pytest.raises(ProgrammingError, match="row-level security"):
                async with worker_sf() as session:
                    async with session.begin():
                        await session.execute(
                            text(
                                "INSERT INTO public.analysis_events "
                                "(analysis_id, seq, type, payload) "
                                "VALUES (:aid, 99, 'custom.bogus', '{}'::jsonb)"
                            ),
                            {"aid": running_a},
                        )

            with pytest.raises(ProgrammingError, match="row-level security"):
                async with worker_sf() as session:
                    async with session.begin():
                        await session.execute(
                            text(
                                "INSERT INTO public.decision_reports "
                                "(analysis_id, content, confidence) "
                                "VALUES (:aid, '{}'::jsonb, 'low')"
                            ),
                            {"aid": draft_a},
                        )

            with pytest.raises(ProgrammingError, match="permission denied"):
                async with worker_sf() as session:
                    async with session.begin():
                        await session.execute(
                            text("UPDATE public.analyses SET user_id = :uid WHERE id = :id"),
                            {"uid": USER_B, "id": running_a},
                        )

            with pytest.raises(ProgrammingError, match="permission denied"):
                async with worker_sf() as session:
                    async with session.begin():
                        await session.execute(
                            text("UPDATE public.analyses SET question = 'tampered' WHERE id = :id"),
                            {"id": running_a},
                        )

            for table in (
                "public.profiles",
                "public.user_settings",
                "public.projects",
                "auth.users",
            ):
                with pytest.raises(ProgrammingError, match="permission denied"):
                    async with worker_sf() as session:
                        async with session.begin():
                            await session.execute(text(f"SELECT 1 FROM {table} LIMIT 1"))
        finally:
            await admin_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())
