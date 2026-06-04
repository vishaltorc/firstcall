"""Meta (Facebook/Instagram) lead-gen CSV parser.

Python port of FirstCall.html's browser parser. Handles UTF-16 BOM, tab/comma
delimiters, quoted fields, the ``p:`` phone prefix, and long localized Meta
question headers. Columns are mapped to lead fields by keyword, skipping Meta's
fixed metadata columns so e.g. ``ad_name`` / ``campaign_name`` are never mistaken
for the lead's own name/company.
"""
from __future__ import annotations

import csv
import io
import re
from typing import Callable, Dict, List

# Meta's fixed metadata columns — never the lead's own fields.
META_COLS = {
    "id", "created_time", "ad_id", "ad_name", "adset_id", "adset_name",
    "campaign_id", "campaign_name", "form_id", "form_name", "is_organic",
    "platform", "lead_status", "retailer_item_id",
}

# High-signal question tags (matched against the form question text).
SIGNAL_TAGS = [
    ("budget", ("budget", "price", "spend", "afford", "investment")),
    ("timeline", ("timeline", "how soon", "when ", "deadline", "start date")),
    ("website", ("website", "url", "web site", "your site")),
    ("intent", ("looking for", "interested", "service", "what do you need",
                "what do you want", "require", "help with", "goal")),
    ("role", ("designation", "your role", "job title", "position", "title")),
    ("size", ("employees", "team size", "company size", "headcount", "staff strength")),
]


def tag_question(q: str) -> str:
    """Return a high-signal tag for a form question, or '' if none."""
    ql = (q or "").lower()
    for tag, kws in SIGNAL_TAGS:
        if any(k in ql for k in kws):
            return tag
    return ""


def _extras(headers, norm, mapped, row):
    """Collect every non-meta, unmapped column with a non-empty answer."""
    out = []
    for i, h in enumerate(headers):
        if i in mapped or norm[i] in META_COLS:
            continue
        val = (row[i] or "").strip() if i < len(row) else ""
        if val:
            out.append({"q": (h or "").strip(), "a": val, "tag": tag_question(h)})
    return out


def decode_bytes(data: bytes) -> str:
    """Decode CSV bytes, sniffing UTF-16 (BOM or NUL heuristic) then UTF-8; drops a leading BOM."""
    try:
        if data[:2] == b"\xff\xfe":
            text = data.decode("utf-16-le")
        elif data[:2] == b"\xfe\xff":
            text = data.decode("utf-16-be")
        elif data[:3] == b"\xef\xbb\xbf":
            text = data[3:].decode("utf-8")
        else:
            chunk = data[:400]
            if chunk and chunk.count(0) > len(chunk) * 0.2:  # NUL bytes => UTF-16 w/o BOM
                text = data.decode("utf-16-be" if data[:1] == b"\x00" else "utf-16-le")
            else:
                text = data.decode("utf-8", errors="replace")
    except (UnicodeDecodeError, LookupError):
        text = data.decode("utf-8", errors="replace")  # never crash on a malformed upload
    return text.lstrip("﻿")


def norm_header(h: str) -> str:
    """Normalize a header: drop BOM, lowercase, strip ?/:, collapse separators."""
    h = (h or "").lstrip("﻿").strip().lower()
    h = re.sub(r"[?:]+", "", h)
    h = re.sub(r"[\s\-]+", "_", h)
    return re.sub(r"_+", "_", h).strip("_")


def strip_p(phone: str) -> str:
    """Remove Meta's ``p:`` phone prefix, keeping a leading ``+``."""
    return re.sub(r"^p:\s*", "", (phone or "").strip(), flags=re.I)


def map_columns(headers: List[str]) -> Dict[str, int]:
    """Map normalized headers → column index for each lead field (-1 if absent)."""
    H = [norm_header(h) for h in headers]

    def find(test: Callable[[str, int], bool]) -> int:
        for i, h in enumerate(H):
            if h in META_COLS:
                continue
            if test(h, i):
                return i
        return -1

    idx: Dict[str, int] = {}
    idx["platform"] = H.index("platform") if "platform" in H else -1
    idx["created"] = H.index("created_time") if "created_time" in H else find(
        lambda h, i: h in ("created", "created_at", "date_created", "timestamp", "submitted", "submitted_at"))
    idx["email"] = find(lambda h, i: "email" in h or h == "e_mail")
    idx["work"] = find(lambda h, i: "work" in h and ("phone" in h or "number" in h))
    work = idx["work"]
    idx["phone"] = find(lambda h, i: i != work and (
        h in ("phone", "phone_number", "mobile", "mobile_number",
              "contact_number", "whatsapp", "whatsapp_number")
        or (("phone" in h or "mobile" in h or "whatsapp" in h) and "work" not in h)))
    idx["company"] = find(lambda h, i: any(
        k in h for k in ("company", "business", "organis", "organiz", "brand", "firm", "institut")))
    idx["industry"] = find(lambda h, i: any(
        k in h for k in ("industry", "sector", "niche", "vertical", "category")))
    idx["city"] = find(lambda h, i: h in ("city", "town") or "city" in h or "location" in h or "place" in h)
    comp = idx["company"]
    idx["name"] = find(lambda h, i: i != comp and (
        h in ("full_name", "name", "fullname", "your_name", "contact_name")
        or ("name" in h and "company" not in h and "user" not in h and "form" not in h)))
    return idx


def parse_text(text: str) -> List[Dict]:
    """Parse already-decoded CSV/TSV text into a list of raw lead dicts."""
    text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        return []
    first = text.split("\n", 1)[0]
    delim = "\t" if first.count("\t") > first.count(",") else ","
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    if not rows:
        return []
    idx = map_columns(rows[0])
    headers = rows[0]
    norm = [norm_header(h) for h in headers]
    mapped = {v for v in idx.values() if v >= 0}
    out: List[Dict] = []
    for r, row in enumerate(rows[1:], start=1):
        if not any((c or "").strip() for c in row):
            continue

        def get(i: int) -> str:
            return (row[i] or "").strip() if 0 <= i < len(row) else ""

        out.append({
            "name": get(idx["name"]),
            "company": get(idx["company"]),
            "industry": get(idx["industry"]),
            "city": get(idx["city"]),
            "email": get(idx["email"]),
            "mobile": strip_p(get(idx["phone"])),
            "work": strip_p(get(idx["work"])),
            "platform": get(idx["platform"]),
            "created": get(idx["created"]),
            "extras": _extras(headers, norm, mapped, row),
            "_row": r,
        })
    return out


def parse_bytes(data: bytes) -> List[Dict]:
    return parse_text(decode_bytes(data))


def parse_csv(path) -> List[Dict]:
    with open(path, "rb") as f:
        return parse_bytes(f.read())
