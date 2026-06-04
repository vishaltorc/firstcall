import json

from firstcall_engine import cli, icp

SAMPLE_HTML = """
<html><head><title>BrightEdu — LMS for coaching institutes</title>
<meta name="description" content="We help education and coaching businesses run online courses and admissions.">
</head><body>
<script>var x=1;</script>
<h1>Online courses for academies</h1>
<p>Trusted by edtech founders and tuition centres for admissions growth.</p>
</body></html>
"""


def test_strip_html_removes_tags_and_scripts():
    out = icp.strip_html(SAMPLE_HTML)
    assert "var x=1" not in out
    assert "<" not in out and ">" not in out
    assert "Online courses for academies" in out


def test_keyless_extracts_sell_and_industries():
    data = icp.derive_icp_keyless("https://brightedu.io", SAMPLE_HTML)
    assert "education" in data["sell"].lower() or "coaching" in data["sell"].lower()
    assert "education" in data["targetIndustries"]
    assert data["source"] == "website:https://brightedu.io"
    assert isinstance(data["goodSignals"], list)


def test_derive_icp_without_key_is_keyless(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    data = icp.derive_icp("brightedu.io", fetch=lambda url: SAMPLE_HTML)
    assert "education" in data["targetIndustries"]
    assert data["source"].startswith("website:") and "(ai)" not in data["source"]
    assert data["updatedAt"]


def test_cli_icp_writes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(icp, "fetch_text", lambda url, **k: SAMPLE_HTML)
    out = tmp_path / "icp.json"
    rc = cli.main(["icp", "brightedu.io", "-o", str(out), "--no-ai"])
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "education" in data["targetIndustries"]


def test_cli_icp_fetch_failure_returns_2(tmp_path, monkeypatch):
    def boom(url, **k):
        raise OSError("dns fail")
    monkeypatch.setattr(icp, "fetch_text", boom)
    assert cli.main(["icp", "nope.invalid", "-o", str(tmp_path / "x.json")]) == 2
