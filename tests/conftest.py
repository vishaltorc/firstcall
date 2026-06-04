import pathlib

import pytest

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_csv():
    return FIXTURES / "sample_meta.csv"


@pytest.fixture(autouse=True)
def _isolate_research(tmp_path, monkeypatch):
    """Point the research cache at a temp DB and hide real API keys for every test."""
    from firstcall_engine import research
    monkeypatch.setattr(research, "CACHE_DB", tmp_path / "research_cache.sqlite")
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
