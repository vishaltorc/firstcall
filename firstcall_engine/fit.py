"""ICP fit — does a lead match what the user sells?

Shown as a chip; NEVER changes the A–F rank (per design). Keyless keyword match over
the lead's industry + company + the "intent" form answer ("what service are you looking
for"). Returns None when no ICP is configured (so the UI shows nothing).
"""
from __future__ import annotations

import re

from typing import Dict, Optional


def icp_is_empty(icp: Optional[Dict]) -> bool:
    if not icp:
        return True
    return not (icp.get("targetIndustries") or icp.get("goodSignals"))


def _intent_text(lead: Dict) -> str:
    for e in (lead.get("extras") or []):
        if e.get("tag") == "intent":
            return " " + str(e.get("a", ""))
    return ""


def _coerce_terms(terms):
    """Tolerate a list, a bare string, or junk — always return a list of strings."""
    if isinstance(terms, str):
        return [terms]
    if isinstance(terms, list):
        return [str(t) for t in terms]
    return []


def _first_match(haystack: str, terms) -> str:
    for t in _coerce_terms(terms):
        t = t.strip().lower()
        if t and re.search(r"\b" + re.escape(t) + r"\b", haystack):
            return t
    return ""


def compute_fit(lead: Dict, icp: Optional[Dict]) -> Optional[Dict]:
    """Return {'level': strong|maybe|off, 'why': str} or None if no ICP set."""
    if icp_is_empty(icp):
        return None
    haystack = " ".join([
        str(lead.get("industry", "")), str(lead.get("company", "")), _intent_text(lead),
    ]).lower()

    anti = _first_match(haystack, icp.get("antiSignals", []))
    target = _first_match(haystack, icp.get("targetIndustries", []))
    good = _first_match(haystack, icp.get("goodSignals", []))

    if target and not anti:
        return {"level": "strong", "why": "matched: " + target}
    if anti and not target:
        return {"level": "off", "why": "anti-signal: " + anti}
    if good and not anti:
        return {"level": "maybe", "why": "signal: " + good}
    if anti:
        return {"level": "off", "why": "anti-signal: " + anti}
    return {"level": "off", "why": "no ICP match"}
