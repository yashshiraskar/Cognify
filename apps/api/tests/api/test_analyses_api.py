"""Offline API tests for Phase 4 M3B `/v1/analyses` endpoints and SQL migration security."""

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.v1.analyses import get_analysis_session
from app.core.auth import AuthContext, get_current_user
from app.core.config import Settings, get_settings
from app.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[4]
MIGRATION_PATH = (
    REPO_ROOT
    / "supabase"
    / "migrations"
    / "20261229000002_analysis_events_and_global_spend_fn.sql"
)

VALID_BODY = {
    "question": "Should we delay our hardware purchase by one quarter to verify compliance?",
    "category": "business",
    "depth": "standard",
    "context": "Cash runway is tight.",
    "constraints": ["Under $50k upfront"],
}


def _make_row(user_id: str, *, analysis_id=None, status: str = "queued"):
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=analysis_id or uuid4(),
        user_id=user_id,
        title="Should we delay our hardware purchase?",
        question=VALID_BODY["question"],
        category="business",
        depth="standard",
        agents=[
            "planner",
            "research",
            "financial",
            "strategist",
            "devils_advocate",
            "judge",
            "verifier",
        ],
        context={"text": "Cash runway is tight."},
        status=status,
        degraded=False,
        is_saved=False,
        attempt=0,
        project_id=None,
        started_at=None,
        completed_at=None,
        error_code=None,
        created_at=now,
        updated_at=now,
    )


def _make_client(user_id: str, session, *, settings: Settings | None = None) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: AuthContext(user_id=user_id)

    async def _override_session():
        yield session

    app.dependency_overrides[get_analysis_session] = _override_session
    if settings is not None:
        app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)


def _make_session_with_savepoint():
    savepoint = AsyncMock()
    savepoint.__aenter__.return_value = None
    savepoint.__aexit__.return_value = False
    added: list = []
    session = MagicMock()
    session.begin_nested.return_value = savepoint
    session.add = lambda obj: added.append(obj)

    async def _flush():
        for obj in added:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()

    session.flush = AsyncMock(side_effect=_flush)
    return session


def test_migration_security_definer_and_triggers() -> None:
    sql = MIGRATION_PATH.read_text(encoding="utf-8")
    assert "security definer" in sql
    assert "set search_path = ''" in sql
    assert "revoke all on function public.get_global_daily_spend_state() from public, anon;" in sql
    assert (
        "grant execute on function public.get_global_daily_spend_state() "
        "to authenticated;"
    ) in sql
    assert "trg_analyses_emit_queued_event" in sql
    assert "on conflict (analysis_id, seq) do nothing" in sql
    assert "trg_analyses_emit_cancelled_event" in sql
    assert "old.status is distinct from 'cancelled' and new.status = 'cancelled'" in sql
    assert (
        "revoke all on function public.emit_analysis_queued_event() "
        "from public, anon, authenticated;"
    ) in sql


def test_public_health_and_agents_remain_open_while_analyses_require_auth() -> None:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None,
        supabase_url="https://example.supabase.co",
    )
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    assert client.get("/v1/agents").status_code == 200
    assert client.post("/v1/analyses", json=VALID_BODY).status_code == 401
    assert client.get("/v1/analyses").status_code == 401
    assert client.get(f"/v1/analyses/{uuid4()}").status_code == 401
    assert client.post(f"/v1/analyses/{uuid4()}/cancel").status_code == 401


