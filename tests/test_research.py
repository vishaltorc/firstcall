import socket

import pytest

from firstcall_engine import research

REDDIT_SAMPLE = {
    "data": {"children": [
        {"data": {"title": "Brighta Tech is a great reliable partner", "selftext": "highly recommend",
                  "permalink": "/r/x/1"}},
        {"data": {"title": "Avoid Brighta Tech — total scam and fraud", "selftext": "refund never came",
                  "permalink": "/r/x/2"}},
        {"data": {"title": "Anyone used Brighta Tech?", "selftext": "", "permalink": "/r/x/3"}},
    ]}
}


@pytest.fixture(autouse=True)
def _temp_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(research, "CACHE_DB", tmp_path / "cache.sqlite")
    # ensure no real keys leak in from the environment during tests
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)


def test_sentiment_classifier():
    assert research.sentiment("this is a scam, total fraud, avoid") == "negative"
    assert research.sentiment("great service, highly recommend, excellent") == "positive"
    assert research.sentiment("anyone used them?") == "neutral"


def test_reddit_parses_and_flags_sentiment():
    out = research.research_reddit("Brighta Tech", http=lambda url, **k: REDDIT_SAMPLE)
    assert out["mentions"] == 3
    sentiments = [p["sentiment"] for p in out["topPosts"]]
    assert "positive" in sentiments and "negative" in sentiments
    assert out["topPosts"][0]["url"].startswith("https://www.reddit.com/")


def test_cache_prevents_second_network_call():
    calls = {"n": 0}

    def fake(url, **k):
        calls["n"] += 1
        return REDDIT_SAMPLE

    research.research_reddit("Cached Co", http=fake)
    research.research_reddit("Cached Co", http=fake)  # served from SQLite cache
    assert calls["n"] == 1


def test_google_returns_none_without_key():
    assert research.research_google("Brighta Tech", api_key=None) is None


def test_google_with_key_and_mocked_http():
    seq = [
        {"candidates": [{"place_id": "PID1", "rating": 4.6, "user_ratings_total": 142}]},
        {"result": {"reviews": [{"text": "Fantastic team"}, {"text": "Very professional"}]}},
    ]
    out = research.research_google("Brighta Tech", api_key="KEY", http=lambda url, **k: seq.pop(0))
    assert out["rating"] == 4.6 and out["reviewCount"] == 142
    assert out["placeId"] == "PID1" and len(out["snippets"]) == 2


def test_compose_verdict_variants():
    g = {"rating": 4.6, "reviewCount": 142}
    r_clean = {"mentions": 3, "topPosts": [{"sentiment": "neutral"}, {"sentiment": "positive"}]}
    r_bad = {"mentions": 2, "topPosts": [{"sentiment": "negative"}, {"sentiment": "negative"}]}
    assert "4.6" in research.compose_verdict(g, r_clean, None, google_checked=True)
    assert "no negative" in research.compose_verdict(g, r_clean, None, google_checked=True)
    assert "negative Reddit" in research.compose_verdict(None, r_bad, None, google_checked=True)
    assert "no Google listing found" in research.compose_verdict(None, r_clean, None, google_checked=True)


def test_research_orchestrator_graceful_without_keys():
    dossier = research.research("Brighta Tech", use_google=True, use_web=True,
                                http=lambda url, **k: REDDIT_SAMPLE)
    assert dossier["google"] is None and dossier["web"] is None
    assert dossier["reddit"]["mentions"] == 3
    assert isinstance(dossier["verdict"], str) and dossier["fetchedAt"]
    assert any("GOOGLE_MAPS_API_KEY" in n for n in dossier["notes"])


def test_reddit_failure_is_surfaced_not_silent():
    def boom(url, **k):
        raise RuntimeError("403 Blocked")
    out = research.research_reddit("Anything", http=boom)
    assert out.get("error")
    assert "Reddit unavailable" in research.compose_verdict(None, out, None, google_checked=False)


@pytest.mark.network
def test_reddit_live_smoke():
    try:
        socket.create_connection(("www.reddit.com", 443), timeout=3).close()
    except OSError:
        pytest.skip("offline")
    out = research.research_reddit("python programming", refresh=True)
    if out.get("error"):
        pytest.skip("Reddit blocked this network (403) — keyless path is environment-dependent")
    assert isinstance(out["topPosts"], list)
