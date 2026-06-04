from firstcall_engine.scoring import (email_malformed, is_branded_email, score)


def _lead(**kw):
    base = {"name": "", "company": "", "industry": "", "city": "", "email": "", "mobile": "", "work": ""}
    base.update(kw)
    return base


def test_branded_email_detection():
    assert is_branded_email("arjun@lumenlabs.io")
    assert not is_branded_email("arjun@gmail.com")
    assert not is_branded_email("broken@gmail.com.com")


def test_email_malformed():
    assert email_malformed("x@gmail.com.com")
    assert email_malformed("a@@b.com")
    assert not email_malformed("ok@example.org")


def test_grade_A_branded_email_strong_company():
    s = score(_lead(name="Meera Iyer", company="Brighta Tech Solutions",
                    industry="AI Consulting", city="Bengaluru",
                    email="meera@brightatech.io", mobile="9812300011"))
    assert s["priority"] == "A"
    assert s["verified"] == "verified"


def test_grade_B_freemail_strong_company():
    s = score(_lead(name="Karan Shah", company="Toppers Edge Academy",
                    industry="Coaching", city="Pune",
                    email="karanshah@gmail.com", mobile="9812300022"))
    assert s["priority"] == "B"


def test_grade_C_one_real_field_amid_junk():
    s = score(_lead(name="Bikash Pradhan", company="", industry="Hotel Management",
                    city="", email="bikash99@gmail.com", mobile="9812300033"))
    assert s["priority"] == "C"


def test_grade_D_weak_everything_but_has_contact():
    s = score(_lead(name="Sandeep", company="", industry="", city="Patna",
                    email="sandeep@gmail.com", mobile="9812300044"))
    assert s["priority"] == "D"


def test_grade_F_no_contact_and_prompt_text():
    s = score(_lead(name="Your answer", company="", industry="", city="", email="", mobile=""))
    assert s["priority"] == "F"
    assert s["verified"] == "junk"


def test_why_html_escapes_company():
    s = score(_lead(name="X", company="A <b>& Co</b>", industry="Retail",
                    email="x@gmail.com", mobile="9812300077"))
    assert "<b>& Co" not in s["why"]["html"].replace("<b>A", "")  # the company's own tags are escaped
    assert "&lt;b&gt;" in s["why"]["html"]
