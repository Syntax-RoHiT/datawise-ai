"""
backend/core/config.py
Centralised settings — 100% free, no paid API keys required.
"""
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8",
        case_sensitive=False, extra="ignore",
    )

    # App
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    api_prefix: str = "/api"
    allowed_origins: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    # Database (SQLite — fully free, no server needed)
    database_url: str = "sqlite:///./data/processed/datawise.db"

    # Vector store (ChromaDB local — fully free)
    chroma_persist_dir: str = "./data/embeddings/chroma_db"
    chroma_collection_name: str = "data_catalog"

    # Embedding model (sentence-transformers — free, runs on CPU)
    embedding_model: str = "all-MiniLM-L6-v2"

    # AI Engine mode: "smart_mock" (demo, no API) | "ollama" (local LLM if installed)
    ai_mode: str = "smart_mock"

    # DQ thresholds
    dq_null_threshold: float = 0.05
    dq_duplicate_threshold: float = 0.01
    dq_outlier_zscore: float = 3.0

    # Logging
    log_level: str = "INFO"

    @property
    def project_root(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @property
    def data_dir(self) -> Path:
        return self.project_root / "data"

    @property
    def docs_dir(self) -> Path:
        return self.data_dir / "docs"

    @property
    def db_path(self) -> Path:
        return self.project_root / "data" / "processed" / "datawise.db"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
