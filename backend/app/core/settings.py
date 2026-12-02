"""Application settings extend the byte-frozen retrieval benchmark configuration.

Keep the original config module and all semantic defaults unchanged. Account-only
rollout controls live here so old research artifacts remain exactly reproducible.
"""

from functools import lru_cache

from pydantic import Field, SecretStr

from app.core.config import BACKEND_DIR
from app.core.config import Settings as RetrievalSettings


class Settings(RetrievalSettings):
    # Optional capability; Ordinary remains the omitted request's default.
    experimental_search_enabled: bool = True
    experimental_search_model_dir: str = str(BACKEND_DIR / ".source-aware-model")
    experimental_search_budget_seconds: float = Field(default=4.5, gt=0, le=5)
    culinary_hybrid_enabled: bool = False
    culinary_hybrid_model_dir: str = str(BACKEND_DIR / ".culinary-hybrid-model")
    culinary_hybrid_index_path: str = str(BACKEND_DIR / "app/data/culinary_hybrid_index.json.gz")
    culinary_hybrid_index_sha256: str = ""
    # Explicit operator rollout after migration 0008 and incremental grants.
    auth_security_enabled: bool = False
    email_delivery_enabled: bool = False
    registration_verification_required: bool = False
    auth_code_secret: SecretStr = SecretStr("")
    resend_api_key: SecretStr = SecretStr("")
    auth_email_from: str = "CraveWise <verify@craveverify.dev>"
    auth_email_daily_budget: int = Field(default=40, ge=1, le=90)
    auth_email_address_hourly: int = Field(default=3, ge=1, le=10)
    auth_email_address_daily: int = Field(default=5, ge=1, le=20)
    auth_email_interval_seconds: int = Field(default=120, ge=120)
    auth_email_ip_hourly: int = Field(default=10, ge=1, le=40)
    auth_email_ip_daily: int = Field(default=20, ge=1, le=90)
    auth_code_minutes: int = Field(default=10, ge=5, le=15)
    auth_code_attempts: int = Field(default=5, ge=3, le=10)
    session_absolute_days: int = Field(default=90, ge=30, le=365)
    minimum_android_build: int = Field(default=0, ge=0, le=2100000000)
    minimum_android_enforced: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
