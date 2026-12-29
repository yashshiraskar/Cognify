"""Deterministic offline unit tests for Phase 4 M3C standalone AnalysisWorker."""

import asyncio
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.agents.runner import GraphRunResult
from app.core.config import Settings
from app.llm.base import LLMError
from app.llm.budget import BudgetExhaustedError, BudgetManager
from app.llm.fake import FakeLLMProvider
from app.schemas.evidence import EvidenceItem
from app.schemas.report import ConfidenceBreakdown, DecisionReport, StrategyOption
from app.schemas.usage import BudgetSummary, TokenUsage
from app.worker.runner import (
    AnalysisWorker,
    ClaimedJob,
    build_analysis_request,
    classify_worker_error_code,
    main,
)


def _make_settings() -> Settings:
    return Settings(_env_file=None, run_cost_cap_usd=0.50)


def _make_claimed_orm(**overrides):
    data = {
        "id": uuid4(),
        "user_id": uuid4(),
        "question": "Should we delay hardware purchase by one quarter to verify compliance?",
        "category": "business",
        "depth": "standard",
        "agents": ["planner", "research", "strategist", "judge", "verifier"],
        "context": {
            "text": "Cash runway is tight.",
            "constraints": ["Under $50k upfront"],
            "clarifications": [{"id": "q1", "text": "Q2 launch target"}],
            "project_context": "EU launch",
        },
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def _make_graph_result() -> GraphRunResult:
    report = DecisionReport(
        summary="Balanced evaluation.",
        recommendation="Choose Option A.",
        rationale="Lower downside risk.",
        options=[
            StrategyOption(id="a", title="Option A", summary="Conservative."),
            StrategyOption(id="b", title="Option B", summary="Aggressive."),
        ],
        sources=[
            EvidenceItem(
                source_id="S1",
                title="Fixture",
                url="",
                excerpt="Short excerpt",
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
            {"agent_key": "planner", "model": "m1", "prompt_version": "p1", "status": "succeeded"}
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


def _make_session_factory(sessions: list):
    idx = 0

    def factory():
        nonlocal idx
        session = sessions[min(idx, len(sessions) - 1)]
        idx += 1
        tx_cm = AsyncMock()
        tx_cm.__aenter__.return_value = None
        tx_cm.__aexit__.return_value = False
        session.begin = MagicMock(return_value=tx_cm)

        session_cm = AsyncMock()
        session_cm.__aenter__.return_value = session
        session_cm.__aexit__.return_value = False
        return session_cm

    return factory


def test_build_analysis_request_preserves_all_context_fields() -> None:
    orm = _make_claimed_orm()
    job = ClaimedJob(
        id=orm.id,
        user_id=orm.user_id,
        question=orm.question,
        category=orm.category,
        depth=orm.depth,
        agents=tuple(orm.agents),
        context=dict(orm.context),
    )
    req = build_analysis_request(job)
    assert req.question == orm.question
    assert req.category == "business"
    assert req.depth == "standard"
    assert req.context == "Cash runway is tight."
    assert req.constraints == ["Under $50k upfront"]
    assert [(c.id, c.text) for c in req.clarifications] == [("q1", "Q2 launch target")]
    assert req.project_context == "EU launch"
    assert req.enabled_agents == orm.agents


def test_classify_worker_error_code_never_leaks_raw_text() -> None:
    assert classify_worker_error_code(TimeoutError("secret")) == "run_timeout"
    assert classify_worker_error_code(BudgetExhaustedError("secret")) == "budget_exhausted"
    assert classify_worker_error_code(LLMError("secret api key")) == "provider_error"
    assert classify_worker_error_code(RuntimeError("internal stack")) == "worker_error"


def test_run_once_returns_false_when_no_queued_jobs() -> None:
    repo = AsyncMock()
    repo.reclaim_stale_jobs.return_value = (1, 0)
    repo.claim_next_queued.return_value = None
    pipeline = AsyncMock()

    worker = AnalysisWorker(
        session_factory=_make_session_factory([MagicMock()]),
        provider=FakeLLMProvider(),
        settings=_make_settings(),
        pipeline_runner=pipeline,
    )
    with patch("app.worker.runner.WorkerRepository", return_value=repo):
        worked = asyncio.run(worker.run_once())

    assert worked is False
    repo.reclaim_stale_jobs.assert_awaited_once()
    pipeline.assert_not_awaited()


def test_run_once_executes_pipeline_passes_budget_and_persists_usage() -> None:
    orm = _make_claimed_orm()
    claim_repo = AsyncMock()
    claim_repo.reclaim_stale_jobs.return_value = (0, 0)
    claim_repo.claim_next_queued.return_value = orm

    persist_repo = AsyncMock()
    persist_repo.save_persisted_results.return_value = True

    seen_budget: list[BudgetManager] = []

    async def fake_pipeline(req, *, provider, settings, budget_manager, run_timeout_seconds):
        seen_budget.append(budget_manager)
        cid, _ = await budget_manager.reserve(
            model="gemini-3.5-flash-lite",
            estimated_input_tokens=100,
            max_output_tokens=200,
        )
        await budget_manager.settle(
            call_id=cid,
            agent_key="planner",
            model="gemini-3.5-flash-lite",
            prompt_version="planner_v1",
            attempt=1,
            kind="initial",
            tokens=TokenUsage(input_tokens=100, output_tokens=50, thinking_tokens=25),
            latency_ms=300,
            max_output_tokens=200,
        )
        return _make_graph_result()

    worker = AnalysisWorker(
        session_factory=_make_session_factory([MagicMock(), MagicMock()]),
        provider=FakeLLMProvider(),
        settings=_make_settings(),
        heartbeat_interval_seconds=10.0,
        pipeline_runner=fake_pipeline,
    )
    with patch("app.worker.runner.WorkerRepository", side_effect=[claim_repo, persist_repo]):
        worked = asyncio.run(worker.run_once())

    assert worked is True
    assert len(seen_budget) == 1
    assert isinstance(seen_budget[0], BudgetManager)
    kwargs = persist_repo.save_persisted_results.await_args.kwargs
    assert kwargs["analysis_id"] == orm.id
    assert kwargs["user_id"] == orm.user_id
    assert len(kwargs["usage_rows"]) == 1
    assert kwargs["usage_rows"][0]["tokens_in"] == 100
    assert kwargs["usage_rows"][0]["tokens_out"] == 75
    assert isinstance(kwargs["usage_rows"][0]["cost_usd"], Decimal)


def test_run_once_timeout_persists_safe_error_code_and_settled_usage() -> None:
    orm = _make_claimed_orm()
    claim_repo = AsyncMock()
    claim_repo.reclaim_stale_jobs.return_value = (0, 0)
    claim_repo.claim_next_queued.return_value = orm

    fail_repo = AsyncMock()
    fail_repo.mark_failed.return_value = True

    async def timeout_pipeline(req, *, provider, settings, budget_manager, run_timeout_seconds):
        cid, _ = await budget_manager.reserve(
            model="gemini-3.5-flash-lite",
            estimated_input_tokens=100,
            max_output_tokens=200,
        )
        await budget_manager.settle(
            call_id=cid,
            agent_key="planner",
            model="gemini-3.5-flash-lite",
            prompt_version="planner_v1",
            attempt=1,
            kind="initial",
            tokens=TokenUsage(input_tokens=80, output_tokens=20, thinking_tokens=0),
            latency_ms=150,
            max_output_tokens=200,
        )
        raise TimeoutError("secret timeout details")

    worker = AnalysisWorker(
        session_factory=_make_session_factory([MagicMock(), MagicMock()]),
        provider=FakeLLMProvider(),
        settings=_make_settings(),
        heartbeat_interval_seconds=10.0,
        pipeline_runner=timeout_pipeline,
    )
    with patch("app.worker.runner.WorkerRepository", side_effect=[claim_repo, fail_repo]):
        worked = asyncio.run(worker.run_once())

    assert worked is True
    kwargs = fail_repo.mark_failed.await_args.kwargs
    assert kwargs["error_code"] == "run_timeout"
    assert "secret" not in kwargs["error_code"]
    assert len(kwargs["usage_rows"]) == 1
    assert kwargs["usage_rows"][0]["tokens_in"] == 80


def test_run_once_user_cancellation_preserves_usage_and_status() -> None:
    orm = _make_claimed_orm()
    claim_repo = AsyncMock()
    claim_repo.reclaim_stale_jobs.return_value = (0, 0)
    claim_repo.claim_next_queued.return_value = orm

    monitor_repo = AsyncMock()
    monitor_repo.is_cancelled.return_value = True

    cancel_persist_repo = AsyncMock()
    cancel_persist_repo.mark_failed.return_value = False

    started = asyncio.Event()

    async def slow_pipeline(req, *, provider, settings, budget_manager, run_timeout_seconds):
        cid, _ = await budget_manager.reserve(
            model="gemini-3.5-flash-lite",
            estimated_input_tokens=100,
            max_output_tokens=200,
        )
        await budget_manager.settle(
            call_id=cid,
            agent_key="planner",
            model="gemini-3.5-flash-lite",
            prompt_version="planner_v1",
            attempt=1,
            kind="initial",
            tokens=TokenUsage(input_tokens=90, output_tokens=30, thinking_tokens=10),
            latency_ms=100,
            max_output_tokens=200,
        )
        started.set()
        await asyncio.sleep(30)
        return _make_graph_result()

    worker = AnalysisWorker(
        session_factory=_make_session_factory([MagicMock(), MagicMock(), MagicMock()]),
        provider=FakeLLMProvider(),
        settings=_make_settings(),
        heartbeat_interval_seconds=0.01,
        pipeline_runner=slow_pipeline,
    )
    with patch(
        "app.worker.runner.WorkerRepository",
        side_effect=[claim_repo, monitor_repo, cancel_persist_repo],
    ):
        worked = asyncio.run(worker.run_once())

    assert worked is True
    monitor_repo.update_heartbeat.assert_awaited_once_with(orm.id)
    monitor_repo.is_cancelled.assert_awaited_once_with(orm.id)
    kwargs = cancel_persist_repo.mark_failed.await_args.kwargs
    assert kwargs["error_code"] == "cancelled"
    assert len(kwargs["usage_rows"]) == 1
    assert kwargs["usage_rows"][0]["tokens_out"] == 40
    cancel_persist_repo.save_persisted_results.assert_not_called()


def test_run_once_propagates_persistence_error_without_false_success() -> None:
    orm = _make_claimed_orm()
    claim_repo = AsyncMock()
    claim_repo.reclaim_stale_jobs.return_value = (0, 0)
    claim_repo.claim_next_queued.return_value = orm

    persist_repo = AsyncMock()
    persist_repo.save_persisted_results.side_effect = RuntimeError("db write failed")

    async def fast_pipeline(req, *, provider, settings, budget_manager, run_timeout_seconds):
        return _make_graph_result()

    worker = AnalysisWorker(
        session_factory=_make_session_factory([MagicMock(), MagicMock()]),
        provider=FakeLLMProvider(),
        settings=_make_settings(),
        heartbeat_interval_seconds=10.0,
        pipeline_runner=fast_pipeline,
    )
    with patch("app.worker.runner.WorkerRepository", side_effect=[claim_repo, persist_repo]):
        with pytest.raises(RuntimeError, match="db write failed"):
            asyncio.run(worker.run_once())


def test_run_forever_graceful_shutdown_finishes_current_job() -> None:
    finished = asyncio.Event()
    calls = 0

    worker = AnalysisWorker(
        session_factory=_make_session_factory([MagicMock()]),
        provider=FakeLLMProvider(),
        settings=_make_settings(),
        poll_interval_seconds=0.05,
    )

    async def fake_run_once() -> bool:
        nonlocal calls
        calls += 1
        worker.request_shutdown()
        await asyncio.sleep(0.01)
        finished.set()
        return True

    worker.run_once = fake_run_once  # type: ignore[method-assign]
    asyncio.run(worker.run_forever())
    assert finished.is_set()
    assert calls == 1


def test_run_once_waits_past_grace_timeout_before_persisting_usage() -> None:
    orm = _make_claimed_orm()
    claim_repo = AsyncMock()
    claim_repo.reclaim_stale_jobs.return_value = (0, 0)
    claim_repo.claim_next_queued.return_value = orm

    monitor_repo = AsyncMock()
    monitor_repo.is_cancelled.return_value = True

    cancel_persist_repo = AsyncMock()
    cancel_persist_repo.mark_failed.return_value = False

    events: list[str] = []

    async def stubborn_pipeline(req, *, provider, settings, budget_manager, run_timeout_seconds):
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            await asyncio.sleep(0.08)
            cid, _ = await budget_manager.reserve(
                model="gemini-3.5-flash-lite",
                estimated_input_tokens=100,
                max_output_tokens=200,
            )
            await budget_manager.settle(
                call_id=cid,
                agent_key="planner",
                model="gemini-3.5-flash-lite",
                prompt_version="planner_v1",
                attempt=1,
                kind="initial",
                tokens=TokenUsage(input_tokens=60, output_tokens=15, thinking_tokens=5),
                latency_ms=80,
                max_output_tokens=200,
            )
            events.append("pipeline_cleaned_up")
            raise
        return _make_graph_result()

    worker = AnalysisWorker(
        session_factory=_make_session_factory([MagicMock(), MagicMock(), MagicMock()]),
        provider=FakeLLMProvider(),
        settings=_make_settings(),
        heartbeat_interval_seconds=0.01,
        cancellation_grace_seconds=0.01,
        pipeline_runner=stubborn_pipeline,
    )
    with patch(
        "app.worker.runner.WorkerRepository",
        side_effect=[claim_repo, monitor_repo, cancel_persist_repo],
    ):
        worked = asyncio.run(worker.run_once())

    assert worked is True
    assert events == ["pipeline_cleaned_up"]
    assert worker._active_pipeline_task is None
    kwargs = cancel_persist_repo.mark_failed.await_args.kwargs
    assert kwargs["error_code"] == "cancelled"
    assert len(kwargs["usage_rows"]) == 1
    assert kwargs["usage_rows"][0]["tokens_out"] == 20


def test_run_once_skips_claim_when_previous_task_still_active() -> None:
    repo = AsyncMock()
    worker = AnalysisWorker(
        session_factory=_make_session_factory([MagicMock()]),
        provider=FakeLLMProvider(),
        settings=_make_settings(),
    )

    async def run() -> None:
        gate = asyncio.Event()
        task = asyncio.create_task(gate.wait())
        worker._active_pipeline_task = task  # type: ignore[assignment]
        assert await worker.run_once() is False
        gate.set()
        await task

    with patch("app.worker.runner.WorkerRepository", return_value=repo):
        asyncio.run(run())
    repo.claim_next_queued.assert_not_awaited()


def test_run_once_cleans_up_monitor_after_pipeline_exception() -> None:
    orm = _make_claimed_orm()
    claim_repo = AsyncMock()
    claim_repo.reclaim_stale_jobs.return_value = (0, 0)
    claim_repo.claim_next_queued.return_value = orm

    monitor_repo = AsyncMock()
    monitor_repo.is_cancelled.return_value = False

    fail_repo = AsyncMock()
    fail_repo.mark_failed.return_value = True
    fail_repo.is_cancelled.return_value = False

    async def failing_pipeline(req, *, provider, settings, budget_manager, run_timeout_seconds):
        await asyncio.sleep(0.03)
        raise LLMError("upstream down")

    call_count = 0

    def repo_factory(_session):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return claim_repo
        return fail_repo if failing_done.is_set() else monitor_repo

    failing_done = asyncio.Event()

    async def tracked_failing_pipeline(
        req, *, provider, settings, budget_manager, run_timeout_seconds
    ):
        try:
            await failing_pipeline(
                req,
                provider=provider,
                settings=settings,
                budget_manager=budget_manager,
                run_timeout_seconds=run_timeout_seconds,
            )
        finally:
            failing_done.set()

    worker = AnalysisWorker(
        session_factory=_make_session_factory([MagicMock(), MagicMock(), MagicMock()]),
        provider=FakeLLMProvider(),
        settings=_make_settings(),
        heartbeat_interval_seconds=0.01,
        pipeline_runner=tracked_failing_pipeline,
    )
    with patch("app.worker.runner.WorkerRepository", side_effect=repo_factory):
        worked = asyncio.run(worker.run_once())

    assert worked is True
    monitor_repo.update_heartbeat.assert_awaited()
    assert fail_repo.mark_failed.await_args.kwargs["error_code"] == "provider_error"
    assert worker._active_pipeline_task is None


def test_run_once_save_returning_false_does_not_call_mark_failed() -> None:
    orm = _make_claimed_orm()
    claim_repo = AsyncMock()
    claim_repo.reclaim_stale_jobs.return_value = (0, 0)
    claim_repo.claim_next_queued.return_value = orm

    persist_repo = AsyncMock()
    persist_repo.save_persisted_results.return_value = False

    async def fast_pipeline(req, *, provider, settings, budget_manager, run_timeout_seconds):
        return _make_graph_result()

    worker = AnalysisWorker(
        session_factory=_make_session_factory([MagicMock(), MagicMock()]),
        provider=FakeLLMProvider(),
        settings=_make_settings(),
        heartbeat_interval_seconds=10.0,
        pipeline_runner=fast_pipeline,
    )
    with patch("app.worker.runner.WorkerRepository", side_effect=[claim_repo, persist_repo]):
        worked = asyncio.run(worker.run_once())

    assert worked is True
    persist_repo.save_persisted_results.assert_awaited_once()
    persist_repo.mark_failed.assert_not_called()


def test_cli_main_disposes_worker_engine_on_shutdown() -> None:
    engine = MagicMock()
    engine.dispose = AsyncMock()
    worker_instance = MagicMock()
    worker_instance.run_forever = AsyncMock(side_effect=RuntimeError("boom"))

    with (
        patch("app.worker.runner.get_settings", return_value=_make_settings()),
        patch("app.worker.runner.configure_logging"),
        patch("app.worker.runner.build_provider", return_value=FakeLLMProvider()),
        patch("app.worker.runner.get_worker_session_factory", return_value=MagicMock()),
        patch("app.worker.runner.AnalysisWorker", return_value=worker_instance),
        patch("app.worker.runner.get_worker_engine", return_value=engine),
    ):
        with pytest.raises(RuntimeError, match="boom"):
            main()

    engine.dispose.assert_awaited_once()
