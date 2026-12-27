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

    # LLM & Search providers (backend-only; wired in Phase 2 & Phase 6)
    llm_provider: str = Field(default="gemini")
    llm_api_key: str = Field(default="")
    llm_model_fast: str = Field(default="gemini-2.5-flash")
    llm_model_strong: str = Field(default="gemini-2.5-pro")
    search_api_key: str = Field(default="")

    # CORS (comma-separated origins)
    allowed_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")

    # Guardrails & hard limits
    run_cost_cap_usd: float = Field(default=0.50, ge=0.01)
    daily_run_limit: int = Field(default=10, ge=0)
    global_daily_spend_usd: float = Field(default=10.00, ge=0.0)

    # Observability
    sentry_dsn: str = Field(default="")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def database_configured(self) -> bool:
        return bool(self.database_url.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

