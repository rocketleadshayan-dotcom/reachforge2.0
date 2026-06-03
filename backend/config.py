from pydantic_settings import BaseSettings
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).parent


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    database_url: str = f"sqlite+aiosqlite:///{BASE_DIR}/reachforge.db"
    uploads_dir: str = str(BASE_DIR / "uploads")

    class Config:
        env_file = str(BASE_DIR / ".env")
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
