from urllib.parse import unquote

from firstcall_engine.messaging import first_name, wa_link, wa_text


def test_first_name_extracts_first_token():
    assert first_name("Ravi Kumar") == "Ravi"
    assert first_name("  Meera ") == "Meera"


def test_first_name_falls_back_to_there_on_junk():
    assert first_name("123456") == "there"
    assert first_name("") == "there"


def test_wa_text_uses_sender_verbatim():
    txt = wa_text("Meera Iyer", "Ravi from Acme")
    assert txt.startswith("Hi Meera, this is Ravi from Acme.")


def test_wa_text_defaults_when_sender_blank():
    assert "this is the team at FirstCall." in wa_text("Meera", "")


def test_wa_link_strips_non_digits_and_leading_plus():
    link = wa_link("+91 98123 00011")
    assert link == "https://wa.me/919812300011"


def test_wa_link_embeds_opener_when_name_given():
    link = wa_link("+919812300011", "Meera", "Ravi from Acme")
    assert link.startswith("https://wa.me/919812300011?text=")
    assert "Hi Meera, this is Ravi from Acme." in unquote(link)
