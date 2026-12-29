"""Offline unit tests for ORM metadata, RLS transaction scoping, and repositories.

NOTE: Mock/compilation tests validate schema mapping, SQL structure, and
ownership filters only. Real PostgreSQL RLS enforcement and pooled connection
reset behavior require isolated PostgreSQL integration tests.
"""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Numeric
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from app.core.auth import AuthContext
from app.db.base import Base
from app.db.models import (  # noqa: F401
    AgentExecution,
    Analysis,
    AnalysisEvent,
    DecisionReportModel,
    Profile,
    Project,
    ReportEvidence,
    UsageRecord,
    UserSettings,
)
from app.db.repositories import (
    AnalysisRepository,
    ReportRepository,
    pack_analysis_request_context,
)
from app.db.rls import apply_rls_context, scoped_request_session
from app.schemas.analysis import AnalysisRequest, ClarifyingAnswer

EXPECTED_TABLES = {
    "profiles",
    "user_settings",
    "projects",
    "analyses",
    "agent_executions",
    "analysis_events",
    "decision_reports",
    "report_evidence",
    "usage_records",
}


def test_orm_metadata_registers_exact_nine_tables_and_pg_types() -> None:
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES

    analyses = Base.metadata.tables["analyses"]
    assert isinstance(analyses.c.id.type, PG_UUID)
    assert isinstance(analyses.c.context.type, JSONB)
    assert isinstance(analyses.c.agents.type, ARRAY)
    assert analyses.c.project_id.nullable is True
    assert analyses.c.created_at.type.timezone is True
    assert analyses.c.updated_at.type.timezone is True

    usage = Base.metadata.tables["usage_records"]
    assert isinstance(usage.c.cost_usd.type, Numeric)
    assert usage.c.cost_usd.type.precision == 10
    assert usage.c.cost_usd.type.scale == 6

    reports = Base.metadata.tables["decision_reports"]
    assert isinstance(reports.c.content.type, JSONB)
    assert isinstance(reports.c.quality_scores.type, JSONB)
    assert reports.c.analysis_id.unique is True


def test_composite_fk_partial_unique_index_and_check_constraints() -> None:
    analyses = Base.metadata.tables["analyses"]
    fks = [
        c
        for c in analyses.constraints
        if isinstance(c, ForeignKeyConstraint) and c.name == "fk_analyses_project_same_user"
    ]
    assert len(fks) == 1
    assert [col.name for col in fks[0].columns] == ["project_id", "user_id"]

    idx_by_name = {idx.name: idx for idx in analyses.indexes}
    idem_idx = idx_by_name["idx_analyses_idempotency"]
    assert idem_idx.unique is True
    assert "idempotency_key is not null" in str(idem_idx.dialect_options["postgresql"]["where"])

    check_names = {
        c.name for c in analyses.constraints if isinstance(c, CheckConstraint)
    }
    assert {
        "ck_analyses_question_len",
        "ck_analyses_category",
        "ck_analyses_depth",
        "ck_analyses_status",
    }.issubset(check_names)


def test_apply_rls_context_executes_parameterized_local_claims() -> None:
    session = AsyncMock()
    auth = AuthContext(user_id="user-123", email="a@example.com", session_id="sess-1")

    asyncio.run(apply_rls_context(session, auth))

    assert session.execute.await_count == 2
    first_sql = str(session.execute.await_args_list[0].args[0])
    second_call = session.execute.await_args_list[1]
    assert first_sql == "SET LOCAL ROLE authenticated"
    assert "set_config('request.jwt.claims', :claims_json, true)" in str(second_call.args[0])

    payload = json.loads(second_call.args[1]["claims_json"])
    assert payload == {
        "sub": "user-123",
        "role": "authenticated",
        "email": "a@example.com",
        "session_id": "sess-1",
    }


def test_apply_rls_context_rejects_blank_or_padded_user_id() -> None:
    session = AsyncMock()
    for bad_id in ["", "   ", " user-123 "]:
        with pytest.raises(ValueError):
            asyncio.run(apply_rls_context(session, AuthContext(user_id=bad_id)))
    assert session.execute.await_count == 0


