from datetime import date

import pytest

from app.config import Settings
from app.counselor import Counselor

TODAY = date(2026, 11, 27)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        llm_provider="fake",
        qdrant_url="memory",
        leads_db_path=tmp_path / "leads.db",
        admin_token="test-admin",
        min_relevance=0.05,
    )


@pytest.fixture
def counselor(settings) -> Counselor:
    return Counselor(settings, today=TODAY)
