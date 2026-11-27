"""Runtime settings, read from environment variables or a .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # "openai" for real answers. "fake" runs fully offline with deterministic
    # stand-ins, which is what the test suite and CI use.
    llm_provider: Literal["openai", "fake"] = "openai"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    # "memory" keeps vectors in process (handy for a quick local run).
    # Point it at a server such as http://qdrant:6333 for anything real.
    qdrant_url: str = "memory"
    qdrant_api_key: str | None = None
    qdrant_collection: str = "counselor_kb"

    knowledge_dir: Path = REPO_ROOT / "data" / "knowledge"
    auto_ingest: bool = True

    # Retrieval
    top_k: int = 5
    min_relevance: float = 0.25

    # Lead handling
    leads_db_path: Path = Path("leads.db")
    hot_lead_threshold: int = 70
    crm_webhook_url: str | None = None

    # Protects the /admin endpoints. Leave empty to disable them.
    admin_token: str | None = None

    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
