from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from pathlib import Path

class Settings(BaseSettings):
    APP_NAME: str = "Whalexy AI Service"
    APP_ENV: str = "development"
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 8000
    LOG_LEVEL: str = "INFO"
    INTERNAL_API_KEY: str

    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "llama-3.1-8b-instant"


    EMBEDDING_MODEL: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    QDRANT_MODE: str = "local"
    QDRANT_LOCAL_PATH: str = "./data/qdrant"
    QDRANT_URL: Optional[str] = None
    QDRANT_API_KEY: Optional[str] = None
    QDRANT_COLLECTION: str = "whalexy_unified_knowledge"

    SQLITE_DATABASE_PATH: str = "./data/whalexy_ai.db"

    TOP_K_PER_SOURCE: int = 4
    FINAL_CONTEXT_LIMIT: int = 6
    MIN_RELEVANCE_SCORE: float = 0.25



    CHUNK_SIZE: int = 400
    CHUNK_OVERLAP: int = 50


    MAX_PDF_SIZE_MB: int = 20
    MAX_URL_CONTENT_MB: int = 5
    URL_REQUEST_TIMEOUT_SECONDS: int = 20
    URL_ALLOWED_DOMAINS: str = "developers.facebook.com,whalexy.com,www.whalexy.com"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def allowed_domains_list(self) -> List[str]:
        return [d.strip() for d in self.URL_ALLOWED_DOMAINS.split(",") if d.strip()]

    @property
    def sqlite_db_path(self) -> Path:
        return Path(self.SQLITE_DATABASE_PATH)

    @property
    def uploads_dir(self) -> Path:
        return Path(self.SQLITE_DATABASE_PATH).parent / "uploads"

@lru_cache()
def get_settings() -> Settings:
    return Settings()
