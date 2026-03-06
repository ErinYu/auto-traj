"""Configuration management using Pydantic Settings."""

from pydantic_settings import BaseSettings, Field
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    # Application
    app_name: str = "AutoTraj"
    environment: str = "development"
    debug: bool = False

    # ClickHouse
    clickhouse_host: str = "localhost"
    clickhouse_port: int = 8123
    clickhouse_database: str = "trajectories"
    clickhouse_user: str = "default"
    clickhouse_password: str = ""

    # Redis (Phase 1)
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: str = ""

    # Sandbox
    sandbox_pool_size: int = 50
    sandbox_memory_limit_mb: int = 512
    sandbox_timeout_seconds: int = 300
    sandbox_docker_image: str = "python:3.11-slim"

    # Orchestration
    workflow_backend: str = "prefect"  # "prefect" or "temporal"
    max_concurrent_jobs: int = 100
    job_max_retries: int = 3

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 1

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Cached settings instance."""
    return Settings()
