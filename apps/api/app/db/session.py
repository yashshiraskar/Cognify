"""Async SQLAlchemy database engine & session factories.

IMPORTANT (RLS bypass trap):
- User request sessions use DATABASE_URL (non-privileged role) and MUST set
  the authenticated role and JWT claims per transaction in Phase 3.
- Background worker sessions use WORKER_DATABASE_URL (separate role) with
  explicit user_id ownership filters on every query.
"""

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

_request_engine: AsyncEngine | None = None
_worker_engine: AsyncEngine | None = None


def get_request_engine() -> AsyncEngine:
    global _request_engine
    if _request_engine is None:
        settings = get_settings()
        if not settings.database_url:
            raise RuntimeError("DATABASE_URL is not configured.")
        _request_engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    return _request_engine


def get_worker_engine() -> AsyncEngine:
    global _worker_engine
    if _worker_engine is None:
        settings = get_settings()
        if not settings.worker_database_url:
            raise RuntimeError("WORKER_DATABASE_URL is not configured.")
        _worker_engine = create_async_engine(settings.worker_database_url, pool_pre_ping=True)
    return _worker_engine


def get_request_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_request_engine(), expire_on_commit=False)


def get_worker_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_worker_engine(), expire_on_commit=False)

