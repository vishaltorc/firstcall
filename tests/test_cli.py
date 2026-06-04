import json

from firstcall_engine import cli, research


def test_cli_score_writes_lead_array(sample_csv, tmp_path):
    out = tmp_path / "out.json"
    rc = cli.main(["score", str(sample_csv), "-o", str(out)])
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert isinstance(data, list) and len(data) == 5
    assert all("priority" in l for l in data)
    assert all("research" not in l for l in data)   # score mode = no network


def test_cli_research_keyless_attaches_dossier(sample_csv, tmp_path, monkeypatch):
    monkeypatch.setattr(research, "_http_get_json", lambda url, **k: {"data": {"children": []}})
    out = tmp_path / "out.json"
    rc = cli.main(["research", str(sample_csv), "-o", str(out), "--no-google", "--no-web"])
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert all("research" in l and "verdict" in l["research"] for l in data)


def test_cli_missing_file_returns_2(tmp_path):
    assert cli.main(["score", str(tmp_path / "nope.csv")]) == 2


def test_cli_default_output_path(sample_csv, tmp_path, monkeypatch):
    # copy fixture into tmp so the default <csv>.json lands in tmp
    dst = tmp_path / "leads.csv"
    dst.write_bytes(sample_csv.read_bytes())
    rc = cli.main(["score", str(dst)])
    assert rc == 0
    assert (tmp_path / "leads.json").exists()
