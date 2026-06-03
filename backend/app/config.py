from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    environment: str = "development"
    secret_key: str = "changeme"
    log_level: str = "INFO"
    encryption_key: str = ""

    # Database
    database_url: str = "postgresql+asyncpg://reachforge:secret@postgres:5432/reachforge"

    # Redis
    redis_url: str = "redis://:redispass@redis:6379/0"
    redis_password: str = "redispass"

    # Qdrant
    qdrant_url: str = "http://qdrant:6333"
    qdrant_api_key: str = ""

    # MinIO / S3
    minio_endpoint: str = "minio:9000"
    minio_root_user: str = "minioadmin"
    minio_root_password: str = "minioadmin"
    minio_bucket: str = "reachforge-docs"
    minio_use_ssl: bool = False

    # Anthropic
    anthropic_api_key: str = ""

    # OpenAI (optional, kept for compatibility)
    openai_api_key: str = ""

    # Unipile
    unipile_api_key: str = ""
    unipile_base_url: str = "https://api33.unipile.com:16351/api/v1"

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
