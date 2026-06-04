from firstcall_engine.dedup import (group_by_id, known_phone_keys, lead_id,
                                    norm_echo, phone_key)


def test_phone_key_last_10_digits():
    assert phone_key("p:+91 98765 43210") == "9876543210"
    assert phone_key("+1 (702) 244-6613") == "7022446613"
    assert phone_key("123") == "123"          # too short -> returned as-is
    assert phone_key("") == ""


def test_norm_echo_strips_punctuation_and_case():
    assert norm_echo("Rajesh. Umadi") == norm_echo("rajeshumadi") == "rajeshumadi"


def test_lead_id_is_phone_keyed_and_stable():
    a = lead_id({"mobile": "p:+919812300011"})
    b = lead_id({"mobile": "9812300011"})
    assert a == b == "lead-9812300011"


def test_lead_id_hash_fallback_is_deterministic():
    lead = {"name": "Nameless", "email": "", "_row": 4}
    assert lead_id(lead) == lead_id(dict(lead))   # same input -> same id
    assert lead_id(lead).startswith("lead-x")


def test_group_by_id_collapses_duplicate_phone():
    leads = [{"mobile": "9812300022", "_row": 1}, {"mobile": "+91 98123 00022", "_row": 2}]
    groups = group_by_id(leads)
    assert len(groups) == 1
    assert len(next(iter(groups.values()))) == 2


def test_known_phone_keys():
    leads = [{"mobile": "9812300011"}, {"mobile": "bad", "work": "9812300033"}]
    assert known_phone_keys(leads) == {"9812300011", "9812300033"}
