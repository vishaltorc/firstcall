"""Regression tests for the Phase-4 review of the ICP/extras feature."""
import pytest

from firstcall_engine import fit, icp, parsing

HTML = ('<html><head><title>BrightEdu — LMS for coaching</title>'
        '<meta name="description" content="online courses for education and coaching">'
        '</head><body><h1>academies and edtech founders</h1></body></html>')


# ---- fit: anti-signal precedence (the safety-critical branch) ----
def test_anti_wins_when_target_also_present():
    icp_ = {"targetIndustries": ["education"], "goodSignals": [], "antiSignals": ["student"]}
    f = fit.compute_fit({"industry": "Education", "company": "Student Center", "extras": []}, icp_)
    assert f["level"] == "off" and "anti-signal" in f["why"]


# ---- fit: word-boundary (no inside-word false positives) ----
def test_word_boundary_no_substring_false_positive():
    icp_ = {"targetIndustries": ["it"], "goodSignals": [], "antiSignals": []}
    assert fit.compute_fit({"industry": "Community Services", "company": "Helpers", "extras": []}, icp_)["level"] == "off"
    assert fit.compute_fit({"industry": "IT", "company": "Acme", "extras": []}, icp_)["level"] == "strong"


# ---- fit: tolerate a string where a list is expected (the Critical bug) ----
def test_fit_tolerates_string_icp_field():
    icp_ = {"targetIndustries": "education", "goodSignals": []}
    assert fit.compute_fit({"industry": "Education", "company": "X", "extras": []}, icp_)["level"] == "strong"
    # must NOT char-match: plumbing has no whole-word "education"
    assert fit.compute_fit({"industry": "Plumbing", "company": "X", "extras": []}, icp_)["level"] == "off"


# ---- icp: AI merge coerces + falls back ----
def test_ai_merge_coerces_string_field_and_tags_source(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(icp, "derive_icp_ai",
                        lambda url, text, key, **k: {"sell": "AI sell", "targetIndustries": "education", "goodSignals": ["founder"]})
    data = icp.derive_icp("brightedu.io", use_ai=True, fetch=lambda u: HTML)
    assert data["sell"] == "AI sell"
    assert data["targetIndustries"] == ["education"]   # string coerced to list
    assert data["goodSignals"] == ["founder"]
    assert "(ai)" in data["source"]


def test_ai_none_keeps_keyless(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(icp, "derive_icp_ai", lambda *a, **k: None)
    data = icp.derive_icp("brightedu.io", use_ai=True, fetch=lambda u: HTML)
    assert "education" in data["targetIndustries"]      # keyless preserved
    assert "(ai)" not in data["source"]


# ---- icp: derive_icp_ai JSON robustness (mocked http_post, no network) ----
def test_ai_json_robustness():
    ok = icp.derive_icp_ai("u", "t", "k", http_post=lambda *a, **k: {"content": [{"text": "sure: {\"sell\":\"x\",\"targetIndustries\":[\"edu\"]}"}]})
    assert ok["targetIndustries"] == ["edu"]
    assert icp.derive_icp_ai("u", "t", "k", http_post=lambda *a, **k: {"content": [{"text": "no json"}]}) is None
    assert icp.derive_icp_ai("u", "t", "k", http_post=lambda *a, **k: {"content": [{"text": "[1,2,3]"}]}) is None


# ---- icp: SSRF guard blocks private/loopback/link-local (hermetic) ----
def test_fetch_text_blocks_private_hosts():
    with pytest.raises(ValueError):
        icp.fetch_text("http://127.0.0.1/")
    with pytest.raises(ValueError):
        icp.fetch_text("http://169.254.169.254/latest/meta-data/")
    with pytest.raises(ValueError):
        icp.fetch_text("http://10.0.0.5/internal")


# ---- parsing: a question literally named like a meta column ----
def test_extras_question_named_like_meta_col(tmp_path):
    p = tmp_path / "m.csv"
    p.write_bytes(b"full name,phone,platform\nBob,+919812300011,referral\n")
    rows = parsing.parse_csv(p)
    assert rows[0]["platform"] == "referral"                       # consumed by the platform field
    assert all(e["q"] != "platform" for e in rows[0]["extras"])    # not duplicated into extras


# ---- parsing: tag precedence is definition order ----
def test_tag_question_definition_order():
    assert parsing.tag_question("your service and website") == "website"   # website entry precedes intent
    assert parsing.tag_question("budget and timeline") == "budget"