def test_post_analyses_creates_queued_202_and_replays_200() -> None:
    user_id = str(uuid4())
    existing = _make_row(user_id, status="queued")

    session_new = _make_session_with_savepoint()
    r_idemp = MagicMock(scalar_one_or_none=MagicMock(return_value=None))
    r_lock1 = MagicMock()
    r_lock2 = MagicMock()
    r_count = MagicMock(scalar_one=MagicMock(return_value=1))
    r_spend = MagicMock(one=MagicMock(return_value=(Decimal("0.20"), 1)))
    session_new.execute = AsyncMock(side_effect=[r_idemp, r_lock1, r_lock2, r_count, r_spend])

    client_new = _make_client(user_id, session_new)
    resp = client_new.post(
        "/v1/analyses",
        json=VALID_BODY,
        headers={"Idempotency-Key": "idem-new-1"},
    )
    assert resp.status_code == 202
    assert resp.json()["status"] == "queued"
    assert resp.json()["idempotent_replay"] is False
    assert session_new.execute.await_count == 5

    session_replay = _make_session_with_savepoint()
    session_replay.execute = AsyncMock(
        return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=existing))
    )
    client_replay = _make_client(user_id, session_replay)
    replay = client_replay.post(
        "/v1/analyses",
        json=VALID_BODY,
        headers={"Idempotency-Key": "idem-new-1"},
    )
    assert replay.status_code == 200
    assert replay.json()["id"] == str(existing.id)
    assert replay.json()["idempotent_replay"] is True


def test_post_analyses_enforces_required_agents_422_and_quota_429() -> None:
    user_id = str(uuid4())
    session = _make_session_with_savepoint()
    client = _make_client(user_id, session)

    bad_agents = {**VALID_BODY, "enabled_agents": ["planner", "research"]}
    r_422 = client.post("/v1/analyses", json=bad_agents)
    assert r_422.status_code == 422
    assert r_422.json()["code"] == "required_agents_missing"

    r_lock1 = MagicMock()
    r_lock2 = MagicMock()
    r_count = MagicMock(scalar_one=MagicMock(return_value=10))
    r_spend = MagicMock(one=MagicMock(return_value=(Decimal("0.00"), 0)))
    session.execute = AsyncMock(side_effect=[r_lock1, r_lock2, r_count, r_spend])

    r_429 = client.post("/v1/analyses", json=VALID_BODY)
    assert r_429.status_code == 429
    assert r_429.json()["code"] == "daily_limit_reached"


def test_get_list_and_detail_enforce_bounds_and_404() -> None:
    user_id = str(uuid4())
    row = _make_row(user_id)
    session = _make_session_with_savepoint()

    list_res = MagicMock()
    list_res.scalars.return_value.all.return_value = [row]
    get_res = MagicMock(scalar_one_or_none=MagicMock(return_value=None))
    session.execute = AsyncMock(side_effect=[list_res, get_res])

    client = _make_client(user_id, session)
    r_list = client.get("/v1/analyses?limit=10&offset=0&status=queued")
    assert r_list.status_code == 200
    assert len(r_list.json()["items"]) == 1
    assert r_list.json()["items"][0]["id"] == str(row.id)

    assert client.get("/v1/analyses?limit=101").status_code == 422

    r_missing = client.get(f"/v1/analyses/{uuid4()}")
    assert r_missing.status_code == 404
    assert r_missing.json()["code"] == "analysis_not_found"


def test_cancel_endpoint_returns_200_404_and_409() -> None:
    user_id = str(uuid4())
    aid = uuid4()
    queued_row = _make_row(user_id, analysis_id=aid, status="queued")
    cancelled_row = _make_row(user_id, analysis_id=aid, status="cancelled")
    completed_row = _make_row(user_id, analysis_id=aid, status="completed")

    session = _make_session_with_savepoint()
    session.execute = AsyncMock(
        side_effect=[
            MagicMock(scalar_one_or_none=MagicMock(return_value=queued_row)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=cancelled_row)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=completed_row)),
        ]
    )
    client = _make_client(user_id, session)

    r_ok = client.post(f"/v1/analyses/{aid}/cancel")
    assert r_ok.status_code == 200
    assert r_ok.json() == {"id": str(aid), "status": "cancelled"}

    r_404 = client.post(f"/v1/analyses/{uuid4()}/cancel")
    assert r_404.status_code == 404

    r_409 = client.post(f"/v1/analyses/{aid}/cancel")
    assert r_409.status_code == 409
    assert r_409.json()["code"] == "invalid_state_transition"
