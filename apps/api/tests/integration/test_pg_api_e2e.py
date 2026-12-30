"""End-to-end HTTP -> PostgreSQL 16 -> AnalysisWorker -> Report API integration tests."""

import asyncio
from contextlib import suppress
from decimal import Decimal
from uuid import UUID, uuid4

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

from app.agents.runner import GraphRunResult
from app.api.v1.analyses import get_analysis_session, get_analysis_session_factory
from app.core.auth import AuthContext, get_current_user
from app.core.config import Settings, get_settings
from app.db.repositories.reports import ReportRepository
from app.db.rls import scoped_request_session
from app.llm.base import LLMError
from app.llm.budget import BudgetManager
from app.llm.fake import FakeLLMProvider
from app.main import create_app
from app.schemas.evidence import EvidenceItem
from app.schemas.report import ConfidenceBreakdown, DecisionReport, StrategyOption
from app.schemas.usage import BudgetSummary, TokenUsage
from app.worker.runner import AnalysisWorker

USER_A = UUID("11111111-2222-3333-4444-555555555555")
USER_B = UUID("66666666-7777-8888-9999-000000000000")
VALID_BODY = {
    "question": "Should our engineering team adopt staged PostgreSQL rollouts for production?",
    "category": "technical",
    "depth": "standard",
    "context": "We want low-risk deployments with full auditability.",
    "constraints": ["Zero unplanned downtime"],
}


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,
        run_cost_cap_usd=0.50,
        daily_run_limit=10,
        global_daily_spend_usd=10.0,
        supabase_url="https://example.supabase.co",
    )


