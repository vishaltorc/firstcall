"""Derive an ICP (who you can sell to) from a website.

Keyless by default — extracts a one-line "what you sell" + candidate target industries
from the page's title/description/body. Sharper if ANTHROPIC_API_KEY is set (asks Claude
for a structured ICP). The result is meant to be reviewed/edited by the user, not trusted blind.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import ipaddress
import socket
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlparse
from html import unescape as _unescape
from collections import Counter
from typing import Callable, Dict, List, Optional

from .cleaner import INDUSTRY_MAP

_UA = "FirstCall/0.1 (ICP builder; +https://firstcall.app)"
_STOP = {
    "the", "and", "for", "with", "you", "your", "our", "are", "that", "this", "from", "have",
    "has", "will", "can", "all", "more", "best", "get", "we", "us", "to", "of", "in", "on",
    "a", "an", "is", "it", "as", "at", "by", "or", "be", "we're", "their", "they", "what",
    "how", "why", "who", "which", "when", "where", "help", "make", "made", "use", "using",
    "home", "about", "contact", "services", "service", "solutions", "company", "business",
}


def _is_public_host(host: str) -> bool:
    """Reject loopback / private / link-local / reserved hosts (SSRF guard)."""
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        try:
            addr = ipaddress.ip_address(info[4][0])
        except ValueError:
            return False
        if (addr.is_private or addr.is_loopback or addr.is_link_local
                or addr.is_reserved or addr.is_multicast or addr.is_unspecified):
            return False
    return bool(infos)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(newurl, code, "redirect (validate manually)", headers, fp)


def fetch_text(url: str, timeout: int = 12, _max_redirects: int = 3) -> str:
    """Fetch a URL's raw HTML (size-capped, http(s) only, no private hosts, redirects re-validated)."""
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    opener = urllib.request.build_opener(_NoRedirect)
    for _ in range(_max_redirects + 1):
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError("only http(s) URLs are allowed")
        if not _is_public_host(parsed.hostname or ""):
            raise ValueError("refusing to fetch a private/loopback address: " + str(parsed.hostname))
        req = urllib.request.Request(url, headers={"User-Agent": _UA})
        try:
            with opener.open(req, timeout=timeout) as resp:
                return resp.read(2_000_000).decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location") if e.headers else None
            if e.code in (301, 302, 303, 307, 308) and loc:
                url = urljoin(url, loc)
                continue
            raise
    raise ValueError("too many redirects")


def strip_html(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", html)
    text = re.sub(r"&[a-z]+;|&#\d+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _meta(html: str) -> Dict[str, str]:
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
    desc = re.search(r'(?is)<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']', html)
    return {"title": (title.group(1).strip() if title else ""),
            "description": (desc.group(1).strip() if desc else "")}


def derive_icp_keyless(url: str, html: str) -> Dict:
    """Best-effort ICP from page text — rough; intended to be edited by the user."""
    meta = _meta(html)
    text = strip_html(html)
    low = text.lower()
    sell = _unescape((meta["description"] or meta["title"] or text[:160])).strip()[:200]

    industries: List[str] = []
    for rx, label in INDUSTRY_MAP:
        if rx.search(low) and label.lower() not in industries:
            industries.append(label.lower())

    words = [w for w in re.findall(r"[a-z]{4,}", low) if w not in _STOP]
    common = [w for w, _ in Counter(words).most_common(8)]

    return {
        "sell": sell,
        "targetIndustries": industries[:6],
        "goodSignals": common,
        "antiSignals": [],
        "source": "website:" + url,
    }


def derive_icp_ai(url: str, text: str, api_key: str,
                  model: Optional[str] = None, http_post: Optional[Callable] = None) -> Optional[Dict]:
    """Ask Claude for a structured ICP. Best-effort; returns None on any failure."""
    model = model or os.environ.get("FIRSTCALL_ICP_MODEL", "claude-haiku-4-5-20251001")
    prompt = (
        "From this company website text, infer their Ideal Customer Profile — who they can SELL TO. "
        "Reply with ONLY compact JSON: "
        '{"sell": "<one line of what they sell>", "targetIndustries": [..], "goodSignals": [..], "antiSignals": [..]}. '
        "Use lowercase short keywords for the lists.\n\nWEBSITE TEXT:\n" + text[:6000]
    )
    body = json.dumps({
        "model": model, "max_tokens": 500,
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8")
    poster = http_post or _post_json
    data = poster("https://api.anthropic.com/v1/messages", body, {
        "x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json",
    })
    try:
        text_out = data["content"][0]["text"]
        match = re.search(r"\{.*\}", text_out, re.S)
        parsed = json.loads(match.group(0) if match else text_out)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def _post_json(url: str, body: bytes, headers: Dict, timeout: int = 30) -> Dict:
    req = urllib.request.Request(url, data=body, headers={"User-Agent": _UA, **headers})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def derive_icp(url: str, *, use_ai: bool = True, fetch: Optional[Callable] = None) -> Dict:
    """Fetch the site and derive an ICP. Keyless by default; AI-refined if a key is set."""
    html = (fetch or fetch_text)(url)
    icp = derive_icp_keyless(url, html)
    key = os.environ.get("ANTHROPIC_API_KEY")
    if use_ai and key:
        ai = derive_icp_ai(url, strip_html(html), key)
        if ai:
            if ai.get("sell"):
                icp["sell"] = str(ai["sell"])
            for k in ("targetIndustries", "goodSignals", "antiSignals"):
                v = ai.get(k)
                if isinstance(v, list):
                    icp[k] = [str(x) for x in v]
                elif isinstance(v, str) and v.strip():
                    icp[k] = [v.strip()]
            icp["source"] = "website:" + url + " (ai)"
    icp["updatedAt"] = datetime.datetime.now().isoformat()
    return icp
