from firstcall_engine.cleaner import (clean_field, clean_lead, detect_industry,
                                      is_filler, title_case)


def test_title_case_fixes_lowercase_keeps_acronyms_and_camelcase():
    assert title_case("skillship edutech") == "Skillship Edutech"
    assert title_case("SkillShip Edutech") == "SkillShip Edutech"   # internal cap respected
    assert title_case("ai consulting llp") == "AI Consulting LLP"
    assert title_case("the topper academy") == "Topper Academy"     # leading "the" dropped


def test_clean_field_strips_meta_artifacts():
    assert clean_field("p:+919812300011") == "+919812300011"
    assert clean_field("yes_") == "yes"
    assert clean_field("  Bengaluru.  ") == "Bengaluru"


def test_is_filler():
    assert is_filler("your answer")
    assert is_filler("NA")
    assert is_filler("")
    assert not is_filler("Skillforge")


def test_detect_industry_from_company():
    assert detect_industry("Pixel Print House", "") == "Printing"
    assert detect_industry("Sunrise Spoken English Academy", "") == "Education"


def test_clean_lead_nulls_company_that_echoes_name():
    out = clean_lead({"name": "Sandeep", "company": "Sandeep", "industry": "no",
                      "city": "Patna", "mobile": "9812300044", "email": "s@gmail.com"})
    assert out["company"] == ""
    assert out["quality"]["needs_review"] is True


def test_clean_lead_infers_industry_and_marks_cleaned():
    out = clean_lead({"name": "Imran", "company": "pixel print house", "industry": "your answer",
                      "city": "Hyderabad", "mobile": "9812300055", "email": "i@gmail.com"})
    assert out["company"] == "Pixel Print House"
    assert out["industry"] == "Printing"
    assert out["quality"]["cleaned"] is True


def test_clean_lead_flags_malformed_email():
    out = clean_lead({"name": "Sathish", "company": "ABC Corp", "industry": "Retail",
                      "city": "Chennai", "mobile": "9812300066", "email": "x@gmail.com.com"})
    assert out["quality"]["needs_review"] is True
    assert any("email" in n for n in out["quality"]["notes"])
