"""Supabase-compatible JWKS JWT verification and FastAPI auth dependency."""

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import jwt
from fastapi import Depends, Header
from jwt import PyJWKClient
from jwt.exceptions import (
    ExpiredSignatureError,
    InvalidAlgorithmError,
    InvalidAudienceError,
    InvalidIssuerError,
    InvalidSignatureError,
    InvalidTokenError,
    PyJWKClientError,
)

from app.core.config import Settings, get_settings
from app.core.errors import ApiError

_DISALLOWED_ALGORITHMS = frozenset({"NONE", "HS256", "HS384", "HS512"})


@dataclass(frozen=True)
class AuthContext:
    user_id: str
    email: str | None = None
    role: str | None = None
    session_id: str | None = None


@dataclass(frozen=True)
class ResolvedAuthConfig:
    jwks_url: str
    issuer: str
    audience: str
    algorithms: tuple[str, ...]
    cache_seconds: int
    timeout_seconds: float


def resolve_auth_config(settings: Settings) -> ResolvedAuthConfig:
    """Resolve and validate JWT verification config; fail closed if incomplete or unsafe."""
    jwks_url = settings.resolved_jwks_url
    issuer = settings.resolved_jwt_issuer
    audience = settings.supabase_jwt_audience.strip()
    algorithms = tuple(settings.jwt_allowed_algorithms)

    if not jwks_url or not issuer or not audience or not algorithms:
        raise ApiError(
            status_code=500,
            code="auth_not_configured",
            message="Authentication verification is not configured.",
        )

    if any(alg in _DISALLOWED_ALGORITHMS for alg in algorithms):
        raise ApiError(
            status_code=500,
            code="auth_not_configured",
            message="Authentication signing algorithm configuration is unsafe.",
        )

    return ResolvedAuthConfig(
        jwks_url=jwks_url,
        issuer=issuer,
        audience=audience,
        algorithms=algorithms,
        cache_seconds=settings.supabase_jwks_cache_seconds,
        timeout_seconds=settings.supabase_jwks_timeout_seconds,
    )


@lru_cache(maxsize=4)
def get_jwks_client(
    jwks_url: str,
    cache_seconds: int,
    timeout_seconds: float,
) -> PyJWKClient:
    """Return a cached PyJWKClient with bounded lifespan and HTTP timeout."""
    return PyJWKClient(
        jwks_url,
        cache_jwk_set=True,
        lifespan=cache_seconds,
        timeout=timeout_seconds,
    )


def clear_jwks_client_cache() -> None:
    """Clear the cached JWKS clients (used by automated tests)."""
    get_jwks_client.cache_clear()


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise ApiError(
            status_code=401,
            code="authentication_required",
            message="Missing Authorization header.",
        )
    parts = authorization.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise ApiError(
            status_code=401,
            code="authentication_required",
            message="Malformed Authorization header.",
        )
    return parts[1]


def verify_jwt_token(
    token: str,
    *,
    settings: Settings | None = None,
    jwk_client: Any = None,
) -> AuthContext:
    """Verify a Supabase JWT against configured JWKS, issuer, audience, and expiry."""
    cfg = settings or get_settings()
    auth_cfg = resolve_auth_config(cfg)

    try:
        header = jwt.get_unverified_header(token)
    except InvalidTokenError as exc:
        raise ApiError(
            status_code=401,
            code="invalid_token",
            message="Malformed authentication token.",
        ) from exc

    alg = header.get("alg")
    if not isinstance(alg, str) or alg.upper() not in auth_cfg.algorithms:
        raise ApiError(
            status_code=401,
            code="invalid_token",
            message="Unsupported token signing algorithm.",
        )

    client = jwk_client or get_jwks_client(
        auth_cfg.jwks_url,
        auth_cfg.cache_seconds,
        auth_cfg.timeout_seconds,
    )
    try:
        signing_key = client.get_signing_key_from_jwt(token)
    except PyJWKClientError as exc:
        raise ApiError(
            status_code=401,
            code="authentication_failed",
            message="Unable to verify authentication token.",
        ) from exc
    except Exception as exc:
        raise ApiError(
            status_code=401,
            code="authentication_failed",
            message="Unable to verify authentication token.",
        ) from exc

    try:
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=list(auth_cfg.algorithms),
            issuer=auth_cfg.issuer,
            audience=auth_cfg.audience,
            options={"require": ["exp", "sub", "iss", "aud"]},
        )
    except ExpiredSignatureError as exc:
        raise ApiError(
            status_code=401,
            code="token_expired",
            message="Authentication token has expired.",
        ) from exc
    except (
        InvalidSignatureError,
        InvalidIssuerError,
        InvalidAudienceError,
        InvalidAlgorithmError,
        InvalidTokenError,
    ) as exc:
        raise ApiError(
            status_code=401,
            code="invalid_token",
            message="Invalid authentication token.",
        ) from exc

    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub.strip() or sub != sub.strip():
        raise ApiError(
            status_code=401,
            code="invalid_token",
            message="Authentication token is missing a valid subject.",
        )

    email = claims.get("email") if isinstance(claims.get("email"), str) else None
    role = claims.get("role") if isinstance(claims.get("role"), str) else None
    session_id = claims.get("session_id") if isinstance(claims.get("session_id"), str) else None

    return AuthContext(
        user_id=sub,
        email=email,
        role=role,
        session_id=session_id,
    )


def get_current_user(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AuthContext:
    """FastAPI dependency returning verified AuthContext for protected routes."""
    token = _extract_bearer_token(authorization)
    return verify_jwt_token(token, settings=settings)
