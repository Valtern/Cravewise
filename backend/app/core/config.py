"""Environment-based settings shared by the API and migrations."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    semantic_enabled: bool = True
    semantic_model_dir: str = str(BACKEND_DIR / ".semantic-model")
    semantic_verifier_enabled: bool = False
    semantic_reranker_dir: str = str(BACKEND_DIR / ".semantic-reranker")
    semantic_verifier_dir: str = str(BACKEND_DIR / ".semantic-query-planner")
    database_url: str | None = None
    themealdb_api_key: str = "1"
    price_sync_expected_host: str | None = None
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    rate_limit_enabled: bool = True
    recommendation_rate_limit: int = Field(default=20, gt=0)
    read_rate_limit: int = Field(default=120, gt=0)
    auth_rate_limit: int = Field(default=10, gt=0)
    auth_session_rate_limit: int = Field(default=60, gt=0)
    access_token_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_days: int = Field(default=30, ge=1, le=90)
    rate_limit_window_seconds: int = Field(default=60, gt=0)
    max_request_body_bytes: int = Field(default=65536, gt=0)
    api_docs_enabled: bool = False
    global_api_rate_limit: int = Field(default=600, gt=0)
    global_recommendation_rate_limit: int = Field(default=120, gt=0)
    global_auth_rate_limit: int = Field(default=30, gt=0)
    max_concurrent_requests: int = Field(default=8, ge=1, le=32)
    max_concurrent_recommendations: int = Field(default=2, ge=1, le=8)
    max_concurrent_auth: int = Field(default=2, ge=1, le=4)
    request_body_timeout_seconds: float = Field(default=10, gt=0, le=30)
    login_account_rate_limit: int = Field(default=10, gt=0)
    login_account_window_seconds: int = Field(default=900, gt=0)
    # Railway supplies this marker; only its public ingress is trusted for X-Real-IP.
    railway_environment_id: str | None = None

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("cors_origins")
    @classmethod
    def reject_wildcard_origin(cls, value: str) -> str:
        if "*" in (origin.strip() for origin in value.split(",")):
            raise ValueError("CORS_ORIGINS must list explicit origins")
        return value

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def sqlalchemy_database_url(self) -> str | None:
        """Use psycopg 3 when Neon supplies a plain PostgreSQL URI."""
        if not self.database_url:
            return None
        if self.database_url.startswith("postgresql://"):
            return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)
        if self.database_url.startswith("postgres://"):
            return self.database_url.replace("postgres://", "postgresql+psycopg://", 1)
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
