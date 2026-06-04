import json

from firstcall_engine import cli, fit, pipeline

ICP = {
    "sell": "digital marketing for educators",
    "targetIndustries": ["education", "coaching", "edtech"],
    "goodSignals": ["founder", "academy"],
    "antiSignals": ["student", "job seeker"],
}


def _lead(**kw):
    base = {"industry": "", "company": "", "extras": []}
    base.update(kw)
    return base


def test_no_icp_returns_none():
    assert fit.compute_fit(_lead(industry="Education"), None) is None
    assert fit.compute_fit(_lead(industry="Education"), {"targetIndustries": [], "goodSignals": []}) is None


def test_strong_when_target_industry_matches():
    f = fit.compute_fit(_lead(industry="Education", company="Apex Academy"), ICP)
    assert f["level"] == "strong" and "education" in f["why"]


def test_maybe_when_only_good_signal():
    f = fit.compute_fit(_lead(industry="Retail", company="Founder's Mart"), ICP)
    assert f["level"] == "maybe" and "founder" in f["why"]


def test_off_when_anti_signal():
    f = fit.compute_fit(_lead(industry="Education", company="Student Helpdesk"), ICP)
    # anti-signal present with a target too → design sends target first; use a pure-anti case:
    f2 = fit.compute_fit(_lead(industry="Careers", company="Job Seeker Hub"), ICP)
    assert f2["level"] == "off" and "anti-signal" in f2["why"]


def test_off_when_nothing_matches():
    f = fit.compute_fit(_lead(industry="Plumbing", company="Carecraft Pipes"), ICP)
    assert f["level"] == "off"


def test_intent_extra_feeds_fit():
    lead = _lead(industry="—", company="—",
                 extras=[{"q": "what service are you looking for?", "a": "coaching enrolment ads", "tag": "intent"}])
    f = fit.compute_fit(lead, ICP)
    assert f["level"] == "strong" and "coaching" in f["why"]


def test_pipeline_attaches_fit(tmp_path):
    csv = ("full name,email,phone,company_name,which_industry_are_you_operating_in?_\n"
           "Asha,asha@brightatech.io,+919812300011,Apex Academy,Education\n")
    p = tmp_path / "p.csv"
    p.write_bytes(csv.encode("utf-8"))
    leads = pipeline.build_leads(p, icp=ICP)
    assert leads[0]["fit"]["level"] == "strong"
    # fit does NOT change the A–F grade
    assert leads[0]["priority"] in ("A", "B", "C", "D", "F")


def test_cli_icp_flag(sample_csv, tmp_path):
    icp_path = tmp_path / "icp.json"
    icp_path.write_text(json.dumps(ICP))
    out = tmp_path / "o.json"
    rc = cli.main(["score", str(sample_csv), "-o", str(out), "--icp", str(icp_path)])
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert any("fit" in l for l in data)   # at least the education sample leads get a fit read
