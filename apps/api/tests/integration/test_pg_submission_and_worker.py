"""Real PostgreSQL 16 tests for idempotency, quotas, claims, cancel races, and persistence."""

import asyncio
from datetime import UTC, datetime, timedelta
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
from sqlalchemy.exc import IntegrityError

from app.core.errors import ApiError
from app.db.repositories.analyses import AnalysisRepository
from app.db.repositories.reports import ReportRepository
from app.db.repositories.worker import WorkerRepository
from app.db.rls import scoped_request_session
from app.schemas.analysis import AnalysisRequest
from app.services.analyses import AnalysisService

USER_A = UUID("cccccccc-cccc-cccc-cccc-cccccccccccc")
QUESTION_TEXT = "Should we migrate our internal analytics workload to PostgreSQL 16?"
DEFAULT_AGENTS = [
    "planner",
    "research",
    "financial",
    "strategist",
    "devils_advocate",
    "judge",
    "verifier",
]


def _make_request() -> AnalysisRequest:
    return AnalysisRequest(
        question=QUESTION_TEXT,
        category="technical",
        depth="standard",
        enabled_agents=DEFAULT_AGENTS,
    )


def test_concurrent_idempotent_submission_savepoint_recovery(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")

            async def _submit() -> tuple[UUID, int, bool]:
                async with scoped_request_session(app_sf, auth_a) as session:
                    svc = AnalysisService.from_session(
                        session,
                        enable_quota_locks=True,
                        daily_run_limit=10,
                        global_daily_spend_usd=10.0,
                        run_cost_cap_usd=0.5,
                    )
                    resp, status = await svc.submit_analysis(
                        _make_request(),
                        auth_a,
                        idempotency_key="idem-concurrent-001",
                    )
                    return resp.id, status, resp.idempotent_replay

            results = await asyncio.gather(_submit(), _submit())
            ids = {r[0] for r in results}
            statuses = sorted(r[1] for r in results)
            assert len(ids) == 1
            assert statuses == [200, 202]

            async with scoped_request_session(app_sf, auth_a) as session:
                events = await ReportRepository(session).list_events_after(next(iter(ids)), USER_A)
                assert len(events) == 1
                assert events[0].seq == 1
                assert events[0].type == "run.status"
                assert events[0].payload == {"status": "queued"}
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_daily_quota_concurrency_serialized_by_advisory_lock(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")

            async def _submit(key: str) -> int | str:
                try:
                    async with scoped_request_session(app_sf, auth_a) as session:
                        svc = AnalysisService.from_session(
                            session,
                            enable_quota_locks=True,
                            daily_run_limit=1,
                            global_daily_spend_usd=10.0,
                            run_cost_cap_usd=0.5,
                        )
                        _, status = await svc.submit_analysis(
                            _make_request(),
                            auth_a,
                            idempotency_key=key,
                        )
                        return status
                except ApiError as exc:
                    return exc.code

            results = await asyncio.gather(_submit("quota-k1"), _submit("quota-k2"))
            assert results.count(202) == 1
            assert results.count("daily_limit_reached") == 1
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_concurrent_worker_claims_skip_locked(pg_config: PgTestConfig) -> None:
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
                row1 = await repo.create_queued(
                    USER_A,
                    title="Job 1",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )
                job1_id = row1.id

            async def _claim() -> UUID | None:
                async with worker_sf() as session:
                    async with session.begin():
                        claimed = await WorkerRepository(session).claim_next_queued()
                        await asyncio.sleep(0.1)
                        return claimed.id if claimed else None

            claimed_ids = await asyncio.gather(_claim(), _claim())
            assert claimed_ids.count(job1_id) == 1
            assert claimed_ids.count(None) == 1

            async with scoped_request_session(app_sf, auth_a) as session:
                repo = AnalysisRepository(session)
                await repo.create_queued(
                    USER_A,
                    title="Job 2",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )
                await repo.create_queued(
                    USER_A,
                    title="Job 3",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )

            two_claims = await asyncio.gather(_claim(), _claim())
            assert all(cid is not None for cid in two_claims)
            assert len(set(two_claims)) == 2
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_cancel_beats_worker_completion_and_preserves_usage(pg_config: PgTestConfig) -> None:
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
                analysis = await AnalysisRepository(session).create_queued(
                    USER_A,
                    title="Cancel Race",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )
                analysis_id = analysis.id

            async with worker_sf() as session:
                async with session.begin():
                    claimed = await WorkerRepository(session).claim_next_queued()
                    assert claimed is not None and claimed.id == analysis_id

            async with scoped_request_session(app_sf, auth_a) as session:
                cancelled = await AnalysisRepository(session).cancel_for_user(analysis_id, USER_A)
                assert cancelled is not None and cancelled.status == "cancelled"

            async with worker_sf() as session:
                async with session.begin():
                    persisted = await WorkerRepository(session).save_persisted_results(
                        analysis_id=analysis_id,
                        user_id=USER_A,
                        degraded=False,
                        report_payload={"summary": "should not be stored"},
                        confidence_level="high",
                        schema_version=1,
                        evidence_rows=[],
                        execution_rows=[],
                        usage_rows=[
                            {
                                "kind": "llm",
                                "model": "stub-model",
                                "tokens_in": 42,
                                "tokens_out": 10,
                                "cost_usd": Decimal("0.005000"),
                                "latency_ms": 5,
                            }
                        ],
                    )
                    assert persisted is False

            async with scoped_request_session(app_sf, auth_a) as session:
                fetched = await AnalysisRepository(session).get_for_user(analysis_id, USER_A)
                assert fetched is not None and fetched.status == "cancelled"
                assert (
                    await ReportRepository(session).get_report_for_user(analysis_id, USER_A) is None
                )
                usage_count = (
                    await session.execute(
                        text("SELECT count(*) FROM public.usage_records WHERE analysis_id = :id"),
                        {"id": analysis_id},
                    )
                ).scalar_one()
                assert usage_count == 1
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_stale_job_recovery(pg_config: PgTestConfig) -> None:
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
                requeue_job = await repo.create_queued(
                    USER_A,
                    title="Stale Requeue",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )
                fail_job = await repo.create_queued(
                    USER_A,
                    title="Stale Fail",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )
                requeue_id, fail_id = requeue_job.id, fail_job.id

            stale_ts = datetime.now(UTC) - timedelta(seconds=120)
            async with admin_engine.begin() as conn:
                await conn.execute(
                    text(
                        "UPDATE public.analyses "
                        "SET status = 'running', attempt = 1, heartbeat_at = :ts "
                        "WHERE id = :id"
                    ),
                    {"ts": stale_ts, "id": requeue_id},
                )
                await conn.execute(
                    text(
                        "UPDATE public.analyses "
                        "SET status = 'running', attempt = 2, heartbeat_at = :ts "
                        "WHERE id = :id"
                    ),
                    {"ts": stale_ts, "id": fail_id},
                )

            async with worker_sf() as session:
                async with session.begin():
                    requeued, failed = await WorkerRepository(session).reclaim_stale_jobs(
                        stale_after_seconds=90,
                        max_attempts=2,
                    )
                    assert (requeued, failed) == (1, 1)

            async with scoped_request_session(app_sf, auth_a) as session:
                repo = AnalysisRepository(session)
                r1 = await repo.get_for_user(requeue_id, USER_A)
                r2 = await repo.get_for_user(fail_id, USER_A)
                assert r1 is not None and r1.status == "queued" and r1.heartbeat_at is None
                assert (
                    r2 is not None and r2.status == "failed" and r2.error_code == "worker_timeout"
                )
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_atomic_persistence_rollback_on_evidence_constraint_error(pg_config: PgTestConfig) -> None:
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
                analysis = await AnalysisRepository(session).create_queued(
                    USER_A,
                    title="Atomic Rollback",
                    question=QUESTION_TEXT,
                    category="technical",
                    depth="quick",
                    agents=DEFAULT_AGENTS,
                )
                analysis_id = analysis.id

            async with worker_sf() as session:
                async with session.begin():
                    claimed = await WorkerRepository(session).claim_next_queued()
                    assert claimed is not None

            with pytest.raises(IntegrityError):
                async with worker_sf() as session:
                    async with session.begin():
                        now = datetime.now(UTC)
                        await WorkerRepository(session).save_persisted_results(
                            analysis_id=analysis_id,
                            user_id=USER_A,
                            degraded=False,
                            report_payload={"summary": "should rollback"},
                            confidence_level="low",
                            schema_version=1,
                            evidence_rows=[
                                {
                                    "source_ref": "S1",
                                    "url": "https://example.test/1",
                                    "title": "Dup 1",
                                    "excerpt": "ok",
                                    "retrieved_at": now,
                                },
                                {
                                    "source_ref": "S1",
                                    "url": "https://example.test/2",
                                    "title": "Dup 2",
                                    "excerpt": "dup",
                                    "retrieved_at": now,
                                },
                            ],
                            execution_rows=[],
                            usage_rows=[
                                {
                                    "kind": "llm",
                                    "model": "stub-model",
                                    "tokens_in": 10,
                                    "tokens_out": 5,
                                    "cost_usd": Decimal("0.001000"),
                                    "latency_ms": 2,
                                }
                            ],
                        )

            async with scoped_request_session(app_sf, auth_a) as session:
                fetched = await AnalysisRepository(session).get_for_user(analysis_id, USER_A)
                assert fetched is not None and fetched.status == "running"
                assert (
                    await ReportRepository(session).get_report_for_user(analysis_id, USER_A) is None
                )
                usage_count = (
                    await session.execute(
                        text("SELECT count(*) FROM public.usage_records WHERE analysis_id = :id"),
                        {"id": analysis_id},
                    )
                ).scalar_one()
                assert usage_count == 0
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_concurrent_cancel_trigger_vs_worker_append_event_seq_race(pg_config: PgTestConfig) -> None:
    """Tests MAX(seq) + 1 race between cancel trigger and WorkerRepository.append_event."""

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

            race_collisions = 0
            for attempt in range(15):
                async with scoped_request_session(app_sf, auth_a) as session:
                    analysis = await AnalysisRepository(session).create_queued(
                        USER_A,
                        title=f"Seq Race {attempt}",
                        question=QUESTION_TEXT,
                        category="technical",
                        depth="quick",
                        agents=DEFAULT_AGENTS,
                    )
                    analysis_id = analysis.id

                async with worker_sf() as session:
                    async with session.begin():
                        await WorkerRepository(session).claim_next_queued()

                barrier = asyncio.Barrier(2)

                async def _cancel(b: asyncio.Barrier = barrier, aid: UUID = analysis_id) -> None:
                    async with scoped_request_session(app_sf, auth_a) as session:
                        await b.wait()
                        await AnalysisRepository(session).cancel_for_user(aid, USER_A)

                async def _append(b: asyncio.Barrier = barrier, aid: UUID = analysis_id) -> None:
                    async with worker_sf() as session:
                        async with session.begin():
                            await b.wait()
                            await WorkerRepository(session).append_event(
                                aid,
                                "agent.status",
                                {"agent": "planner", "status": "succeeded"},
                            )

                outcomes = await asyncio.gather(_cancel(), _append(), return_exceptions=True)
                for outcome in outcomes:
                    if isinstance(outcome, IntegrityError):
                        race_collisions += 1
                        raise AssertionError(
                            f"Reproduced MAX(seq)+1 unique constraint collision on attempt "
                            f"{attempt}: {outcome.orig}"
                        )
                    if isinstance(outcome, BaseException):
                        raise outcome
            assert race_collisions == 0
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())
