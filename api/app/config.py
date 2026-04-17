from __future__ import annotations

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:4173"]

    # LLM
    LLM_ENABLED: bool = False
    LLM_PROVIDER: str = "openai"
    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""
    LLM_MODEL: str = ""
    LLM_BASE_URL: str = ""
    LLM_MAX_TOKENS: int = 1000
    LLM_TIMEOUT_SECS: float = 30.0

    # Data
    DATA_DIR: Path = Path("data")
    LISTING_CACHE_TTL_HOURS: int = 24
    OHLCV_CACHE_TTL_HOURS: int = 1
    DEMO_MODE: bool = False

    # Upload limits
    MAX_UPLOAD_BYTES: int = 1_048_576  # 1MB
    MAX_PORTFOLIO_ROWS: int = 500

    # Logging
    LOG_LEVEL: str = "INFO"

    # Job cleanup
    JOB_MAX_AGE_SECONDS: int = 3600

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                import json
                return json.loads(v)
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v


settings = Settings()
