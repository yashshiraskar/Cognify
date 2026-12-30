"""End-to-end PostgreSQL 16 integration tests for AnalysisWorker."""

import asyncio
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from conftest import (
    PgTestConfig,
    make_auth,
    make_engine,
    make_session_factory,
    reset_database,
    seed_user,
)
from sqlalchemy import text

from app.agents.runner import GraphRunResult
from app.core.config import Settings
from app.db.repositories.analyses import AnalysisRepository
from app.db.repositories.reports import ReportRepository
from app.db.rls import scoped_request_session
from app.llm.base import LLMError
from app.llm.budget import BudgetManager
from app.llm.fake import FakeLLMProvider
from app.schemas.analysis import AnalysisRequest
from app.schemas.evidence import EvidenceItem
from app.schemas.report import ConfidenceBreakdown, DecisionReport, StrategyOption
from app.schemas.usage import BudgetSummary, TokenUsage
from app.services.analyses import AnalysisService
from app.worker.runner import AnalysisWorker

USER_A = UUID("dddddddd-dddd-dddd-dddd-dddddddddddd")
USER_B = UUID("eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee")
QUESTION_TEXT = "Should our team roll out staged PostgreSQL worker deployments?"
DEFAULT_AGENTS = [
    "planner",
    "research",
    "financial",
    "strategist",
    "devils_advocate",
    "judge",
    "verifier",
]


def _make_settings() -> Settings:
    return Settings(_env_file=None, run_cost_cap_usd=0.50)


def _make_request() -> AnalysisRequest:
    return AnalysisRequest(
        question=QUESTION_TEXT,
        category="technical",
        depth="standard",
        enabled_agents=DEFAULT_AGENTS,
    )


def _make_graph_result(summary: str = "Balanced evaluation.") -> GraphRunResult:
    report = DecisionReport(
        summary=summary,
        recommendation="Proceed with staged rollout.",
        rationale="Lower operational blast radius.",
        options=[
            StrategyOption(id="a", title="Staged Rollout", summary="Incremental risk."),
            StrategyOption(id="b", title="Big Bang", summary="Higher immediate risk."),
        ],
        sources=[
            EvidenceItem(
                source_id="S1",
                title="Synthetic Fixture",
                url="https://example.test/fixture",
                excerpt="Deterministic fixture evidence excerpt.",
                provenance="fixture",
            )
        ],
        confidence=ConfidenceBreakdown(
            level="medium",
            research_status="fixture",
            total_key_claims=1,
            sourced_key_claims=1,
            sourced_ratio=1.0,
            unresolved_high_objections=0,
            unresolved_medium_objections=0,
        ),
    )
    return GraphRunResult(
        report=report,
        raw_judge_json="{}",
        raw_invented_citations=[],
        execution_log=[
            {
                "agent_key": "planner",
                "model": "gemini-3.5-flash-lite",
                "prompt_version": "planner_v1",
                "status": "succeeded",
                "attempts": 1,
            }
        ],
        budget_summary=BudgetSummary(
            cap_usd=0.5,
            spent_usd=0.01,
            active_reserved_usd=0.0,
            remaining_usd=0.49,
            call_count=1,
            total_input_tokens=100,
            total_output_tokens=50,
            total_thinking_tokens=25,
        ),
        usage_records=[],
    )


async def _settle_stub_usage(
    budget_manager: BudgetManager,
    *,
    input_tokens: int = 100,
    output_tokens: int = 50,
    thinking_tokens: int = 25,
) -> None:
    call_id, _ = await budget_manager.reserve(
        model="gemini-3.5-flash-lite",
        estimated_input_tokens=input_tokens,
        max_output_tokens=200,
    )
    await budget_manager.settle(
        call_id=call_id,
        agent_key="planner",
        model="gemini-3.5-flash-lite",
        prompt_version="planner_v1",
        attempt=1,
        kind="initial",
        tokens=TokenUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            thinking_tokens=thinking_tokens,
        ),
        latency_ms=120,
        max_output_tokens=200,
    )


