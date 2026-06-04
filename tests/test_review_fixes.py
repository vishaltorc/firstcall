"""Regression tests for issues found in the ship-it Phase 4 review.

Each test that targets a bug is written Prove-It style (it would fail against the
pre-fix code).
"""
import json

import pytest

from firstcall_engine import cleaner, cli, parsing, pipeline, research, scoring


def _lead(**kw):
    base = {"name": "", "company": "", "industry": "", "city": "", "email": "", "mobile": "", "work": ""}
    base.update(kw)
    return base


# ---------------------------------------------------------------- BUG #3: decode crash
def test_decode_short_binary_does_not_crash():
    assert parsing.decode_bytes(b"\x00") is not None          # was UnicodeDecodeError
    assert parsing.decode_bytes(b"\x00\x01\x02") is not None
    assert parsing.decode_bytes(b"") == ""


def test_decode_utf16_be_with_bom():
    assert parsing.decode_bytes(b"\xfe\xff" + "hi\tthere".encode("utf-16-be")) == "hi\tthere"


# ---------------------------------------------------------------- BUG #1: negative google cache
def test_google_no_candidates_is_cached(monkeypatch):
    calls = {"n": 0}

    def fake(url, **k):
        calls["n"] += 1
        return {"candidates": []}

    a = research.research_google("Ghost Co", api_key="KEY", http=fake)
    b = research.research_google("Ghost Co", api_key="KEY", http=fake)  # must hit cache
    assert a is None and b is None
    assert calls["n"] == 1                                    # was 2 (re-queried paid API)


# ---------------------------------------------------------------- BUG #2: --limit 0
def test_limit_zero_researches_nothing(sample_csv):
    leads = pipeline.build_leads(sample_csv, do_research=True, use_google=False, use_web=False,
                                 http=lambda url, **k: {"data": {"children": []}}, limit=0)
    assert sum("research" in l for l in leads) == 0           # was: researched everything


# ---------------------------------------------------------------- parsing gaps
def test_parses_comma_delimited_export(tmp_path):
    csv_text = ("full name,email,phone,city,company_name,"
                "which_industry_are_you_operating_in?_\n"
                "Asha Rao,asha@brightatech.io,+919812300011,Mumbai,Brighta Tech,Consulting\n")
    p = tmp_path / "comma.csv"
    p.write_bytes(csv_text.encode("utf-8"))
    rows = parsing.parse_csv(p)
    assert len(rows) == 1
    assert rows[0]["name"] == "Asha Rao" and rows[0]["company"] == "Brighta Tech"
    assert rows[0]["mobile"] == "+919812300011"


def test_header_only_and_empty_return_no_rows():
    assert parsing.parse_text("full name,email\n") == []
    assert parsing.parse_text("") == []


# ---------------------------------------------------------------- scoring boundaries
def test_company_strong_length_boundary():
    six = scoring.score(_lead(name="A B", company="Abcdef", email="x@gmail.com", mobile="9812300011"))
    five = scoring.score(_lead(name="A B", company="Abcde", email="x@gmail.com", mobile="9812300011"))
    assert six["priority"] == "B"     # 6-char single-token company is "strong"
    assert five["priority"] == "C"    # 5-char is not


def test_work_phone_alone_satisfies_has_phone():
    s = scoring.score(_lead(name="Meera Iyer", company="Brighta Tech Solutions",
                            email="meera@brightatech.io", mobile="", work="9812300011"))
    assert s["priority"] == "A"       # branded + strong company + phone (via work) → A


def test_all_three_fields_echo_name_is_F():
    s = scoring.score(_lead(name="Ramesh", company="Ramesh", industry="Ramesh", city="Ramesh",
                            mobile="9812300011"))
    assert s["priority"] == "F"


# ---------------------------------------------------------------- cleaner gaps
def test_company_equal_to_city_is_dropped():
    out = cleaner.clean_lead({"name": "Deepa", "company": "Hyderabad", "city": "Hyderabad",
                              "industry": "Hospitality", "mobile": "9812300011", "email": "d@gmail.com"})
    assert out["company"] == ""
    assert out["quality"]["needs_review"] is True
    assert any("city" in n for n in out["quality"]["notes"])


def test_industry_word_boundaries():
    # the review fix: substring tokens must not over-match
    assert cleaner.detect_industry("Carecraft Plumbing", "") == ""           # was Healthcare
    assert cleaner.detect_industry("Appex Solutions", "") == ""              # was Technology
    assert cleaner.detect_industry("Restraining Co", "") == ""               # was Education (strain)
    # ...but genuine matches still work
    assert cleaner.detect_industry("Day Care Center", "") == "Healthcare"
    assert cleaner.detect_industry("Mobile App Co", "") == "Technology"
    assert cleaner.detect_industry("Personal Training", "") == "Education"


# ---------------------------------------------------------------- research gaps
def test_refresh_bypasses_cache():
    calls = {"n": 0}

    def fake(url, **k):
        calls["n"] += 1
        return {"data": {"children": []}}

    research.research_reddit("Q", http=fake)
    research.research_reddit("Q", http=fake, refresh=True)   # must re-fetch
    assert calls["n"] == 2


def test_research_web_happy_path_with_key():
    out = research.research_web("Brighta", api_key="KEY",
                                http=lambda url, **k: {"organic_results": [
                                    {"title": "Home", "link": "https://brightatech.io", "snippet": "AI."}]})
    assert out["topHits"][0] == {"title": "Home", "url": "https://brightatech.io", "snippet": "AI."}


def test_sentiment_tie_is_neutral():
    assert research.sentiment("great scam") == "neutral"     # 1 pos, 1 neg


# ---------------------------------------------------------------- cli gaps
def test_cli_header_only_csv_returns_2(tmp_path):
    p = tmp_path / "wrong.csv"
    p.write_bytes(b"foo,bar\n")
    assert cli.main(["score", str(p)]) == 2


def test_cli_output_has_no_internal_signal(sample_csv, tmp_path):
    out = tmp_path / "o.json"
    cli.main(["score", str(sample_csv), "-o", str(out)])
    data = json.loads(out.read_text(encoding="utf-8"))
    assert all("_signal" not in l for l in data)             # internal field stripped from artifact