def _make_graph_result() -> GraphRunResult:
    report = DecisionReport(
        summary="Staged rollout reduces blast radius.",
        recommendation="Adopt staged PostgreSQL rollouts.",
        rationale="Incremental verification limits downside risk.",
        options=[
            StrategyOption(id="a", title="Staged Rollout", summary="Low blast radius."),
            StrategyOption(id="b", title="Full Cutover", summary="Higher immediate risk."),
        ],
        sources=[
            EvidenceItem(
                source_id="S1",
                title="Synthetic Source",
                url="https://example.test/s1",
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
        latency_ms=100,
        max_output_tokens=200,
    )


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


def test_http_submit_worker_execute_and_report_retrieval(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        worker_engine = make_engine(pg_config.worker_url)
        app_sf = make_session_factory(app_engine)
        worker_sf = make_session_factory(worker_engine)
        auth_a = make_auth(USER_A)
        auth_b = make_auth(USER_B)
        active_user = {"auth": auth_a}
        app = _make_app(app_sf, active_user)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")
            await seed_user(admin_engine, USER_B, "Synthetic User B")

            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                submit_resp = await client.post("/v1/analyses", json=VALID_BODY)
                assert submit_resp.status_code == 202
                submitted = submit_resp.json()
                analysis_id = UUID(submitted["id"])
                assert submitted["status"] == "queued"

                early_report = await client.get(f"/v1/analyses/{analysis_id}/report")
                assert early_report.status_code == 404
                assert early_report.json()["code"] == "report_not_found"

                async def stub_pipeline(
                    req, *, provider, settings, budget_manager, run_timeout_seconds
                ) -> GraphRunResult:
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

                detail_resp = await client.get(f"/v1/analyses/{analysis_id}")
                assert detail_resp.status_code == 200
                detail = detail_resp.json()
                assert detail["status"] == "completed"
                assert detail["attempt"] == 1

                report_resp = await client.get(f"/v1/analyses/{analysis_id}/report")
                assert report_resp.status_code == 200
                report_json = report_resp.json()
                assert report_json["analysis_id"] == str(analysis_id)
                assert report_json["confidence"] == "medium"
                assert report_json["content"]["recommendation"] == (
                    "Adopt staged PostgreSQL rollouts."
                )
                assert "quality_scores" not in report_json

                async with scoped_request_session(app_sf, auth_a) as session:
                    executions = await ReportRepository(session).list_executions_for_user(
                        analysis_id, USER_A
                    )
                    assert len(executions) == 1
                    assert executions[0].agent_key == "planner"
                    ev_count = (
                        await session.execute(
                            text(
                                "SELECT count(*) FROM public.report_evidence "
                                "WHERE report_id = :rid"
                            ),
                            {"rid": UUID(report_json["id"])},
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

                active_user["auth"] = auth_b
                assert (await client.get(f"/v1/analyses/{analysis_id}")).status_code == 404
                assert (await client.get(f"/v1/analyses/{analysis_id}/report")).status_code == 404
                assert (await client.get("/v1/analyses")).json()["items"] == []
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_http_idempotent_submission_returns_202_then_200(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        auth_a = make_auth(USER_A)
        app = _make_app(app_sf, {"auth": auth_a})
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")

            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                headers = {"Idempotency-Key": "http-idem-e2e-001"}
                r1 = await client.post("/v1/analyses", json=VALID_BODY, headers=headers)
                r2 = await client.post("/v1/analyses", json=VALID_BODY, headers=headers)
                assert r1.status_code == 202
                assert r2.status_code == 200
                assert r1.json()["id"] == r2.json()["id"]
                assert r1.json()["idempotent_replay"] is False
                assert r2.json()["idempotent_replay"] is True

                analysis_id = UUID(r1.json()["id"])
                async with scoped_request_session(app_sf, auth_a) as session:
                    events = await ReportRepository(session).list_events_after(analysis_id, USER_A)
                    assert len(events) == 1
                    assert events[0].seq == 1
                    assert events[0].type == "run.status"
                    assert events[0].payload == {"status": "queued"}
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()

    asyncio.run(_run())


def test_http_cancel_stops_running_worker_and_preserves_usage(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        worker_engine = make_engine(pg_config.worker_url)
        app_sf = make_session_factory(app_engine)
        worker_sf = make_session_factory(worker_engine)
        auth_a = make_auth(USER_A)
        auth_b = make_auth(USER_B)
        active_user = {"auth": auth_a}
        app = _make_app(app_sf, active_user)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")
            await seed_user(admin_engine, USER_B, "Synthetic User B")

            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                submit_resp = await client.post("/v1/analyses", json=VALID_BODY)
                assert submit_resp.status_code == 202
                analysis_id = UUID(submit_resp.json()["id"])

                started = asyncio.Event()

                async def cancellable_pipeline(
                    req, *, provider, settings, budget_manager, run_timeout_seconds
                ) -> GraphRunResult:
                    await _settle_stub_usage(
                        budget_manager,
                        input_tokens=70,
                        output_tokens=20,
                        thinking_tokens=5,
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
                try:
                    await asyncio.wait_for(started.wait(), timeout=2.0)

                    active_user["auth"] = auth_b
                    b_cancel = await client.post(f"/v1/analyses/{analysis_id}/cancel")
                    assert b_cancel.status_code == 404

                    active_user["auth"] = auth_a
                    cancel_resp = await client.post(f"/v1/analyses/{analysis_id}/cancel")
                    assert cancel_resp.status_code == 200
                    assert cancel_resp.json() == {"id": str(analysis_id), "status": "cancelled"}

                    assert await asyncio.wait_for(run_task, timeout=3.0) is True
                finally:
                    if not run_task.done():
                        run_task.cancel()
                        with suppress(asyncio.CancelledError, TimeoutError):
                            await asyncio.wait_for(run_task, timeout=2.0)

                detail_resp = await client.get(f"/v1/analyses/{analysis_id}")
                assert detail_resp.status_code == 200
                assert detail_resp.json()["status"] == "cancelled"
                assert (await client.get(f"/v1/analyses/{analysis_id}/report")).status_code == 404

                async with scoped_request_session(app_sf, auth_a) as session:
                    events = await ReportRepository(session).list_events_after(analysis_id, USER_A)
                    assert [e.seq for e in events] == [1, 2]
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
                    assert usage_row[0] == 70
                    assert usage_row[1] == 25
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())


def test_http_failed_analysis_exposes_safe_error_code_and_no_report(
    pg_config: PgTestConfig,
) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        worker_engine = make_engine(pg_config.worker_url)
        app_sf = make_session_factory(app_engine)
        worker_sf = make_session_factory(worker_engine)
        auth_a = make_auth(USER_A)
        app = _make_app(app_sf, {"auth": auth_a})
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")

            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                submit_resp = await client.post("/v1/analyses", json=VALID_BODY)
                assert submit_resp.status_code == 202
                analysis_id = UUID(submit_resp.json()["id"])

                async def failing_pipeline(
                    req, *, provider, settings, budget_manager, run_timeout_seconds
                ) -> GraphRunResult:
                    await _settle_stub_usage(
                        budget_manager,
                        input_tokens=50,
                        output_tokens=10,
                        thinking_tokens=0,
                    )
                    raise LLMError("internal secret upstream token")

                worker = AnalysisWorker(
                    session_factory=worker_sf,
                    provider=FakeLLMProvider(),
                    settings=_make_settings(),
                    heartbeat_interval_seconds=10.0,
                    pipeline_runner=failing_pipeline,
                )
                assert await worker.run_once() is True

                detail_resp = await client.get(f"/v1/analyses/{analysis_id}")
                assert detail_resp.status_code == 200
                detail = detail_resp.json()
                assert detail["status"] == "failed"
                assert detail["error_code"] == "provider_error"
                assert "secret" not in detail_resp.text

                assert (await client.get(f"/v1/analyses/{analysis_id}/report")).status_code == 404

                async with scoped_request_session(app_sf, auth_a) as session:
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


def test_http_unauthenticated_and_validation_errors(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        app_engine = make_engine(pg_config.app_url)
        app_sf = make_session_factory(app_engine)
        settings = _make_settings()
        try:
            app_public = create_app()
            app_public.dependency_overrides[get_settings] = lambda: settings
            transport_pub = httpx.ASGITransport(app=app_public)
            async with httpx.AsyncClient(transport=transport_pub, base_url="http://test") as client:
                assert (await client.get("/health")).status_code == 200
                assert (await client.get("/v1/agents")).status_code == 200
                aid = uuid4()
                assert (await client.post("/v1/analyses", json=VALID_BODY)).status_code == 401
                assert (await client.get("/v1/analyses")).status_code == 401
                assert (await client.get(f"/v1/analyses/{aid}")).status_code == 401
                assert (await client.get(f"/v1/analyses/{aid}/report")).status_code == 401
                assert (await client.get(f"/v1/analyses/{aid}/events")).status_code == 401
                assert (await client.post(f"/v1/analyses/{aid}/cancel")).status_code == 401

            app_authed = _make_app(app_sf, {"auth": make_auth(USER_A)})
            transport_auth = httpx.ASGITransport(app=app_authed)
            async with httpx.AsyncClient(
                transport=transport_auth, base_url="http://test"
            ) as client:
                too_short = {**VALID_BODY, "question": "Too short?"}
                assert (await client.post("/v1/analyses", json=too_short)).status_code == 422
        finally:
            await app_engine.dispose()

    asyncio.run(_run())


def test_http_sse_events_replay_and_cross_user_isolation(pg_config: PgTestConfig) -> None:
    async def _run() -> None:
        admin_engine = make_engine(pg_config.admin_url)
        app_engine = make_engine(pg_config.app_url)
        worker_engine = make_engine(pg_config.worker_url)
        app_sf = make_session_factory(app_engine)
        worker_sf = make_session_factory(worker_engine)
        auth_a = make_auth(USER_A)
        auth_b = make_auth(USER_B)
        active_user = {"auth": auth_a}
        app = _make_app(app_sf, active_user)
        try:
            await reset_database(admin_engine)
            await seed_user(admin_engine, USER_A, "Synthetic User A")
            await seed_user(admin_engine, USER_B, "Synthetic User B")

            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                submit_resp = await client.post("/v1/analyses", json=VALID_BODY)
                assert submit_resp.status_code == 202
                analysis_id = UUID(submit_resp.json()["id"])

                async def stub_pipeline(
                    req, *, provider, settings, budget_manager, run_timeout_seconds
                ) -> GraphRunResult:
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

                active_user["auth"] = auth_b
                assert (await client.get(f"/v1/analyses/{analysis_id}/events")).status_code == 404

                active_user["auth"] = auth_a
                replay_resp = await client.get(
                    f"/v1/analyses/{analysis_id}/events",
                    headers={"Last-Event-ID": "1"},
                )
                assert replay_resp.status_code == 200
                assert replay_resp.headers["content-type"].startswith("text/event-stream")
                assert "id: 1\n" not in replay_resp.text
                assert "id: 2\nevent: report.ready\n" in replay_resp.text
                assert "id: 3\nevent: run.status\n" in replay_resp.text
                assert '"status":"completed"' in replay_resp.text

                past_terminal = await client.get(
                    f"/v1/analyses/{analysis_id}/events",
                    headers={"Last-Event-ID": "3"},
                )
                assert past_terminal.status_code == 200
                assert past_terminal.text == ""

                beyond_terminal = await client.get(
                    f"/v1/analyses/{analysis_id}/events",
                    headers={"Last-Event-ID": "99"},
                )
                assert beyond_terminal.status_code == 200
                assert beyond_terminal.text == ""
        finally:
            await admin_engine.dispose()
            await app_engine.dispose()
            await worker_engine.dispose()

    asyncio.run(_run())
