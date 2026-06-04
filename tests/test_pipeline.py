from firstcall_engine import pipeline

_FAKE_REDDIT = {"data": {"children": [
    {"data": {"title": "great service, recommend", "selftext": "", "permalink": "/r/x/1"}}]}}


def test_build_leads_dedups_and_ranks(sample_csv):
    leads = pipeline.build_leads(sample_csv)
    assert len(leads) == 5                      # 6 rows, 1 duplicate phone collapsed
    assert leads[0]["priority"] == "A"          # ranked A-first
    assert leads[0]["rank"] == 1 and leads[0]["rankClass"] == "rank-1"
    for k in ("priorityLabel", "verifyText", "rankClass", "submissionCount", "why", "quality"):
        assert k in leads[0]
    assert set(leads[0]["quality"]) >= {"cleaned", "needsReview", "notes"}


def test_distribution_and_duplicate_count(sample_csv):
    leads = pipeline.build_leads(sample_csv)
    dist = {k: 0 for k in "ABCDF"}
    for lead in leads:
        dist[lead["priority"]] += 1
    assert dist == {"A": 1, "B": 1, "C": 1, "D": 1, "F": 1}
    karan = next(l for l in leads if l["name"] == "Karan Shah")
    assert karan["submissionCount"] == 2
    assert any("submitted 2 times" in n for n in karan["quality"]["notes"])


def test_research_attached_with_fake_http(sample_csv):
    leads = pipeline.build_leads(sample_csv, do_research=True, use_google=False, use_web=False,
                                 http=lambda url, **k: _FAKE_REDDIT)
    assert all("research" in l for l in leads)
    assert all(l["research"]["verdict"] for l in leads)
    assert all(l["research"]["google"] is None for l in leads)  # keyless → graceful


def test_research_limit_only_top_n(sample_csv):
    leads = pipeline.build_leads(sample_csv, do_research=True, use_google=False, use_web=False,
                                 http=lambda url, **k: {"data": {"children": []}}, limit=2)
    assert sum("research" in l for l in leads) == 2
