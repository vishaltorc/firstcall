"""Phone-based de-duplication — mirrors FirstCall.html's phoneKey / leadId logic."""
from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Set


def phone_key(raw: str) -> str:
    """Last 10 digits — robust to +91, the 'p:' prefix and spaces."""
    digits = re.sub(r"\D", "", raw or "")
    return digits[-10:] if len(digits) >= 10 else digits


def norm_echo(s: str) -> str:
    """Lowercase, alphanumeric-only — used to detect a field echoing the name."""
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _stable_hash(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:10]


def lead_id(lead: Dict) -> str:
    """Deterministic id: phone-keyed when possible, else a stable content hash."""
    key = phone_key(lead.get("mobile", "")) or phone_key(lead.get("work", ""))
    if key:
        return "lead-" + key
    basis = (lead.get("name", "") or "") + (lead.get("email", "") or "") + str(lead.get("_row", ""))
    return "lead-x" + _stable_hash(basis)


def group_by_id(leads: List[Dict]) -> Dict[str, List[Dict]]:
    """Group raw leads by lead_id, preserving order of first appearance."""
    groups: Dict[str, List[Dict]] = {}
    for lead in leads:
        groups.setdefault(lead_id(lead), []).append(lead)
    return groups


def known_phone_keys(leads: List[Dict]) -> Set[str]:
    """Set of 10-digit phone keys present across the given leads."""
    keys: Set[str] = set()
    for lead in leads:
        for field in ("mobile", "work"):
            k = phone_key(lead.get(field, ""))
            if len(k) == 10:
                keys.add(k)
    return keys
