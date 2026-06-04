from firstcall_engine import parsing, pipeline


def test_tag_question():
    assert parsing.tag_question("What is your monthly budget?") == "budget"
    assert parsing.tag_question("Which service are you looking for?") == "intent"
    assert parsing.tag_question("Your website") == "website"
    assert parsing.tag_question("Your designation") == "role"
    assert parsing.tag_question("Team size") == "size"
    assert parsing.tag_question("Favourite colour") == ""


def test_extras_captured_with_tags(tmp_path):
    csv = ("full name,email,phone,company_name,"
           "which_industry_are_you_operating_in?_,"
           "what's your monthly budget?,which service are you looking for?,your website,favourite colour\n"
           "Asha Rao,asha@brightatech.io,+919812300011,Brighta Tech,Consulting,"
           "50k-1L,Performance marketing,https://brightatech.io,teal\n")
    p = tmp_path / "rich.csv"
    p.write_bytes(csv.encode("utf-8"))
    rows = parsing.parse_csv(p)
    extras = {e["q"]: e for e in rows[0]["extras"]}
    # mapped + meta columns are NOT in extras
    assert "full name" not in extras and "email" not in extras and "company_name" not in extras
    assert "which_industry_are_you_operating_in?_" not in extras   # mapped to industry
    # the four genuine extras ARE captured, with correct high-signal tags
    assert extras["what's your monthly budget?"]["tag"] == "budget"
    assert extras["which service are you looking for?"]["tag"] == "intent"
    assert extras["your website"]["tag"] == "website"
    assert extras["favourite colour"]["tag"] == ""               # captured but un-flagged
    assert extras["which service are you looking for?"]["a"] == "Performance marketing"


def test_empty_extra_answers_are_skipped(tmp_path):
    csv = ("full name,phone,extra question one,extra question two\n"
           "Bob,+919812300011,,kept\n")
    p = tmp_path / "sparse.csv"
    p.write_bytes(csv.encode("utf-8"))
    extras = parsing.parse_csv(p)[0]["extras"]
    qs = [e["q"] for e in extras]
    assert qs == ["extra question two"]                          # blank answer dropped


def test_extras_flow_through_pipeline(tmp_path):
    csv = ("full name,email,phone,company_name,what is your budget?\n"
           "Asha,asha@brightatech.io,+919812300011,Brighta Tech,2 lakh\n")
    p = tmp_path / "p.csv"
    p.write_bytes(csv.encode("utf-8"))
    lead = pipeline.build_leads(p)[0]
    assert lead["extras"][0]["q"] == "what is your budget?"
    assert lead["extras"][0]["tag"] == "budget"
    assert lead["extras"][0]["a"] == "2 lakh"
