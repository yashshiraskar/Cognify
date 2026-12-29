from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Backend-only application configuration loaded from environment variables.

    Secrets in this class must never be serialized to API responses or exposed to apps/web.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = Field(default="local")
    app_name: str = Field(default="Cognify API")
    app_version: str = Field(default="0.1.0")
    log_level: str = Field(default="INFO")

    # Database URLs (server-only; never expose)
    # Request role enforces RLS per transaction via JWT claims.
    database_url: str = Field(default="")
    # Worker role is separate and applies explicit ownership filters.
    worker_database_url: str = Field(default="")

    # Supabase Auth & Admin (server-only)
    supabase_url: str = Field(default="")
    supabase_secret_key: str = Field(default="")
    supabase_jwt_jwks_url: str = Field(default="")
    supabase_jwt_issuer: str = Field(default="")
    supabase_jwt_audience: str = Field(default="authenticated")
    supabase_jwt_algorithms: str = Field(default="ES256,RS256")
    supabase_jwks_cache_seconds: int = Field(default=300, ge=30, le=86400)
    supabase_jwks_timeout_seconds: float = Field(default=5.0, ge=0.5, le=30.0)

    # LLM & Search providers (backend-only; live search deferred to Phase 6)
    llm_provider: str = Field(default="gemini")
    llm_api_key: str = Field(default="")
    llm_api_version: str = Field(default="v1")
    llm_model_planner: str = Field(default="gemini-3.5-flash-lite")
    llm_model_default: str = Field(default="gemini-3.8-flash")
    llm_model_eval: str = Field(default="gemini-3.8-flash")
    search_api_key: str = Field(default="")

    # Explicit per-agent/call max_output_tokens (includes thinking + output tokens)
    max_output_tokens_planner: int = Field(default=1024, ge=128)
    max_output_tokens_research: int = Field(default=1536, ge=128)
    max_output_tokens_financial: int = Field(default=1536, ge=128)
    max_output_tokens_strategist: int = Field(default=2048, ge=128)
    max_output_tokens_devils_advocate: int = Field(default=1536, ge=128)
    max_output_tokens_revision: int = Field(default=1536, ge=128)
    max_output_tokens_judge: int = Field(default=3072, ge=256)
    max_output_tokens_baseline: int = Field(default=4096, ge=256)
    max_output_tokens_repair: int = Field(default=2048, ge=128)

    # CORS (comma-separated origins)
    allowed_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")

    # Guardrails & hard limits
    run_cost_cap_usd: float = Field(default=0.50, ge=0.01)
    eval_total_cap_usd: float = Field(default=2.50, ge=0.01)
    eval_run_timeout_seconds: float = Field(default=1800.0, ge=60.0)
    eval_requests_per_minute: float = Field(default=10.0, gt=0.0)
    daily_run_limit: int = Field(default=10, ge=0)
    global_daily_spend_usd: float = Field(default=10.00, ge=0.0)

    # Observability
    sentry_dsn: str = Field(default="")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def resolved_jwks_url(self) -> str:
        explicit = self.supabase_jwt_jwks_url.strip()
        if explicit:
            return explicit
        base = self.supabase_url.strip().rstrip("/")
        return f"{base}/auth/v1/.well-known/jwks.json" if base else ""

    @property
    def resolved_jwt_issuer(self) -> str:
        explicit = self.supabase_jwt_issuer.strip()
        if explicit:
            return explicit
        base = self.supabase_url.strip().rstrip("/")
        return f"{base}/auth/v1" if base else ""

    @property
    def jwt_allowed_algorithms(self) -> list[str]:
        return [
            alg.strip().upper()
            for alg in self.supabase_jwt_algorithms.split(",")
            if alg.strip()
        ]

    @property
    def database_configured(self) -> bool:
        return bool(self.database_url.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
