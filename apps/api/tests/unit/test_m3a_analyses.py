"""Offline unit tests for Phase 4 M3A DTOs, RLS migration, repositories, and service."""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.agents.runner import GraphRunResult
from app.core.auth import AuthContext
from app.core.errors import ApiError
from app.db.repositories.worker import WorkerRepository
from app.schemas.analysis import AnalysisRequest, ClarifyingAnswer
from app.schemas.evidence import EvidenceItem
from app.schemas.report import ConfidenceBreakdown, DecisionReport, StrategyOption
from app.schemas.usage import BudgetSummary
from app.services.analyses import (
    AnalysisService,
    check_daily_limits,
    derive_analysis_title,
    map_graph_result_to_persistence,
    validate_enabled_agents,
)

REPO_ROOT = Path(__file__).resolve().parents[4]
MIGRATION_PATH = (
    REPO_ROOT / "supabase" / "migrations" / "20261229000001_analyses_enqueue_cancel_rls.sql"
)


def _make_request(**overrides) -> AnalysisRequest:
    data = {
        "question": "Should we delay our hardware purchase by one quarter to verify compliance?",
        "category": "business",
        "depth": "standard",
        "context": "Cash runway is tight.",
        "constraints": ["Under $50k upfront"],
        "clarifications": [ClarifyingAnswer(id="q1", text="Q2 launch target")],
        "project_context": "EU launch",
    }
    data.update(overrides)
    return AnalysisRequest(**data)


def test_rls_migration_policies_and_column_guard_present() -> None:
    sql = MIGRATION_PATH.read_text(encoding="utf-8")
    assert "analyses_owner_insert_queued" in sql
    assert "status = 'queued'" in sql
    assert "analyses_owner_cancel" in sql
    assert "status in ('draft', 'queued', 'running')" in sql
    assert "status = 'cancelled'" in sql
    assert "enforce_owner_cancel_columns" in sql
    assert "current_user = 'authenticated'" in sql


def test_derive_title_and_validate_enabled_agents() -> None:
    short = "Should we pilot SSO first?"
    assert derive_analysis_title(short) == short
    long_title = derive_analysis_title("word " * 40, max_length=40)
    assert len(long_title) <= 40
    assert long_title.endswith("…")

    with pytest.raises(ApiError) as missing_exc:
        validate_enabled_agents("standard", ["planner", "research"])
    assert missing_exc.value.status_code == 422
    assert missing_exc.value.code == "required_agents_missing"

    with pytest.raises(ApiError) as unknown_exc:
        validate_enabled_agents("quick", ["planner", "research", "strategist", "judge", "bogus"])
    assert unknown_exc.value.status_code == 422
    assert unknown_exc.value.code == "invalid_agents"


def test_check_daily_limits_distinguishes_actual_and_reserved_spend() -> None:
    breakdown = check_daily_limits(
        user_runs_today=2,
        daily_run_limit=10,
        recorded_spend_today_usd=Decimal("1.50"),
        inflight_runs_count=3,
        run_cost_cap_usd=0.50,
        global_daily_spend_usd=10.00,
    )
    assert breakdown["recorded_spend_usd"] == Decimal("1.50")
    assert breakdown["reserved_inflight_usd"] == Decimal("1.50")
    assert breakdown["projected_with_new_run_usd"] == Decimal("3.50")

    with pytest.raises(ApiError) as quota_exc:
        check_daily_limits(
            user_runs_today=10,
            daily_run_limit=10,
            recorded_spend_today_usd=Decimal("0"),
            inflight_runs_count=0,
            run_cost_cap_usd=0.50,
            global_daily_spend_usd=10.00,
        )
    assert quota_exc.value.status_code == 429
    assert quota_exc.value.code == "daily_limit_reached"

    with pytest.raises(ApiError) as spend_exc:
        check_daily_limits(
            user_runs_today=1,
            daily_run_limit=10,
            recorded_spend_today_usd=Decimal("9.00"),
            inflight_runs_count=2,
            run_cost_cap_usd=0.50,
            global_daily_spend_usd=10.00,
        )
    assert spend_exc.value.status_code == 429
    assert spend_exc.value.code == "global_spend_limit_reached"


def _make_shared_session_mocks():
    savepoint_cm = AsyncMock()
    savepoint_cm.__aenter__.return_value = None
    savepoint_cm.__aexit__.return_value = False

    session = MagicMock()
    session.begin_nested.return_value = savepoint_cm

    analysis_repo = AsyncMock()
    analysis_repo.session = session
    worker_repo = AsyncMock()
    worker_repo.session = session
    return session, savepoint_cm, analysis_repo, worker_repo


