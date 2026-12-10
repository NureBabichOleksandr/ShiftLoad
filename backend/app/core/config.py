from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# .env lives in the repository root (next to docker-compose.yml)
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    APP_NAME: str = "shiftload"
    DEBUG: bool = False
    DATABASE_URL: str = "postgresql+asyncpg://shiftload:shiftload@localhost:5432/shiftload"
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]
    # signs JWTs and HMAC hashes of node API keys; set via .env in production (>= 32 chars)
    SECRET_KEY: str = "dev-only-insecure-secret-key-change-me-0123456789"
    ACCESS_TOKEN_TTL_MINUTES: int = 15
    ADMIN_EMAIL: str | None = None
    ANTHROPIC_API_KEY: str | None = None
    CLAUDE_MODEL: str = "claude-haiku-5-5"
    CLAUDE_MAX_TOKENS: int = 400
    CLAUDE_TIMEOUT_SECONDS: float = 20.0


@lru_cache
def get_settings() -> Settings:  # exception to the async rule: building Settings
    return Settings()


settings = get_settings()
