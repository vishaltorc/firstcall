"""Lead cleaner — Python port of FirstCall.html's cleanLead().

Title-cases company/city (acronym allow-list), strips filler tokens, infers industry
from the company name, and flags junk / name-echoed fields. Emits a ``quality`` dict
(cleaned / needs_review / notes) the board renders as chips.
"""
from __future__ import annotations

import re
from typing import Dict

from .dedup import norm_echo, phone_key
from .scoring import email_malformed

ACRONYMS = {
    "ai": "AI", "ml": "ML", "llp": "LLP", "pvt": "Pvt", "ltd": "Ltd", "llc": "LLC",
    "cat": "CAT", "neet": "NEET", "jee": "JEE", "iit": "IIT", "mba": "MBA", "ca": "CA",
    "it": "IT", "hr": "HR", "bpo": "BPO", "kpo": "KPO", "seo": "SEO", "ui": "UI", "ux": "UX",
    "ssb": "SSB", "nda": "NDA", "cds": "CDS", "upsc": "UPSC", "gst": "GST", "co": "Co",
    "inc": "Inc", "usa": "USA", "uae": "UAE", "nri": "NRI", "hvac": "HVAC",
}
FILLERS = {"yes", "no", "na", "n/a", "none", "nil", "ok", "okay", "hi", "hello",
           "test", "your answer", "-", "--", ".", "0", "00"}

INDUSTRY_MAP = [
    (re.compile(r"edu|edtech|academ|school|coach|tuition|institut|learn|skill|\btrain|college|exam|neet|jee|cat|upsc|tutor", re.I), "Education"),
    (re.compile(r"cotton|textile|fabric|garment|apparel|cloth", re.I), "Textiles"),
    (re.compile(r"entertain|media|film|music|production|studio", re.I), "Media & Entertainment"),
    (re.compile(r"hospital|clinic|health|pharma|medic|dental|\bcare\b", re.I), "Healthcare"),
    (re.compile(r"hotel|resort|restaurant|hospitality|cafe|food|catering", re.I), "Hospitality"),
    (re.compile(r"print|press|packag", re.I), "Printing"),
    (re.compile(r"real\s?estate|property|builder|construct|infra", re.I), "Real Estate"),
    (re.compile(r"software|tech|\bapp\b|web|digital|saas|code|cyber|\bai\b", re.I), "Technology"),
    (re.compile(r"finance|loan|invest|insur|bank|trading|wealth|mutual", re.I), "Finance"),
    (re.compile(r"jewel|retail|store|shop|mart|boutique", re.I), "Retail"),
    (re.compile(r"travel|tour|holiday", re.I), "Travel"),
    (re.compile(r"salon|beauty|spa|fitness|gym|wellness", re.I), "Wellness & Beauty"),
]


def clean_field(v: str) -> str:
    s = re.sub(r"^p:\s*", "", str(v or "").strip(), flags=re.I)
    s = re.sub(r"_+$", "", s)
    s = re.sub(r"^[\s.,;:_\-]+|[\s.,;:_\-]+$", "", s)
    return s.strip()


def is_filler(v: str) -> bool:
    x = clean_field(v).lower()
    return (not x) or (x in FILLERS) or bool(re.fullmatch(r"your\s*answer", x))


def fix_token(w: str) -> str:
    low = re.sub(r"[^a-z0-9.&]", "", w.lower())
    if low in ACRONYMS:
        return ACRONYMS[low]
    if re.search(r"\d", w):
        return w                          # keep tokens with digits
    if re.search(r"[A-Z]", w[1:]):
        return w                          # respect intentional CamelCase / brand caps
    if len(w) <= 4 and re.fullmatch(r"[A-Z]+", w):
        return w                          # existing short acronym
    return w[:1].upper() + w[1:].lower()


def title_case(v: str) -> str:
    s = re.sub(r"^the\s+", "", clean_field(v), flags=re.I)
    if not s:
        return ""
    return " ".join(fix_token(w) for w in s.split())


def detect_industry(company: str, raw: str) -> str:
    hay = ((company or "") + " " + (raw or "")).lower()
    for rx, label in INDUSTRY_MAP:
        if rx.search(hay):
            return label
    return ""


def clean_lead(raw: Dict) -> Dict:
    """Clean one raw lead dict → cleaned dict with a ``quality`` sub-dict."""
    notes = []
    cleaned = False
    needs_review = False

    name = re.sub(r"\s+", " ", re.sub(r"[#~*]+", " ", clean_field(raw.get("name", "")))).strip()
    ntoks = [t for t in name.split() if t]
    if len(ntoks) >= 2 and all(t.lower() == ntoks[0].lower() for t in ntoks):
        name = ntoks[0]
        cleaned = True
        notes.append("de-duplicated repeated name")
    if name != clean_field(raw.get("name", "")):
        cleaned = True
    name_norm = norm_echo(name)

    def echo_name(v: str) -> bool:
        a, b = norm_echo(v), name_norm
        return bool(a) and bool(b) and (a == b or (len(a) >= 4 and a in b) or (len(b) >= 4 and b in a))

    def junky(v: str) -> bool:
        x = clean_field(v)
        if not x or is_filler(x) or "@" in x or len(phone_key(x)) >= 10:
            return True
        if len(norm_echo(x)) < 2:
            return True
        toks = x.split()
        if len(toks) == 1 and len(norm_echo(x)) <= 3 and norm_echo(x) not in ACRONYMS:
            return True
        return False

    company = ""
    if junky(raw.get("company", "")) or echo_name(raw.get("company", "")):
        if clean_field(raw.get("company", "")):
            needs_review = True
            notes.append("company field was junk")
    else:
        company = title_case(raw.get("company", ""))
        if company != clean_field(raw.get("company", "")):
            cleaned = True

    city = ""
    if junky(raw.get("city", "")) or echo_name(raw.get("city", "")):
        if clean_field(raw.get("city", "")):
            needs_review = True
    else:
        city = title_case(raw.get("city", ""))
        if city != clean_field(raw.get("city", "")):
            cleaned = True

    if company and city and norm_echo(company) == norm_echo(city):
        company = ""
        needs_review = True
        if "company field was junk" not in notes:
            notes.append("company duplicates city")

    industry = ""
    raw_ind = clean_field(raw.get("industry", ""))
    if junky(raw.get("industry", "")) or echo_name(raw.get("industry", "")):
        guess = detect_industry(company, (raw.get("company", "") or "") + " " + (raw.get("industry", "") or ""))
        if guess:
            industry = guess
            cleaned = True
            notes.append("industry inferred from company")
        else:
            needs_review = True
    else:
        industry = raw_ind

    email = clean_field(raw.get("email", "")).lower()
    if email and email_malformed(email):
        needs_review = True
        notes.append("email looks malformed")

    return {
        "name": name, "company": company, "industry": industry, "city": city, "email": email,
        "mobile": clean_field(raw.get("mobile", "")), "work": clean_field(raw.get("work", "")),
        "platform": raw.get("platform", ""), "created": raw.get("created", ""), "_row": raw.get("_row"),
        "extras": raw.get("extras", []),
        "quality": {"cleaned": cleaned, "needs_review": needs_review, "notes": notes},
    }