def test_scoped_request_session_rolls_back_and_closes_on_error() -> None:
    tx_cm = AsyncMock()
    tx_cm.__aenter__.return_value = None
    tx_cm.__aexit__.return_value = False

    session = MagicMock()
    session.begin.return_value = tx_cm
    session.execute = AsyncMock(side_effect=RuntimeError("permission denied"))

    session_cm = AsyncMock()
    session_cm.__aenter__.return_value = session
    session_cm.__aexit__.return_value = False

    factory = MagicMock(return_value=session_cm)

    async def run() -> None:
        async with scoped_request_session(factory, AuthContext(user_id="user-123")):
            raise AssertionError("Should not enter body when RLS setup fails.")

    with pytest.raises(RuntimeError, match="permission denied"):
        asyncio.run(run())

    tx_cm.__aexit__.assert_awaited_once()
    session_cm.__aexit__.assert_awaited_once()


def test_analysis_repository_requires_user_id_and_bounds_pagination() -> None:
    session = AsyncMock()
    repo = AnalysisRepository(session)
    owner_id = uuid4()

    with pytest.raises(ValueError):
        asyncio.run(repo.list_for_user("   "))
    with pytest.raises(ValueError):
        asyncio.run(repo.list_for_user(owner_id, limit=0))
    with pytest.raises(ValueError):
        asyncio.run(repo.list_for_user(owner_id, limit=101))
    with pytest.raises(ValueError):
        asyncio.run(repo.list_for_user(owner_id, offset=-1))


def test_analysis_repository_forces_draft_and_scopes_queries() -> None:
    added: list[Analysis] = []
    statements: list = []

    session = MagicMock()
    session.add = lambda obj: added.append(obj)
    session.flush = AsyncMock()

    async def fake_execute(stmt):
        statements.append(stmt)
        res = MagicMock()
        res.scalar_one_or_none.return_value = None
        res.scalars.return_value.all.return_value = []
        res.rowcount = 0
        return res

    session.execute = AsyncMock(side_effect=fake_execute)
    repo = AnalysisRepository(session)
    owner_id = uuid4()
    analysis_id = uuid4()

    async def run() -> None:
        draft = await repo.create_draft(
            owner_id,
            title="Test",
            question="Should we pilot Option A before committing full budget?",
            category="business",
            depth="standard",
            agents=["planner", "research"],
            idempotency_key="idem-1",
        )
        assert draft.status == "draft"
        assert draft.user_id == owner_id
        assert added[0] is draft

        assert await repo.get_for_user(analysis_id, owner_id) is None
        assert await repo.list_for_user(owner_id, limit=10, saved=True) == []
        assert await repo.delete_for_user(analysis_id, owner_id) is False

    asyncio.run(run())
    assert len(statements) == 3
    for stmt in statements:
        sql = str(stmt.compile(dialect=postgresql.dialect()))
        assert "analyses.user_id =" in sql


def test_report_repository_establishes_analysis_ownership_on_all_reads() -> None:
    statements: list = []

    session = MagicMock()

    async def fake_execute(stmt):
        statements.append(stmt)
        res = MagicMock()
        res.scalar_one_or_none.return_value = None
        res.scalars.return_value.all.return_value = []
        return res

    session.execute = AsyncMock(side_effect=fake_execute)
    repo = ReportRepository(session)
    owner_id = uuid4()
    analysis_id = uuid4()

    async def run() -> None:
        assert await repo.get_report_for_user(analysis_id, owner_id) is None
        assert await repo.list_events_after(analysis_id, owner_id, after_seq=2, limit=50) == []
        assert await repo.list_executions_for_user(analysis_id, owner_id) == []

    asyncio.run(run())
    assert len(statements) == 3
    for stmt in statements:
        sql = str(stmt.compile(dialect=postgresql.dialect()))
        assert "JOIN analyses ON" in sql
        assert "analyses.user_id =" in sql


def test_pack_analysis_request_context_preserves_all_supplementary_fields() -> None:
    req = AnalysisRequest(
        question="Should we delay hardware purchase by one quarter for review?",
        category="business",
        depth="standard",
        context="Limited cash buffer.",
        constraints=["Stay under $50k"],
        clarifications=[ClarifyingAnswer(id="q1", text="Q2 deadline")],
        project_context="EU expansion",
    )
    packed = pack_analysis_request_context(req)
    assert packed == {
        "text": "Limited cash buffer.",
        "constraints": ["Stay under $50k"],
        "clarifications": [{"id": "q1", "text": "Q2 deadline"}],
        "project_context": "EU expansion",
    }
    assert SimpleNamespace(**packed).text == "Limited cash buffer."
