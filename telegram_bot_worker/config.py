"""Configuration for Telegram Bot Worker."""
import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings."""

    # Database
    postgres_host: str = os.getenv("POSTGRES_HOST", "localhost")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    postgres_user: str = os.getenv("POSTGRES_USER", "launches_user")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "")
    postgres_db: str = os.getenv("POSTGRES_DB", "launches_db")

    # Worker settings
    database_sync_interval: int = int(os.getenv("DATABASE_SYNC_INTERVAL", "10"))
    worker_host: str = os.getenv("WORKER_HOST", "0.0.0.0")
    worker_port: int = int(os.getenv("WORKER_PORT", "8001"))

    # Security
    bot_token_encryption_key: str = os.getenv("BOT_TOKEN_ENCRYPTION_KEY", "")
    worker_auth_secret: str = os.getenv("WORKER_AUTH_SECRET", "")

    @property
    def database_url(self) -> str:
        """Get PostgreSQL connection URL."""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()

# Validate required secrets at startup — fail fast rather than silently allow unauthenticated access
if not settings.worker_auth_secret:
    raise ValueError(
        "WORKER_AUTH_SECRET is required and cannot be empty. "
        "Generate one with: openssl rand -hex 32"
    )
