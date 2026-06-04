"""Tracker state I/O — wire-compatible with FirstCall.html's Backup/Restore.

Schema ``firstcall_tracker_v1``: {schema, exportedAt, leads: {id: rec}, deleted: {id: {reason, at}}}.
Soft-delete only (F-tier leads stay accessible), mirroring the board.
"""
from __future__ import annotations

import datetime
import json
from typing import Dict, Optional

from .dedup import known_phone_keys  # re-exported: documented to live here for cross-import dedup

SCHEMA = "firstcall_tracker_v1"

__all__ = ["SCHEMA", "new_state", "load_tracker", "save_tracker",
           "delete_lead", "restore_lead", "known_phone_keys", "tracker_phone_keys"]


def _now() -> str:
    return datetime.datetime.now().isoformat()


def new_state() -> Dict:
    return {"leads": {}, "deleted": {}}


def load_tracker(path) -> Dict:
    """Load a tracker backup, validating the schema. Returns {'leads':..., 'deleted':...}."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError("Not a FirstCall tracker backup (schema mismatch).")
    return {"leads": data.get("leads") or {}, "deleted": data.get("deleted") or {}}


def save_tracker(path, leads: Dict, deleted: Optional[Dict] = None, exported_at: Optional[str] = None) -> Dict:
    payload = {"schema": SCHEMA, "exportedAt": exported_at or _now(),
               "leads": leads or {}, "deleted": deleted or {}}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    return payload


def delete_lead(state: Dict, lead_id: str, reason: str = "", at: Optional[str] = None) -> Dict:
    """Soft-delete: record a reason; never remove the underlying record."""
    state.setdefault("deleted", {})[lead_id] = {"reason": reason, "at": at or _now()}
    return state


def restore_lead(state: Dict, lead_id: str) -> Dict:
    state.get("deleted", {}).pop(lead_id, None)
    return state


def tracker_phone_keys(state: Dict) -> set:
    """Phone keys inferred from tracker record ids (ids are 'lead-<10 digits>')."""
    keys = set()
    for lead_id in (state.get("leads") or {}):
        digits = lead_id[5:] if lead_id.startswith("lead-") else ""
        if len(digits) == 10 and digits.isdigit():
            keys.add(digits)
    return keys
