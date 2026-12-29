"""Offline unit tests for Supabase-compatible JWKS JWT authentication."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jwt.exceptions import PyJWKClientError

from app.core.auth import (
    AuthContext,
    clear_jwks_client_cache,
    get_current_user,
    verify_jwt_token,
)
from app.core.config import Settings, get_settings
from app.core.errors import ApiError, register_exception_handlers


def _generate_rsa_pair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def _make_settings(**overrides) -> Settings:
    data = {
        "supabase_url": "https://example.supabase.co",
        "supabase_jwt_audience": "authenticated",
        "supabase_jwt_algorithms": "ES256,RS256",
        "supabase_jwks_cache_seconds": 300,
        "supabase_jwks_timeout_seconds": 5.0,
    }
    data.update(overrides)
    return Settings(_env_file=None, **data)


def _sign_token(
    private_key,
    *,
    sub: str | None = "user-123",
    iss: str = "https://example.supabase.co/auth/v1",
    aud: str = "authenticated",
    alg: str = "RS256",
    expires_delta: timedelta = timedelta(minutes=15),
    extra_claims: dict | None = None,
    kid: str = "test-kid-1",
) -> str:
    now = datetime.now(UTC)
    payload: dict = {
        "iss": iss,
        "aud": aud,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    if sub is not None:
        payload["sub"] = sub
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, private_key, algorithm=alg, headers={"kid": kid})


class _StubJWKClient:
    def __init__(self, public_key=None, error: Exception | None = None) -> None:
        self._public_key = public_key
        self._error = error

    def get_signing_key_from_jwt(self, _token: str):
        if self._error is not None:
            raise self._error
        return SimpleNamespace(key=self._public_key)


def _make_protected_app(settings: Settings) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.dependency_overrides[get_settings] = lambda: settings

    @app.get("/protected")
    async def protected(user: AuthContext = Depends(get_current_user)):  # noqa: B008
        return {
            "user_id": user.user_id,
            "email": user.email,
            "role": user.role,
            "session_id": user.session_id,
        }

    return app


def test_valid_signed_token_returns_auth_context() -> None:
    priv, pub = _generate_rsa_pair()
    settings = _make_settings()
    token = _sign_token(
        priv,
        extra_claims={
            "email": "user@example.com",
            "role": "authenticated",
            "session_id": "sess-1",
        },
    )
    ctx = verify_jwt_token(token, settings=settings, jwk_client=_StubJWKClient(pub))
    assert ctx == AuthContext(
        user_id="user-123",
        email="user@example.com",
        role="authenticated",
        session_id="sess-1",
    )


def test_protected_endpoint_missing_and_malformed_authorization_header() -> None:
    settings = _make_settings()
    client = TestClient(_make_protected_app(settings))

    resp_missing = client.get("/protected")
    assert resp_missing.status_code == 401
    assert resp_missing.json()["code"] == "authentication_required"

    for bad_header in ["Token abc", "Bearer", "Bearer a b", "Basic xyz"]:
        resp = client.get("/protected", headers={"Authorization": bad_header})
        assert resp.status_code == 401
        assert resp.json()["code"] == "authentication_required"


def test_malformed_jwt_rejected() -> None:
    settings = _make_settings()
    with pytest.raises(ApiError) as exc_info:
        verify_jwt_token("not-a-jwt", settings=settings, jwk_client=_StubJWKClient())
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "invalid_token"


def test_expired_token_rejected() -> None:
    priv, pub = _generate_rsa_pair()
    token = _sign_token(priv, expires_delta=timedelta(minutes=-5))
    with pytest.raises(ApiError) as exc_info:
        verify_jwt_token(token, settings=_make_settings(), jwk_client=_StubJWKClient(pub))
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "token_expired"


def test_invalid_signature_rejected() -> None:
    priv, _pub = _generate_rsa_pair()
    _other_priv, other_pub = _generate_rsa_pair()
    token = _sign_token(priv)
    with pytest.raises(ApiError) as exc_info:
        verify_jwt_token(token, settings=_make_settings(), jwk_client=_StubJWKClient(other_pub))
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "invalid_token"


def test_incorrect_issuer_and_audience_rejected() -> None:
    priv, pub = _generate_rsa_pair()
    bad_iss = _sign_token(priv, iss="https://attacker.example/auth/v1")
    with pytest.raises(ApiError) as iss_exc:
        verify_jwt_token(bad_iss, settings=_make_settings(), jwk_client=_StubJWKClient(pub))
    assert iss_exc.value.status_code == 401
    assert iss_exc.value.code == "invalid_token"

    bad_aud = _sign_token(priv, aud="wrong-audience")
    with pytest.raises(ApiError) as aud_exc:
        verify_jwt_token(bad_aud, settings=_make_settings(), jwk_client=_StubJWKClient(pub))
    assert aud_exc.value.status_code == 401
    assert aud_exc.value.code == "invalid_token"


def test_missing_or_blank_subject_rejected() -> None:
    priv, pub = _generate_rsa_pair()
    for bad_sub in [None, "", "   ", " user-123 "]:
        token = _sign_token(priv, sub=bad_sub)
        with pytest.raises(ApiError) as exc_info:
            verify_jwt_token(token, settings=_make_settings(), jwk_client=_StubJWKClient(pub))
        assert exc_info.value.status_code == 401
        assert exc_info.value.code == "invalid_token"


def test_unsupported_algorithm_rejected() -> None:
    hs_token = jwt.encode(
        {
            "sub": "user-123",
            "iss": "https://example.supabase.co/auth/v1",
            "aud": "authenticated",
            "exp": int((datetime.now(UTC) + timedelta(minutes=10)).timestamp()),
        },
        "secret-value-at-least-32-bytes-long",
        algorithm="HS256",
    )
    with pytest.raises(ApiError) as exc_info:
        verify_jwt_token(hs_token, settings=_make_settings(), jwk_client=_StubJWKClient())
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "invalid_token"


def test_jwks_retrieval_failure_fails_closed() -> None:
    priv, _pub = _generate_rsa_pair()
    token = _sign_token(priv)
    with pytest.raises(ApiError) as exc_info:
        verify_jwt_token(
            token,
            settings=_make_settings(),
            jwk_client=_StubJWKClient(error=PyJWKClientError("timeout")),
        )
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "authentication_failed"


def test_missing_or_unsafe_auth_configuration_fails_closed() -> None:
    missing = _make_settings(supabase_url="", supabase_jwt_jwks_url="", supabase_jwt_issuer="")
    with pytest.raises(ApiError) as exc_info:
        verify_jwt_token("a.b.c", settings=missing, jwk_client=_StubJWKClient())
    assert exc_info.value.status_code == 500
    assert exc_info.value.code == "auth_not_configured"

    unsafe_alg = _make_settings(supabase_jwt_algorithms="HS256")
    with pytest.raises(ApiError) as alg_exc:
        verify_jwt_token("a.b.c", settings=unsafe_alg, jwk_client=_StubJWKClient())
    assert alg_exc.value.status_code == 500
    assert alg_exc.value.code == "auth_not_configured"


def test_protected_endpoint_accepts_valid_bearer_token() -> None:
    clear_jwks_client_cache()
    priv, pub = _generate_rsa_pair()
    settings = _make_settings()
    token = _sign_token(priv, extra_claims={"email": "owner@example.com"})
    client = TestClient(_make_protected_app(settings))

    with patch("app.core.auth.get_jwks_client", return_value=_StubJWKClient(pub)):
        resp = client.get("/protected", headers={"Authorization": f"Bearer {token}"})

    assert resp.status_code == 200
    assert resp.json()["user_id"] == "user-123"
    assert resp.json()["email"] == "owner@example.com"
