"""A–F closing-probability scorer — Python port of FirstCall.html's score().

Browser-only heuristic: branded company-domain email + a substantial company = A;
plausible = B/C; junk / name-echo / form-prompt = D/F. Honest about not web-verifying
(that's the research CLI's job).
"""
from __future__ import annotations

import re
from typing import Dict

from .dedup import norm_echo, phone_key

FREEMAIL = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.in", "yahoo.co.in", "ymail.com",
    "outlook.com", "hotmail.com", "live.com", "msn.com", "rediffmail.com", "rediff.com",
    "icloud.com", "me.com", "aol.com", "gmx.com", "proton.me", "protonmail.com",
    "zoho.com", "zohomail.com", "mail.com", "yandex.com",
}

_EMAIL_RE = re.compile(r"^[^\s@]+@([^\s@]+\.[^\s@]+)$")
_MALFORMED_RE = re.compile(r"\.com\.com$|(\.[a-z]{2,})\1$|@.*@|\.\.|@\.|\.$|^@", re.I)


def email_parts(email: str):
    m = _EMAIL_RE.match((email or "").lower())
    return (True, m.group(1)) if m else (False, "")


def email_malformed(email: str) -> bool:
    if not email:
        return False
    return bool(_MALFORMED_RE.search(email))


def is_branded_email(email: str) -> bool:
    valid, domain = email_parts(email)
    if not valid or email_malformed(email):
        return False
    return domain not in FREEMAIL


def _esc(s: str) -> str:
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


_TIERS = {
    "A": dict(label="Call first", verified="verified", tone="green",
              vt="✓ Branded company-domain email — likely a real decision-maker",
              open="Lead with their company by name and your relevant track record; confirm they're the decision-maker, then scope the engagement."),
    "B": dict(label="Call soon", verified="unverified", tone="neutral",
              vt="◐ Coherent business details; valid phone — not yet web-verified",
              open="Confirm what the business does and what they want marketed; qualify budget early."),
    "C": dict(label="Worth a try", verified="unverified", tone="amber",
              vt="! Mixed signals — one real field amid junk; qualify hard",
              open="Quick qualifier — confirm there's a real business behind the enquiry before investing time."),
    "D": dict(label="Low priority", verified="unverified", tone="neutral",
              vt="Low signal — valid contact but weak / echoed details",
              open="Cold qualifier; if no clear business surfaces in ~90 seconds, disqualify."),
    "F": dict(label="Skip", verified="junk", tone="red",
              vt="✗ Junk submission — fields echoed / form-prompt text / no usable contact",
              open="—"),
}


def score(lead: Dict) -> Dict:
    """Score a *cleaned* lead dict → priority + display fields (parity with the board)."""
    name = (lead.get("name") or "").strip()
    company = (lead.get("company") or "").strip()
    industry = (lead.get("industry") or "").strip()
    city = (lead.get("city") or "").strip()
    name_low = name.lower()

    has_phone = len(phone_key(lead.get("mobile", ""))) >= 10 or len(phone_key(lead.get("work", ""))) >= 10
    valid_email, domain = email_parts(lead.get("email", ""))
    branded = is_branded_email(lead.get("email", ""))
    freemail = valid_email and not branded and not email_malformed(lead.get("email", ""))

    def echoes(f: str) -> bool:
        return bool(f) and f.lower() == name_low

    real_company = bool(company) and not echoes(company)
    real_industry = bool(industry) and not echoes(industry)
    real_city = bool(city) and not echoes(city)
    company_strong = real_company and (len(company.split()) >= 2 or len(re.sub(r"\s+", "", company)) >= 6)
    name_prompt = (not name) or bool(re.search(r"your\s*answer", name, re.I)) or bool(re.fullmatch(r"[\d\W_]+", name))
    echo_count = sum(echoes(f) for f in (company, industry, city))
    all_echo = bool(name) and echo_count >= 3

    if name_prompt and not real_company:
        p = "F"
    elif all_echo:
        p = "F"
    elif not has_phone and not valid_email:
        p = "F"
    elif branded and company_strong:
        p = "A"
    elif branded and (real_company or real_industry):
        p = "B"
    elif has_phone and company_strong and (real_industry or freemail):
        p = "B"
    elif has_phone and (real_company or real_industry):
        p = "C"
    else:
        p = "D"

    t = _TIERS[p]
    bits = []
    if branded:
        bits.append("branded email <b>@%s</b>" % _esc(domain))
    elif freemail:
        bits.append("free email (%s)" % _esc(domain))
    elif lead.get("email"):
        bits.append("email looks malformed")
    else:
        bits.append("no email")
    bits.append("valid phone" if has_phone else "no valid phone")
    if real_company:
        bits.append("company “%s”" % _esc(company))
    elif company:
        bits.append("company echoes the name")
    if real_industry:
        bits.append("industry “%s”" % _esc(industry))

    why = {"tone": t["tone"], "html": "<b>%s — %s.</b> %s." % (p, t["label"], " · ".join(bits))}
    signal = (4 if branded else 0) + (1 if freemail else 0) + (2 if has_phone else 0) \
        + (2 if real_company else 0) + (1 if real_industry else 0) + (1 if real_city else 0)
    return {
        "priority": p, "priority_label": t["label"], "verified": t["verified"],
        "verify_text": t["vt"], "why": why, "open": t["open"], "signal": signal,
    }
