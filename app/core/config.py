"""
Application configuration using Pydantic Settings.

Node.js equivalent: `config` module with `dotenv` + `zod`/`joi` validation.
"""

from enum import Enum
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class AppEnvironment(str, Enum):
    """Deployment environment — mirrors NODE_ENV in Node.js."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TESTING = "testing"


class Settings(BaseSettings):
    """
    Type-safe, validated configuration loaded from environment variables.

  Why Pydantic Settings instead of os.environ?
  - Validates types at startup (fail fast, like Zod at boot time)
  - Single source of truth for all config
  - IDE autocomplete via typed attributes
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    # Application
    app_name: str = Field(default="CollabForge", alias="APP_NAME")
    app_env: AppEnvironment = Field(default=AppEnvironment.DEVELOPMENT, alias="APP_ENV")
    app_debug: bool = Field(default=False, alias="APP_DEBUG")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    api_v1_prefix: str = Field(default="/api/v1", alias="API_V1_PREFIX")

    # Security
    secret_key: str = Field(
        default="dev-only-change-in-production",
        alias="SECRET_KEY",
        min_length=16,
    )

    # CORS — NoDecode: pydantic-settings must not JSON-parse comma-separated env values
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default=["http://localhost:3000"],
        alias="CORS_ORIGINS",
    )

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        alias="LOG_LEVEL",
    )
    log_json: bool = Field(default=False, alias="LOG_JSON")

    # Metrics / observability
    metrics_enabled: bool = Field(default=True, alias="METRICS_ENABLED")
    metrics_path: str = Field(default="/metrics", alias="METRICS_PATH")

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://collabforge:collabforge@localhost:5432/collabforge",
        alias="DATABASE_URL",
    )
    database_pool_size: int = Field(default=5, alias="DATABASE_POOL_SIZE", ge=1, le=50)
    database_max_overflow: int = Field(default=10, alias="DATABASE_MAX_OVERFLOW", ge=0, le=100)
    database_echo: bool = Field(default=False, alias="DATABASE_ECHO")

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    redis_max_connections: int = Field(default=20, alias="REDIS_MAX_CONNECTIONS", ge=1, le=200)
    redis_default_ttl: int = Field(
        default=300,
        alias="REDIS_DEFAULT_TTL",
        ge=1,
        description="Default cache TTL in seconds (5 minutes)",
    )
    redis_key_prefix: str = Field(default="collabforge", alias="REDIS_KEY_PREFIX")

    # Rate limiting
    rate_limit_enabled: bool = Field(default=True, alias="RATE_LIMIT_ENABLED")
    rate_limit_requests: int = Field(
        default=100,
        alias="RATE_LIMIT_REQUESTS",
        ge=1,
        description="Max requests per client per window",
    )
    rate_limit_window_seconds: int = Field(
        default=60,
        alias="RATE_LIMIT_WINDOW_SECONDS",
        ge=1,
    )

    # JWT
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_access_expire_minutes: int = Field(default=15, alias="JWT_ACCESS_EXPIRE_MINUTES", ge=1)
    jwt_refresh_expire_days: int = Field(default=7, alias="JWT_REFRESH_EXPIRE_DAYS", ge=1)

    # Celery
    celery_broker_url: str = Field(
        default="redis://localhost:6379/1",
        alias="CELERY_BROKER_URL",
    )
    celery_result_backend: str = Field(
        default="redis://localhost:6379/2",
        alias="CELERY_RESULT_BACKEND",
    )
    celery_default_queue: str = Field(default="default", alias="CELERY_DEFAULT_QUEUE")
    celery_task_always_eager: bool = Field(
        default=False,
        alias="CELERY_TASK_ALWAYS_EAGER",
        description="Run tasks synchronously in-process (for tests)",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """
        Parse comma-separated CORS origins from env string.

        Python concept: @classmethod + @field_validator decorator.
        Node.js equivalent: a transform function in your Zod schema.
        """
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.app_env == AppEnvironment.PRODUCTION

    @property
    def is_development(self) -> bool:
        return self.app_env == AppEnvironment.DEVELOPMENT


@lru_cache
def get_settings() -> Settings:
    """
    Cached settings singleton.

    @lru_cache = memoize forever (like a module-level singleton in Node).
    Why cache? Settings are immutable at runtime; parsing .env once saves CPU.
    """
    return Settings()
