"""Async SQLAlchemy database engine & session factories.

IMPORTANT (RLS bypass trap):
- User request sessions use DATABASE_URL (non-privileged role) and MUST set
  the authenticated role and JWT claims per transaction in Phase 3.
- Background worker sessions use WORKER_DATABASE_URL (separate role) with
  explicit user_id ownership filters on every query.
"""

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings

_LOCAL_ENVIRONMENTS = frozenset({"local", "test"})

_request_engine: AsyncEngine | None = None
_worker_engine: AsyncEngine | None = None


def validate_database_role_separation(settings: Settings) -> None:
    """Reject identical request and worker DB identities outside local/test environments."""
    if settings.environment.strip().lower() in _LOCAL_ENVIRONMENTS:
        return
    req_raw = settings.database_url.strip()
    worker_raw = settings.worker_database_url.strip()
    if not req_raw or not worker_raw:
        return
    try:
        req_url = make_url(req_raw)
        worker_url = make_url(worker_raw)
    except (ArgumentError, ValueError) as exc:
        raise RuntimeError("Database URL configuration could not be parsed.") from exc

    req_identity = (req_url.username, req_url.host, req_url.port, req_url.database)
    worker_identity = (
        worker_url.username,
        worker_url.host,
        worker_url.port,
        worker_url.database,
    )
    if req_identity == worker_identity:
        raise RuntimeError(
            "DATABASE_URL and WORKER_DATABASE_URL must use distinct database identities "
            "outside local/test environments."
        )


def get_request_engine() -> AsyncEngine:
    global _request_engine
    if _request_engine is None:
        settings = get_settings()
        if not settings.database_url:
            raise RuntimeError("DATABASE_URL is not configured.")
        validate_database_role_separation(settings)
        _request_engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    return _request_engine


def get_worker_engine() -> AsyncEngine:
    global _worker_engine
    if _worker_engine is None:
        settings = get_settings()
        if not settings.worker_database_url:
            raise RuntimeError("WORKER_DATABASE_URL is not configured.")
        validate_database_role_separation(settings)
        _worker_engine = create_async_engine(settings.worker_database_url, pool_pre_ping=True)
    return _worker_engine


def get_request_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_request_engine(), expire_on_commit=False)


def get_worker_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_worker_engine(), expire_on_commit=False)

