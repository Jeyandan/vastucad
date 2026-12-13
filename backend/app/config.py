from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_secret_key: str = "vastucad-dev-secret-change-in-production-32bytes"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Default to local SQLite in development if PostgreSQL is not configured/running
    database_url: str = "sqlite:///./vastucad_dev.db"

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    oda_converter_path: str = ""
    yolo_architectural_model_path: str = ""
    paddleocr_lang: str = "en,ta"

    upload_dir: str = "./uploads"
    export_dir: str = "./exports"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
