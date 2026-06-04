"""Pipeline: CSV → parse → dedup → clean → score → [research] → board-shaped lead objects.

The output array matches FirstCall.html's lead shape (camelCase: priorityLabel, verifyText,
rankClass, submissionCount, quality.needsReview), so the board's Restore reads it directly.
"""
from __future__ import annotations

import datetime
from typing import Callable, Dict, List, Optional

from . import cleaner, parsing, scoring
from .dedup import group_by_id
from .fit import compute_fit
from .research import research as _research

_PLATFORM = {"ig": "Instagram", "fb": "Facebook", "msg": "Messenger"}
_TIER_ORDER = {"A": 0, "B": 1, "C": 2, "D": 3, "F": 4}


def platform_name(p: str) -> str:
    p = (p or "").lower()
    return _PLATFORM.get(p, p.capitalize() if p else "—")


def fmt_submitted(iso: str) -> str:
    if not iso:
        return "—"
    try:
        d = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        return d.strftime("%d %b %H:%M")
    except Exception:
        return str(iso)


def build_lead(lead_id: str, cleaned: Dict, submission_count: int = 1) -> Dict:
    sc = scoring.score(cleaned)
    q = cleaned.get("quality") or {"cleaned": False, "needs_review": False, "notes": []}
    notes = list(q.get("notes", []))
    if submission_count > 1:
        notes.append("submitted %d times" % submission_count)
    return {
        "id": lead_id, "rank": 999, "priority": sc["priority"], "priorityLabel": sc["priority_label"],
        "name": cleaned.get("name") or "(no name)", "company": cleaned.get("company") or "—",
        "industry": cleaned.get("industry") or "—", "city": cleaned.get("city") or "—",
        "platform": platform_name(cleaned.get("platform")), "mobile": cleaned.get("mobile") or "",
        "work": cleaned.get("work") or "", "email": cleaned.get("email") or "",
        "submitted": fmt_submitted(cleaned.get("created")), "verified": sc["verified"],
        "verifyText": sc["verify_text"], "rankClass": "", "why": sc["why"], "open": sc["open"],
        "links": [], "extras": cleaned.get("extras", []),
        "quality": {"cleaned": q.get("cleaned", False), "needsReview": q.get("needs_review", False), "notes": notes},
        "submissionCount": submission_count, "_signal": sc["signal"],
    }


def rank_all(leads: List[Dict]) -> List[Dict]:
    leads.sort(key=lambda l: (_TIER_ORDER.get(l["priority"], 9), -(l.get("_signal", 0)), l.get("name", "")))
    for i, lead in enumerate(leads):
        lead["rank"] = i + 1
        lead["rankClass"] = "rank-1" if lead["priority"] == "A" else ""
    return leads


def build_leads(source, *, do_research: bool = False, use_google: bool = True, use_web: bool = True,
                limit: Optional[int] = None, refresh: bool = False, icp: Optional[Dict] = None,
                http: Optional[Callable] = None, progress: Optional[Callable] = None) -> List[Dict]:
    """Build ranked, board-shaped leads from a CSV path (or an iterable of raw lead dicts)."""
    if isinstance(source, str) or hasattr(source, "__fspath__"):
        raw = parsing.parse_csv(source)
    else:
        raw = list(source)

    leads: List[Dict] = []
    for lead_id, group in group_by_id(raw).items():
        cleaned = cleaner.clean_lead(group[-1])           # last submission wins for fields
        leads.append(build_lead(lead_id, cleaned, submission_count=len(group)))
    rank_all(leads)

    if icp:
        for lead in leads:
            f = compute_fit(lead, icp)
            if f:
                lead["fit"] = f

    if do_research:
        targets = leads if limit is None else leads[:limit]
        for lead in targets:
            company = "" if lead["company"] == "—" else lead["company"]
            name = "" if lead["name"] == "(no name)" else lead["name"]
            lead["research"] = _research(company, name, use_google=use_google, use_web=use_web,
                                         http=http, refresh=refresh)
            if progress:
                progress(lead)
    return leads
