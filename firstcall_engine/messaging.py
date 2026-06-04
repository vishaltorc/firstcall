"""Screened-call WhatsApp opener — Python port of FirstCall.html's waText / waLink.

The sender is the source of truth (the board's toolbar field); pass it explicitly here.
First name is auto-extracted and falls back to "there" on junk/numeric names.
"""
from __future__ import annotations

import re
from urllib.parse import quote

_DEFAULT_SENDER = "the team at FirstCall"


def first_name(name: str) -> str:
    n = re.sub(r"[_#~*]", "", str(name or "")).strip()
    tok = n.split()[0] if n.split() else ""
    if not tok or re.fullmatch(r"\d+", tok):
        return "there"
    return tok


def wa_text(name: str, sender_name: str = "") -> str:
    sender = (sender_name or "").strip() or _DEFAULT_SENDER
    return (
        "Hi " + first_name(name) + ", this is " + sender + ". I tried calling about the "
        "enquiry you submitted with us, but couldn't get through — looks like your phone "
        "screens unknown numbers, so I'm reaching you here instead. When's a good time for a "
        "quick call today or tomorrow?"
    )


def wa_link(phone: str, name: str = None, sender_name: str = "") -> str:
    num = re.sub(r"^\+", "", re.sub(r"[^\d+]", "", str(phone or "")))
    base = "https://wa.me/" + num
    if name is None:
        return base
    return base + "?text=" + quote(wa_text(name, sender_name))
