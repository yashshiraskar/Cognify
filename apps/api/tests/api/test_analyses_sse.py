"""Focused offline tests for authenticated SSE GET /v1/analyses/{id}/events."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx

from app.api.v1 import analyses as analyses_module
from app.api.v1.analyses import get_analysis_session_factory
from app.core.auth import AuthContext, get_current_user
from app.core.config import Settings, get_settings
from app.main import create_app


def _make_event(seq: int, event_type: str, payload: dict):
    return SimpleNamespace(seq=seq, type=event_type, payload=payload)


def _make_test_app(
    user_id: str,
    session_tracker: list[str],
    *,
    exists: bool = True,
    status: str = "running",
    polls=None,
):
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None,
        supabase_url="https://example.supabase.co",
    )
    app.dependency_overrides[get_current_user] = lambda: AuthContext(user_id=user_id)
    app.dependency_overrides[get_analysis_session_factory] = lambda: object()

    poll_index = 0
    poll_batches = polls if polls is not None else [[]]

    @asynccontextmanager
    async def _fake_scoped(_sf, _auth):
        session_tracker.append("open")
        try:
            yield object()
        finally:
            session_tracker.append("close")

    class _FakeAnalysisRepo:
        def __init__(self, _session):
            pass

        async def get_for_user(self, analysis_id, owner_id):
            if not exists:
                return None
            return SimpleNamespace(id=analysis_id, user_id=owner_id, status=status)

    class _FakeReportRepo:
        def __init__(self, _session):
            pass

        async def list_events_after(self, analysis_id, owner_id, *, after_seq=0, limit=200):
            nonlocal poll_index
            batch = poll_batches[min(poll_index, len(poll_batches) - 1)]
            poll_index += 1
            return [e for e in batch if e.seq > after_seq]

    return app, _fake_scoped, _FakeAnalysisRepo, _FakeReportRepo


def test_sse_requires_auth_and_rejects_other_user_or_bad_seq() -> None:
    async def _run() -> None:
        aid = uuid4()
        pub_app = create_app()
        pub_app.dependency_overrides[get_settings] = lambda: Settings(
            _env_file=None,
            supabase_url="https://example.supabase.co",
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=pub_app), base_url="http://test"
        ) as client:
            assert (await client.get(f"/v1/analyses/{aid}/events")).status_code == 401

        tracker: list[str] = []
        app, fake_scoped, fake_arepo, fake_rrepo = _make_test_app(
            str(uuid4()), tracker, exists=False
        )
        with (
            patch.object(analyses_module, "scoped_request_session", fake_scoped),
            patch.object(analyses_module, "AnalysisRepository", fake_arepo),
            patch.object(analyses_module, "ReportRepository", fake_rrepo),
        ):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                assert (await client.get(f"/v1/analyses/{aid}/events")).status_code == 404
                for bad_header in ("abc", "-1", "  "):
                    resp = await client.get(
                        f"/v1/analyses/{aid}/events",
                        headers={"Last-Event-ID": bad_header},
                    )
                    assert resp.status_code == 422
                assert (
                    await client.get(f"/v1/analyses/{aid}/events?after_seq=-5")
                ).status_code == 422

    asyncio.run(_run())


def test_sse_streams_ordered_events_replay_and_releases_sessions() -> None:
    async def _run() -> None:
        aid = uuid4()
        tracker: list[str] = []
        batch_1 = [
            _make_event(1, "run.status", {"status": "queued"}),
            _make_event(2, "report.ready", {"analysis_id": str(aid), "confidence": "medium"}),
        ]
        batch_2 = [
            _make_event(3, "run.status", {"status": "completed", "degraded": False}),
        ]
        app, fake_scoped, fake_arepo, fake_rrepo = _make_test_app(
            str(uuid4()), tracker, polls=[batch_1, batch_2]
        )
        with (
            patch.object(analyses_module, "scoped_request_session", fake_scoped),
            patch.object(analyses_module, "AnalysisRepository", fake_arepo),
            patch.object(analyses_module, "ReportRepository", fake_rrepo),
            patch.object(analyses_module, "SSE_POLL_INTERVAL_SECONDS", 0.001),
        ):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get(
                    f"/v1/analyses/{aid}/events",
                    headers={"Last-Event-ID": "1"},
                )
                assert resp.status_code == 200
                assert resp.headers["content-type"].startswith("text/event-stream")
                body = resp.text
                assert "id: 1\n" not in body
                assert (
                    f'id: 2\nevent: report.ready\n'
                    f'data: {{"analysis_id":"{aid}","confidence":"medium"}}\n\n'
                ) in body
                assert (
                    'id: 3\nevent: run.status\n'
                    'data: {"status":"completed","degraded":false}\n\n'
                ) in body
                assert tracker == ["open", "close", "open", "close", "open", "close"]

    asyncio.run(_run())


def test_sse_after_seq_terminal_failed_and_cancelled_close_stream() -> None:
    async def _run() -> None:
        aid = uuid4()
        for terminal_events in (
            [
                _make_event(1, "run.status", {"status": "queued"}),
                _make_event(2, "run.failed", {"error_code": "provider_error"}),
                _make_event(3, "run.status", {"status": "failed", "error_code": "provider_error"}),
            ],
            [
                _make_event(1, "run.status", {"status": "queued"}),
                _make_event(2, "run.status", {"status": "cancelled"}),
            ],
        ):
            tracker: list[str] = []
            app, fake_scoped, fake_arepo, fake_rrepo = _make_test_app(
                str(uuid4()), tracker, polls=[terminal_events]
            )
            with (
                patch.object(analyses_module, "scoped_request_session", fake_scoped),
                patch.object(analyses_module, "AnalysisRepository", fake_arepo),
                patch.object(analyses_module, "ReportRepository", fake_rrepo),
            ):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://test"
                ) as client:
                    resp = await client.get(f"/v1/analyses/{aid}/events?after_seq=1")
                    assert resp.status_code == 200
                    assert "id: 1\n" not in resp.text
                    assert "id: 2\n" in resp.text

    asyncio.run(_run())


def test_sse_emits_heartbeat_and_stops_on_disconnect() -> None:
    async def _run() -> None:
        aid = uuid4()
        tracker: list[str] = []
        app, fake_scoped, fake_arepo, fake_rrepo = _make_test_app(
            str(uuid4()), tracker, polls=[[]]
        )
        disconnect_mock = AsyncMock(side_effect=[False, False, True])
        with (
            patch.object(analyses_module, "scoped_request_session", fake_scoped),
            patch.object(analyses_module, "AnalysisRepository", fake_arepo),
            patch.object(analyses_module, "ReportRepository", fake_rrepo),
            patch.object(analyses_module, "SSE_POLL_INTERVAL_SECONDS", 0.001),
            patch.object(analyses_module, "SSE_HEARTBEAT_INTERVAL_SECONDS", 0.0),
            patch("starlette.requests.Request.is_disconnected", disconnect_mock),
        ):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get(f"/v1/analyses/{aid}/events")
                assert resp.status_code == 200
                assert ": heartbeat\n\n" in resp.text
                assert tracker == ["open", "close", "open", "close"]

    asyncio.run(_run())


def test_sse_closes_cleanly_when_replaying_at_or_past_terminal_seq() -> None:
    async def _run() -> None:
        aid = uuid4()
        for terminal_status in ("completed", "failed", "cancelled"):
            terminal_events = [
                _make_event(1, "run.status", {"status": "queued"}),
                _make_event(2, "run.status", {"status": terminal_status}),
            ]
            for last_event_id in ("2", "99"):
                tracker: list[str] = []
                app, fake_scoped, fake_arepo, fake_rrepo = _make_test_app(
                    str(uuid4()),
                    tracker,
                    status=terminal_status,
                    polls=[terminal_events],
                )
                with (
                    patch.object(analyses_module, "scoped_request_session", fake_scoped),
                    patch.object(analyses_module, "AnalysisRepository", fake_arepo),
                    patch.object(analyses_module, "ReportRepository", fake_rrepo),
                    patch.object(analyses_module, "SSE_HEARTBEAT_INTERVAL_SECONDS", 0.0),
                ):
                    async with httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=app), base_url="http://test"
                    ) as client:
                        resp = await client.get(
                            f"/v1/analyses/{aid}/events",
                            headers={"Last-Event-ID": last_event_id},
                        )
                        assert resp.status_code == 200
                        assert resp.text == ""
                        assert tracker == ["open", "close", "open", "close"]

    asyncio.run(_run())