def test_submit_analysis_idempotency_replay_returns_200_without_creating() -> None:
    user_id = str(uuid4())
    existing = SimpleNamespace(
        id=uuid4(),
        status="queued",
        created_at=datetime.now(UTC),
    )
    _session, _sp, analysis_repo, worker_repo = _make_shared_session_mocks()
    analysis_repo.get_by_idempotency_key_for_user.return_value = existing
    service = AnalysisService(analysis_repo, worker_repo)

    resp, status_code = asyncio.run(
        service.submit_analysis(
            _make_request(),
            AuthContext(user_id=user_id),
            idempotency_key="idem-123",
        )
    )
    assert status_code == 200
    assert resp.id == existing.id
    assert resp.idempotent_replay is True
    analysis_repo.create_queued.assert_not_awaited()
    worker_repo.acquire_global_spend_lock.assert_not_awaited()


def test_submit_analysis_handles_concurrent_idempotency_conflict_and_locks() -> None:
    user_id = str(uuid4())
    winner = SimpleNamespace(
        id=uuid4(),
        status="queued",
        created_at=datetime.now(UTC),
    )
    _session, savepoint_cm, analysis_repo, worker_repo = _make_shared_session_mocks()
    analysis_repo.get_by_idempotency_key_for_user.side_effect = [None, winner]
    analysis_repo.create_queued.side_effect = IntegrityError(
        "dup",
        {},
        Exception("duplicate key violates unique constraint idx_analyses_idempotency"),
    )

    worker_repo.count_user_runs_today.return_value = 0
    worker_repo.sum_global_spend_today.return_value = Decimal("0.00")
    worker_repo.count_inflight_runs.return_value = 0

    service = AnalysisService(analysis_repo, worker_repo)
    resp, status_code = asyncio.run(
        service.submit_analysis(
            _make_request(),
            AuthContext(user_id=user_id),
            idempotency_key="idem-race",
        )
    )
    assert status_code == 200
    assert resp.id == winner.id
    assert resp.idempotent_replay is True
    savepoint_cm.__aenter__.assert_awaited_once()
    savepoint_cm.__aexit__.assert_awaited_once()
    assert analysis_repo.get_by_idempotency_key_for_user.await_count == 2
    worker_repo.acquire_global_spend_lock.assert_awaited_once()
    worker_repo.acquire_user_quota_lock.assert_awaited_once()


def test_submit_analysis_reraises_unrelated_integrity_error() -> None:
    user_id = str(uuid4())
    _session, savepoint_cm, analysis_repo, worker_repo = _make_shared_session_mocks()
    analysis_repo.get_by_idempotency_key_for_user.return_value = None
    analysis_repo.create_queued.side_effect = IntegrityError(
        "fk",
        {},
        Exception("violates foreign key constraint fk_analyses_project_same_user"),
    )
    worker_repo.count_user_runs_today.return_value = 0
    worker_repo.sum_global_spend_today.return_value = Decimal("0.00")
    worker_repo.count_inflight_runs.return_value = 0

    service = AnalysisService(analysis_repo, worker_repo)
    with pytest.raises(IntegrityError):
        asyncio.run(
            service.submit_analysis(
                _make_request(),
                AuthContext(user_id=user_id),
                idempotency_key="idem-fk",
            )
        )
    savepoint_cm.__aexit__.assert_awaited_once()


def test_analysis_service_rejects_mismatched_sessions() -> None:
    repo_a = MagicMock()
    repo_a.session = object()
    repo_b = MagicMock()
    repo_b.session = object()

    with pytest.raises(ValueError, match="same AsyncSession"):
        AnalysisService(repo_a, repo_b)

    shared_session = MagicMock()
    svc = AnalysisService.from_session(shared_session)
    assert svc._analysis_repo.session is shared_session
    assert svc._worker_repo is not None
    assert svc._worker_repo.session is shared_session


def test_worker_save_and_fail_preserve_usage_when_cancelled_wins() -> None:
    added = []
    executed_sql: list[str] = []

    session = MagicMock()
    session.add = lambda obj: added.append(obj)
    session.flush = AsyncMock()

    async def fake_execute(stmt):
        executed_sql.append(str(stmt))
        res = MagicMock()
        res.rowcount = 0
        return res

    session.execute = AsyncMock(side_effect=fake_execute)
    repo = WorkerRepository(session)
    aid = uuid4()
    uid = uuid4()
    usage_row = {
        "kind": "llm",
        "model": "m1",
        "tokens_in": 100,
        "tokens_out": 50,
        "cost_usd": Decimal("0.01"),
        "latency_ms": 200,
    }

    async def run() -> None:
        saved = await repo.save_persisted_results(
            analysis_id=aid,
            user_id=uid,
            degraded=False,
            report_payload={},
            confidence_level="low",
            schema_version=1,
            evidence_rows=[],
            execution_rows=[],
            usage_rows=[usage_row],
        )
        assert saved is False
        failed = await repo.mark_failed(
            analysis_id=aid,
            user_id=uid,
            error_code="provider_error",
            usage_rows=[usage_row],
        )
        assert failed is False

    asyncio.run(run())
    assert len(added) == 2
    assert all(type(obj).__name__ == "UsageRecord" for obj in added)
    assert len(executed_sql) == 2
    assert "status = 'running'" in executed_sql[0] or "analyses.status =" in executed_sql[0]
    assert "status = 'running'" in executed_sql[1] or "analyses.status =" in executed_sql[1]


