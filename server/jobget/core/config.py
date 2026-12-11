from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVER_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JOBGET_", env_file=".env", extra="ignore")

    env: str = "local"  # local | staging | prod
    database_url: str = "postgresql+psycopg://jobget:jobget@localhost:5433/jobget"
    redis_url: str = "redis://localhost:6380/0"

    jwt_secret: str = "dev-only-insecure-jwt-secret-change-me-0123456789"
    access_token_minutes: int = 15
    refresh_token_days: int = 30

    sms_code_ttl_seconds: int = 300
    sms_resend_seconds: int = 60
    sms_max_per_phone_per_day: int = 10
    sms_max_verify_attempts: int = 5
    # "console" prints codes to the log (dev only). A real provider is added before launch.
    sms_provider: str = "console"

    # LLM (develop.md §2): a CAC-filed model behind the LLMClient interface.
    llm_provider: str = "qwen"  # qwen | deepseek
    llm_model: str | None = None  # None = provider default
    dashscope_api_key: str | None = Field(
        default=None, validation_alias=AliasChoices("JOBGET_DASHSCOPE_API_KEY", "DASHSCOPE_API_KEY")
    )
    deepseek_api_key: str | None = Field(
        default=None, validation_alias=AliasChoices("JOBGET_DEEPSEEK_API_KEY", "DEEPSEEK_API_KEY")
    )

    # Crawler (develop.md §6)
    browser_path: str | None = None  # a system Chrome; None = Playwright's bundled Chromium
    crawl_cap: int = 300  # most job pages read per source per crawl

    limits_file: Path = SERVER_DIR / "limits.yaml"
    terms_version: str = "2026-12-10"

    @property
    def is_dev(self) -> bool:
        return self.env == "local"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if not s.is_dev and s.jwt_secret == "dev-only-insecure-jwt-secret-change-me-0123456789":
        raise RuntimeError("JOBGET_JWT_SECRET must be set outside local dev")
    if not s.is_dev and s.sms_provider == "console":
        raise RuntimeError("console SMS provider is for local dev only")
    return s
