from firstcall_engine.parsing import decode_bytes, map_columns, norm_header, parse_csv


def test_parses_all_data_rows(sample_csv):
    rows = parse_csv(sample_csv)
    assert len(rows) == 6  # 5 distinct leads + 1 duplicate row (dedup happens later)


def test_maps_core_fields_for_first_row(sample_csv):
    r = parse_csv(sample_csv)[0]
    assert r["name"] == "Meera Iyer"
    assert r["company"] == "Brighta Tech Solutions"
    assert r["email"] == "meera@brightatech.io"
    assert r["industry"] == "AI Consulting"
    assert r["city"] == "Bengaluru"
    assert r["platform"] == "ig"


def test_strips_p_prefix_but_keeps_plus(sample_csv):
    rows = parse_csv(sample_csv)
    assert rows[0]["mobile"] == "+919812300011"          # p:+91... -> +91...
    assert any(r["mobile"] == "9812300033" for r in rows)  # p:9812... -> 9812...


def test_decode_bytes_handles_utf16_le_bom():
    assert decode_bytes("hi\tthere".encode("utf-16")) == "hi\tthere"


def test_norm_header():
    assert norm_header("﻿id") == "id"
    assert norm_header("which_industry_are_you_operating_in?_") == "which_industry_are_you_operating_in"
    assert norm_header("full name") == "full_name"


def test_map_columns_skips_meta_columns():
    headers = ["id", "created_time", "ad_name", "campaign_name", "platform",
               "full name", "email", "phone", "city", "company_name",
               "which_industry_are_you_operating_in?_", "work_phone_number"]
    idx = map_columns(headers)
    assert headers[idx["name"]] == "full name"
    assert headers[idx["company"]] == "company_name"
    assert headers[idx["email"]] == "email"
    assert headers[idx["phone"]] == "phone"
    assert headers[idx["work"]] == "work_phone_number"
    assert headers[idx["industry"]].startswith("which_industry")
    # ad_name / campaign_name must NOT be picked as the lead name
    assert headers[idx["name"]] not in ("ad_name", "campaign_name")
