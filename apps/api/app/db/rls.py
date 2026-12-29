"""Transaction-local Supabase PostgreSQL RLS context scoping.

Connection-role assumption:
- Request sessions MUST connect via `DATABASE_URL` using a non-privileged
  database role granted permission to execute `SET LOCAL ROLE authenticated`.
- If role switching or claim configuration fails, this module fails closed and
  rolls back the transaction rather than falling back to an unscoped session.
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth import AuthContext

_SET_LOCAL_ROLE_SQL = text("SET LOCAL ROLE authenticated")
_SET_JWT_CLAIMS_SQL = text("SELECT set_config('request.jwt.claims', :claims_json, true)")


def _build_rls_claims(auth: AuthContext) -> dict[str, str]:
    user_id = getattr(auth, "user_id", None)
    if not isinstance(user_id, str) or not user_id.strip() or user_id != user_id.strip():
        raise ValueError("Verified AuthContext.user_id must be a non-blank string.")

    claims: dict[str, str] = {
        "sub": user_id,
        "role": "authenticated",
    }
    if isinstance(auth.email, str) and auth.email.strip():
        claims["email"] = auth.email.strip()
    if isinstance(auth.session_id, str) and auth.session_id.strip():
        claims["session_id"] = auth.session_id.strip()
    return claims


async def apply_rls_context(session: AsyncSession, auth: AuthContext) -> None:
    """Apply transaction-local role and verified JWT claims for PostgreSQL RLS."""
    claims_json = json.dumps(_build_rls_claims(auth), ensure_ascii=True)
    await session.execute(_SET_LOCAL_ROLE_SQL)
    await session.execute(_SET_JWT_CLAIMS_SQL, {"claims_json": claims_json})


@asynccontextmanager
async def scoped_request_session(
    session_factory: async_sessionmaker[AsyncSession],
    auth: AuthContext,
) -> AsyncIterator[AsyncSession]:
    """Yield an AsyncSession bound to an explicit RLS-scoped transaction.

    PostgreSQL automatically resets `SET LOCAL` and `set_config(..., true)` on
    both commit and rollback before the connection returns to the pool.
    """
    _build_rls_claims(auth)
    async with session_factory() as session:
        async with session.begin():
            await apply_rls_context(session, auth)
            yield session
