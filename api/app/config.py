"""All settings, read from environment variables (or from api/.env)."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Use synthetic prices instead of downloading from Yahoo Finance (tests, offline demos).
    DEMO_MODE: bool = False

    # Where downloaded prices are cached, and for how long.
    DATA_DIR: Path = Path("data")
    PRICE_CACHE_HOURS: int = 12

    # Comma-separated list of frontend origins allowed to call the API.
    CORS_ORIGINS: str = "http://localhost:5173"

    # Upload limits.
    MAX_UPLOAD_BYTES: int = 100_000
    MAX_HOLDINGS: int = 200

    # Optional: let Claude write the explanation for each pick.
    LLM_ENABLED: bool = False
    ANTHROPIC_API_KEY: str = ""
    LLM_MODEL: str = "claude-opus-5-5"

    LOG_LEVEL: str = "INFO"


settings = Settings()
