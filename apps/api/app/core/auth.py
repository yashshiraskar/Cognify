"""JWT verification boundary (Phase 3 implementation).

In Phase 3, this module verifies Supabase JWT signatures against JWKS
plus issuer, audience, and expiry, and exposes the authenticated user ID
to repositories so PostgreSQL transactions set the scoped role and JWT claims.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class AuthContext:
    user_id: str
    email: str | None = None

