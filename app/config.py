"""
MedIntel AI — Application configuration.
Loads environment variables and provides centralized settings.
"""

from pathlib import Path

from pydantic_settings import BaseSettings

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

_PLACEHOLDER_SECRETS = {
    "",
    "your_gemini_api_key_here",
    "your_admin_api_key_here",
}


class Settings(BaseSettings):
    """Application settings loaded from .env file."""

    # App
    APP_NAME: str = "MedIntel AI"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 8000

    # Security
    ADMIN_API_KEY: str = ""
    ALLOWED_ORIGINS: str = "http://localhost:8000,http://127.0.0.1:8000"
    MAX_UPLOAD_FILE_BYTES: int = 10 * 1024 * 1024  # 10 MB per file
    MAX_UPLOAD_FILES: int = 5
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_CHAT_PER_MINUTE: int = 20
    RATE_LIMIT_CLASSIFY_PER_MINUTE: int = 20
    RATE_LIMIT_ADMIN_PER_MINUTE: int = 10
    RATE_LIMIT_WORKBENCH_PER_MINUTE: int = 120

    # Gemini AI
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.6-flash"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"

    # ChromaDB
    CHROMA_PERSIST_DIR: str = str(BASE_DIR / "data" / "chroma_db")
    CHROMA_COLLECTION_NAME: str = "medintel_regulations"

    # Documents & Corpus
    DOCS_DIR: str = str(BASE_DIR / "data" / "documents")
    CORPUS_ROOT: str = str(BASE_DIR / "corpus")
    CORPUS_MANIFEST: str = str(BASE_DIR / "corpus" / "manifest.csv")
    RESEARCH_INDEX_DIR: str = str(BASE_DIR / "data" / "research-index")
    RESEARCH_MODEL_DIR: str = str(BASE_DIR / "data" / "research-model")
    RESEARCH_COLLECTION: str = str(BASE_DIR / "app" / "example_research.json")
    WORKBENCH_DB: str = str(BASE_DIR / "data" / "workbench.sqlite3")
    ALLOW_BUILTIN_DEMO_CORPUS: bool = False

    # RAG
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    TOP_K_RESULTS: int = 5
    TEMPERATURE: float = 0.2

    model_config = {
        "env_file": str(BASE_DIR / ".env"),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @property
    def allowed_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins, rejecting wildcard '*'."""
        origins = [
            origin.strip()
            for origin in self.ALLOWED_ORIGINS.split(",")
            if origin.strip() and origin.strip() != "*"
        ]
        return origins or ["http://localhost:8000"]

    @property
    def admin_key_configured(self) -> bool:
        """Return True when a non-placeholder ADMIN_API_KEY is set."""
        return self.ADMIN_API_KEY.strip() not in _PLACEHOLDER_SECRETS

    @property
    def gemini_key_configured(self) -> bool:
        """Return True when a non-placeholder GEMINI_API_KEY is set."""
        return self.GEMINI_API_KEY.strip() not in _PLACEHOLDER_SECRETS


settings = Settings()