async def _wait_for_heartbeat_advance(
    app_sf,
    auth,
    analysis_id: UUID,
    initial_heartbeat: datetime,
    *,
    timeout_seconds: float = 2.0,
) -> datetime:
    deadline = asyncio.get_running_loop().time() + timeout_seconds
    while asyncio.get_running_loop().time() < deadline:
        async with scoped_request_session(app_sf, auth) as session:
            row = await AnalysisRepository(session).get_for_user(analysis_id, auth.user_id)
            if row is not None and row.heartbeat_at is not None:
                if row.heartbeat_at > initial_heartbeat:
                    return row.heartbeat_at
        await asyncio.sleep(0.02)
    raise AssertionError("heartbeat_at did not advance before deadline")


def test_worker_end_to_end_submit_claim_execute_and_persist(pg_config: PgTestConfig) -> None:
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
                svc = AnalysisService.from_session(session, enable_quota_locks=True)
                submitted, status_code = await svc.submit_analysis(
                    _make_request(),
                    auth_a,
                    idempotency_key="worker-e2e-001",
                )
                assert status_code == 202
                analysis_id = submitted.id

            async def stub_pipeline(
                req, *, provider, settings, budget_manager, run_timeout_seconds
            ) -> GraphRunResult:
                assert isinstance(provider, FakeLLMProvider)
                await _settle_stub_usage(budget_manager)
                return _make_graph_result()

            worker = AnalysisWorker(
                session_factory=worker_sf,
                provider=FakeLLMProvider(),
                settings=_make_settings(),
                heartbeat_interval_seconds=10.0,
                pipeline_runner=stub_pipeline,
            )
            assert await worker.run_once() is True

            async with scoped_request_session(app_sf, auth_a) as session:
                arepo = AnalysisRepository(session)
                rrepo = ReportRepository(session)
                row = await arepo.get_for_user(analysis_id, USER_A)
                assert row is not None
                assert row.status == "completed"
                assert row.attempt == 1
                assert row.completed_at is not None

                report = await rrepo.get_report_for_user(analysis_id, USER_A)
                assert report is not None
                assert report.confidence == "medium"

                executions = await rrepo.list_executions_for_user(analysis_id, USER_A)
                assert len(executions) == 1
                assert executions[0].agent_key == "planner"
                assert executions[0].status == "succeeded"

                events = await rrepo.list_events_after(analysis_id, USER_A)
                assert [e.seq for e in events] == [1, 2, 3]
                assert [e.type for e in events] == ["run.status", "report.ready", "run.status"]
                assert events[0].payload == {"status": "queued"}
                assert events[2].payload["status"] == "completed"

                ev_count = (
                    await session.execute(
                        text("SELECT count(*) FROM public.report_evidence WHERE report_id = :rid"),
                        {"rid": report.id},
                    )
                ).scalar_one()
                assert ev_count == 1

                usage_row = (
                    await session.execute(
                        text(
                            "SELECT tokens_in, tokens_out, cost_usd "
                            "FROM public.usage_records WHERE analysis_id = :aid"
                        ),
                        {"aid": analysis_id},
                    )
                ).one()
                assert usage_row[0] == 100
                assert usage_row[1] == 75
                assert usage_row[2] > Decimal("0")

            async with scoped_request_session(app_sf, auth_b) as session:
                assert await AnalysisRepository(session).get_for_user(analysis_id, USER_B) is None
                assert (
                    await ReportRepository(session).get_report_for_user(analysis_id, USER_B) is None
                )
                assert await ReportRepository(session).list_events_after(analysis_id, USER_B) == []
                assert (
                    await ReportRepository(session).list_executions_for_user(analysis_id, USER_B)
                    == []
                )
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_worker_heartbeat_updates_during_execution(pg_config: PgTestConfig) -> None:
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
                svc = AnalysisService.from_session(session, enable_quota_locks=True)
                submitted, _ = await svc.submit_analysis(_make_request(), auth_a)
                analysis_id = submitted.id

            started = asyncio.Event()
            release = asyncio.Event()

            async def controlled_pipeline(
                req, *, provider, settings, budget_manager, run_timeout_seconds
            ) -> GraphRunResult:
                started.set()
                await release.wait()
                await _settle_stub_usage(budget_manager)
                return _make_graph_result()

            worker = AnalysisWorker(
                session_factory=worker_sf,
                provider=FakeLLMProvider(),
                settings=_make_settings(),
                heartbeat_interval_seconds=0.05,
                pipeline_runner=controlled_pipeline,
            )
            run_task = asyncio.create_task(worker.run_once())
            try:
                await asyncio.wait_for(started.wait(), timeout=2.0)

                async with scoped_request_session(app_sf, auth_a) as session:
                    row = await AnalysisRepository(session).get_for_user(analysis_id, USER_A)
                    assert row is not None and row.heartbeat_at is not None
                    initial_hb = row.heartbeat_at

                updated_hb = await _wait_for_heartbeat_advance(
                    app_sf, auth_a, analysis_id, initial_hb
                )
                assert updated_hb > initial_hb
                release.set()
                assert await asyncio.wait_for(run_task, timeout=2.0) is True
            finally:
                release.set()
                if not run_task.done():
                    run_task.cancel()
                    with suppress(asyncio.CancelledError, TimeoutError):
                        await asyncio.wait_for(run_task, timeout=2.0)
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_worker_detects_mid_run_cancellation_and_preserves_usage(pg_config: PgTestConfig) -> None:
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
                svc = AnalysisService.from_session(session, enable_quota_locks=True)
                submitted, _ = await svc.submit_analysis(_make_request(), auth_a)
                analysis_id = submitted.id

            started = asyncio.Event()

            async def cancellable_pipeline(
                req, *, provider, settings, budget_manager, run_timeout_seconds
            ) -> GraphRunResult:
                await _settle_stub_usage(
                    budget_manager,
                    input_tokens=80,
                    output_tokens=20,
                    thinking_tokens=10,
                )
                started.set()
                await asyncio.sleep(30)
                return _make_graph_result()

            worker = AnalysisWorker(
                session_factory=worker_sf,
                provider=FakeLLMProvider(),
                settings=_make_settings(),
                heartbeat_interval_seconds=0.05,
                cancellation_grace_seconds=1.0,
                pipeline_runner=cancellable_pipeline,
            )
            run_task = asyncio.create_task(worker.run_once())
            await asyncio.wait_for(started.wait(), timeout=2.0)

            async with scoped_request_session(app_sf, auth_a) as session:
                svc = AnalysisService.from_session(session, enable_quota_locks=False)
                cancelled = await svc.cancel_analysis(analysis_id, auth_a)
                assert cancelled.status == "cancelled"

            assert await asyncio.wait_for(run_task, timeout=3.0) is True

            async with scoped_request_session(app_sf, auth_a) as session:
                row = await AnalysisRepository(session).get_for_user(analysis_id, USER_A)
                assert row is not None and row.status == "cancelled"
                assert row.error_code is None
                assert (
                    await ReportRepository(session).get_report_for_user(analysis_id, USER_A) is None
                )
                events = await ReportRepository(session).list_events_after(analysis_id, USER_A)
                assert [e.seq for e in events] == [1, 2]
                assert [e.type for e in events] == ["run.status", "run.status"]
                assert [e.payload["status"] for e in events] == ["queued", "cancelled"]
                usage_row = (
                    await session.execute(
                        text(
                            "SELECT tokens_in, tokens_out "
                            "FROM public.usage_records WHERE analysis_id = :aid"
                        ),
                        {"aid": analysis_id},
                    )
                ).one()
                assert usage_row[0] == 80
                assert usage_row[1] == 30
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_worker_timeout_and_failure_persist_safe_error_code_and_usage(
    pg_config: PgTestConfig,
) -> None:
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

            for exc_to_raise, expected_code in (
                (TimeoutError("secret timeout detail"), "run_timeout"),
                (LLMError("secret provider key leak"), "provider_error"),
            ):
                async with scoped_request_session(app_sf, auth_a) as session:
                    svc = AnalysisService.from_session(session, enable_quota_locks=True)
                    submitted, _ = await svc.submit_analysis(_make_request(), auth_a)
                    analysis_id = submitted.id

                async def failing_pipeline(
                    req,
                    *,
                    provider,
                    settings,
                    budget_manager,
                    run_timeout_seconds,
                    err=exc_to_raise,
                ) -> GraphRunResult:
                    await _settle_stub_usage(
                        budget_manager,
                        input_tokens=60,
                        output_tokens=10,
                        thinking_tokens=0,
                    )
                    raise err

                worker = AnalysisWorker(
                    session_factory=worker_sf,
                    provider=FakeLLMProvider(),
                    settings=_make_settings(),
                    heartbeat_interval_seconds=10.0,
                    pipeline_runner=failing_pipeline,
                )
                assert await worker.run_once() is True

                async with scoped_request_session(app_sf, auth_a) as session:
                    row = await AnalysisRepository(session).get_for_user(analysis_id, USER_A)
                    assert row is not None
                    assert row.status == "failed"
                    assert row.error_code == expected_code
                    assert "secret" not in (row.error_code or "")
                    assert (
                        await ReportRepository(session).get_report_for_user(analysis_id, USER_A)
                        is None
                    )

                    events = await ReportRepository(session).list_events_after(analysis_id, USER_A)
                    assert [e.type for e in events] == ["run.status", "run.failed", "run.status"]
                    assert events[1].payload == {"error_code": expected_code}

                    usage_count = (
                        await session.execute(
                            text(
                                "SELECT count(*) FROM public.usage_records "
                                "WHERE analysis_id = :aid"
                            ),
                            {"aid": analysis_id},
                        )
                    ).scalar_one()
                    assert usage_count == 1
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_worker_reclaims_stale_job_and_executes(pg_config: PgTestConfig) -> None:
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
                svc = AnalysisService.from_session(session, enable_quota_locks=True)
                submitted, _ = await svc.submit_analysis(_make_request(), auth_a)
                analysis_id = submitted.id

            stale_ts = datetime.now(UTC) - timedelta(seconds=120)
            async with admin_engine.begin() as conn:
                await conn.execute(
                    text(
                        "UPDATE public.analyses "
                        "SET status = 'running', attempt = 1, heartbeat_at = :ts "
                        "WHERE id = :id"
                    ),
                    {"ts": stale_ts, "id": analysis_id},
                )

            async def stub_pipeline(
                req, *, provider, settings, budget_manager, run_timeout_seconds
            ) -> GraphRunResult:
                await _settle_stub_usage(budget_manager)
                return _make_graph_result("Recovered run.")

            worker = AnalysisWorker(
                session_factory=worker_sf,
                provider=FakeLLMProvider(),
                settings=_make_settings(),
                stale_after_seconds=90,
                max_attempts=2,
                heartbeat_interval_seconds=10.0,
                pipeline_runner=stub_pipeline,
            )
            assert await worker.run_once() is True

            async with scoped_request_session(app_sf, auth_a) as session:
                row = await AnalysisRepository(session).get_for_user(analysis_id, USER_A)
                assert row is not None
                assert row.status == "completed"
                assert row.attempt == 2
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_worker_run_forever_graceful_shutdown_finishes_active_job(
    pg_config: PgTestConfig,
) -> None:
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
                svc = AnalysisService.from_session(session, enable_quota_locks=True)
                first, _ = await svc.submit_analysis(_make_request(), auth_a)
                second, _ = await svc.submit_analysis(_make_request(), auth_a)
                first_id, second_id = first.id, second.id

            started = asyncio.Event()
            release = asyncio.Event()
            processed = 0

            async def stub_pipeline(
                req, *, provider, settings, budget_manager, run_timeout_seconds
            ) -> GraphRunResult:
                nonlocal processed
                processed += 1
                started.set()
                await release.wait()
                await _settle_stub_usage(budget_manager)
                return _make_graph_result()

            worker = AnalysisWorker(
                session_factory=worker_sf,
                provider=FakeLLMProvider(),
                settings=_make_settings(),
                poll_interval_seconds=0.05,
                heartbeat_interval_seconds=10.0,
                pipeline_runner=stub_pipeline,
            )
            loop_task = asyncio.create_task(worker.run_forever())
            try:
                await asyncio.wait_for(started.wait(), timeout=2.0)
                worker.request_shutdown()
                release.set()
                await asyncio.wait_for(loop_task, timeout=2.0)
            finally:
                worker.request_shutdown()
                release.set()
                if not loop_task.done():
                    loop_task.cancel()
                    with suppress(asyncio.CancelledError, TimeoutError):
                        await asyncio.wait_for(loop_task, timeout=2.0)

            assert processed == 1
            async with scoped_request_session(app_sf, auth_a) as session:
                arepo = AnalysisRepository(session)
                r1 = await arepo.get_for_user(first_id, USER_A)
                r2 = await arepo.get_for_user(second_id, USER_A)
                assert r1 is not None and r1.status == "completed"
                assert r2 is not None and r2.status == "queued"
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_two_workers_concurrent_poll_no_duplicate_execution(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        worker_engine_1 = make_engine(pg_config.worker_url)
        worker_engine_2 = make_engine(pg_config.worker_url)
        app_sf = make_session_factory(app_engine)
        worker_sf_1 = make_session_factory(worker_engine_1)
        worker_sf_2 = make_session_factory(worker_engine_2)
        auth_a = make_auth(USER_A)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")

            async with scoped_request_session(app_sf, auth_a) as session:
                svc = AnalysisService.from_session(session, enable_quota_locks=True)
                j1, _ = await svc.submit_analysis(_make_request(), auth_a)
                j2, _ = await svc.submit_analysis(_make_request(), auth_a)
                job_ids = [j1.id, j2.id]

            barrier = asyncio.Barrier(2)
            executions = 0

            async def stub_pipeline(
                req, *, provider, settings, budget_manager, run_timeout_seconds
            ) -> GraphRunResult:
                nonlocal executions
                executions += 1
                await barrier.wait()
                await _settle_stub_usage(budget_manager)
                return _make_graph_result()

            worker_1 = AnalysisWorker(
                session_factory=worker_sf_1,
                provider=FakeLLMProvider(),
                settings=_make_settings(),
                heartbeat_interval_seconds=10.0,
                pipeline_runner=stub_pipeline,
            )
            worker_2 = AnalysisWorker(
                session_factory=worker_sf_2,
                provider=FakeLLMProvider(),
                settings=_make_settings(),
                heartbeat_interval_seconds=10.0,
                pipeline_runner=stub_pipeline,
            )

            results = await asyncio.wait_for(
                asyncio.gather(worker_1.run_once(), worker_2.run_once()),
                timeout=5.0,
            )
            assert results == [True, True]
            assert executions == 2

            async with scoped_request_session(app_sf, auth_a) as session:
                for aid in job_ids:
                    row = await AnalysisRepository(session).get_for_user(aid, USER_A)
                    assert row is not None and row.status == "completed"
                    assert row.attempt == 1
                    execs = await ReportRepository(session).list_executions_for_user(aid, USER_A)
                    assert len(execs) == 1
                    rep_count = (
                        await session.execute(
                            text(
                                "SELECT count(*) FROM public.decision_reports "
                                "WHERE analysis_id = :aid"
                            ),
                            {"aid": aid},
                        )
                    ).scalar_one()
                    assert rep_count == 1
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine_1.dispose()
            await worker_engine_2.dispose()

    asyncio.run(_run())