def test_submit_analysis_creates_new_queued_and_returns_202() -> None:
    user_id = str(uuid4())
    created = SimpleNamespace(
        id=uuid4(),
        status="queued",
        created_at=datetime.now(UTC),
    )
    _session, savepoint_cm, analysis_repo, worker_repo = _make_shared_session_mocks()
    analysis_repo.get_by_idempotency_key_for_user.return_value = None
    analysis_repo.create_queued.return_value = created

    worker_repo.count_user_runs_today.return_value = 1
    worker_repo.sum_global_spend_today.return_value = Decimal("0.20")
    worker_repo.count_inflight_runs.return_value = 1

    service = AnalysisService(analysis_repo, worker_repo)
    resp, status_code = asyncio.run(
        service.submit_analysis(
            _make_request(),
            AuthContext(user_id=user_id),
            idempotency_key="idem-new",
        )
    )
    assert status_code == 202
    assert resp.id == created.id
    assert resp.status == "queued"
    assert resp.idempotent_replay is False
    savepoint_cm.__aenter__.assert_awaited_once()
    kwargs = analysis_repo.create_queued.await_args.kwargs
    assert kwargs["context"] == {
        "text": "Cash runway is tight.",
        "constraints": ["Under $50k upfront"],
        "clarifications": [{"id": "q1", "text": "Q2 launch target"}],
        "project_context": "EU launch",
    }


def test_cancel_analysis_enforces_404_and_409() -> None:
    user_id = str(uuid4())
    analysis_id = uuid4()

    missing_repo = AsyncMock()
    missing_repo.get_for_user.return_value = None
    with pytest.raises(ApiError) as not_found:
        asyncio.run(
            AnalysisService(missing_repo).cancel_analysis(
                analysis_id,
                AuthContext(user_id=user_id),
            )
        )
    assert not_found.value.status_code == 404

    done_repo = AsyncMock()
    done_repo.get_for_user.return_value = SimpleNamespace(id=analysis_id, status="completed")
    with pytest.raises(ApiError) as conflict:
        asyncio.run(
            AnalysisService(done_repo).cancel_analysis(
                analysis_id,
                AuthContext(user_id=user_id),
            )
        )
    assert conflict.value.status_code == 409


def test_worker_repository_acquires_advisory_locks() -> None:
    session = AsyncMock()
    repo = WorkerRepository(session)
    owner_id = uuid4()

    async def run() -> None:
        await repo.acquire_global_spend_lock()
        await repo.acquire_user_quota_lock(owner_id)

    asyncio.run(run())
    assert "pg_advisory_xact_lock" in str(session.execute.await_args_list[0].args[0])
    assert "pg_advisory_xact_lock" in str(session.execute.await_args_list[1].args[0])
    assert str(owner_id) in session.execute.await_args_list[1].args[1]["lock_key"]


def test_map_graph_result_to_persistence_counts_thinking_tokens() -> None:
    report = DecisionReport(
        summary="Summary text here.",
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
    result = GraphRunResult(
        report=report,
        raw_judge_json="{}",
        raw_invented_citations=[],
        execution_log=[
            {"agent_key": "planner", "model": "m1", "prompt_version": "p1", "status": "succeeded"},
            {"agent_key": "revision", "model": "m2", "prompt_version": "r2", "status": "succeeded"},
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
        usage_records=[
            {
                "model": "m1",
                "tokens": {"input_tokens": 100, "output_tokens": 50, "thinking_tokens": 25},
                "actual_cost_usd": 0.012345,
                "latency_ms": 450,
            }
        ],
    )
    mapped = map_graph_result_to_persistence(result)
    assert mapped["confidence_level"] == "medium"
    assert mapped["usage_rows"][0]["tokens_in"] == 100
    assert mapped["usage_rows"][0]["tokens_out"] == 75
    assert mapped["usage_rows"][0]["cost_usd"] == Decimal("0.012345")
    assert mapped["execution_rows"][1]["round"] == 1
    assert mapped["evidence_rows"][0]["url"] == ""
