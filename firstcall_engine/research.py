"""Research dossier — Google business listing + Reddit chatter + web mentions + verdict.

Reddit is keyless. Google Places needs GOOGLE_MAPS_API_KEY; web (SerpAPI) needs
SERPAPI_API_KEY — both degrade gracefully to ``None`` when absent. Every network
call is cached in ``~/.firstcall/research_cache.sqlite`` keyed by (source, query),
so re-runs are free. All HTTP goes through the injectable ``_http_get_json`` so tests
mock the network deterministically.

Output dossier matches the schema the board renders:
  {fetchedAt, google|None, reddit, web|None, verdict, notes}
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional

CACHE_DB = Path.home() / ".firstcall" / "research_cache.sqlite"
USER_AGENT = "FirstCall/0.1 (lead research; +https://firstcall.app)"
_MISS = object()  # cache sentinel: distinguishes a stored null (real miss) from "no row yet"

_NEG = {"scam", "fraud", "fraudulent", "complaint", "complaints", "worst", "avoid", "refund",
        "cheat", "cheated", "fake", "terrible", "horrible", "ripoff", "rip-off", "sucks",
        "lawsuit", "unpaid", "scammer", "scammers", "warning", "disappointed", "useless",
        "waste", "pathetic", "bew[a]re", "blacklist"}
_POS = {"great", "excellent", "recommend", "recommended", "best", "love", "loved", "amazing",
        "awesome", "helpful", "professional", "reliable", "trusted", "genuine", "good",
        "fantastic", "wonderful", "legit"}


# --------------------------------------------------------------------------- HTTP
def _http_get_json(url: str, headers: Optional[Dict] = None, timeout: int = 10) -> Dict:
    """GET a URL and parse JSON. The single network seam — tests monkeypatch this."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(5_000_000 + 1)
        if len(raw) > 5_000_000:
            raise ValueError("research response too large")
        return json.loads(raw.decode("utf-8", errors="replace"))


# --------------------------------------------------------------------------- cache
def _conn() -> sqlite3.Connection:
    CACHE_DB.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(CACHE_DB.parent, 0o700)
    except OSError:
        pass
    existed = CACHE_DB.exists()
    conn = sqlite3.connect(str(CACHE_DB), timeout=30)
    if not existed:
        try:
            os.chmod(CACHE_DB, 0o600)  # cache holds researched business names — keep private
        except OSError:
            pass
    conn.execute("CREATE TABLE IF NOT EXISTS cache "
                 "(source TEXT, query TEXT, json TEXT, fetched_at TEXT, PRIMARY KEY (source, query))")
    return conn


def cache_get(source: str, query: str) -> Optional[Dict]:
    with _conn() as conn:
        row = conn.execute("SELECT json FROM cache WHERE source=? AND query=?", (source, query)).fetchone()
    return json.loads(row[0]) if row else _MISS


def cache_set(source: str, query: str, obj) -> None:
    with _conn() as conn:
        conn.execute("INSERT OR REPLACE INTO cache (source, query, json, fetched_at) VALUES (?,?,?,?)",
                     (source, query, json.dumps(obj), datetime.datetime.now().isoformat()))


# --------------------------------------------------------------------------- sentiment
def sentiment(text: str) -> str:
    words = set(re.findall(r"[a-z]+", (text or "").lower()))
    neg = len(words & _NEG)
    pos = len(words & _POS)
    if neg > pos:
        return "negative"
    if pos > neg:
        return "positive"
    return "neutral"


# --------------------------------------------------------------------------- sources
def research_reddit(query: str, limit: int = 5, http: Optional[Callable] = None,
                    refresh: bool = False) -> Dict:
    """Keyless Reddit search → {mentions, topPosts:[{title,url,sentiment}]}."""
    if not query:
        return {"mentions": 0, "topPosts": []}
    if not refresh:
        cached = cache_get("reddit", query)
        if cached is not _MISS:
            return cached
    url = "https://www.reddit.com/search.json?" + urllib.parse.urlencode(
        {"q": query, "limit": max(limit, 10), "sort": "relevance"})
    try:
        data = (http or _http_get_json)(url)
    except Exception:
        return {"mentions": 0, "topPosts": [], "error": "reddit fetch failed"}
    children = (data or {}).get("data", {}).get("children", [])
    posts: List[Dict] = []
    for child in children[:limit]:
        d = child.get("data", {})
        posts.append({
            "title": d.get("title", "")[:200],
            "url": "https://www.reddit.com" + d.get("permalink", ""),
            "sentiment": sentiment((d.get("title", "") + " " + d.get("selftext", ""))),
        })
    result = {"mentions": len(children), "topPosts": posts}
    cache_set("reddit", query, result)
    return result


def research_google(company: str, api_key: Optional[str] = None, http: Optional[Callable] = None,
                    refresh: bool = False) -> Optional[Dict]:
    """Google Places listing → {rating, reviewCount, snippets, placeId}; None if no key/not found."""
    api_key = api_key or os.environ.get("GOOGLE_MAPS_API_KEY")
    if not company or not api_key:
        return None
    if not refresh:
        cached = cache_get("google", company)
        if cached is not _MISS:
            return cached
    find = "https://maps.googleapis.com/maps/api/place/findplacefromtext/json?" + urllib.parse.urlencode(
        {"input": company, "inputtype": "textquery",
         "fields": "place_id,name,rating,user_ratings_total", "key": api_key})
    try:
        fp = (http or _http_get_json)(find)
        cands = (fp or {}).get("candidates", [])
        if not cands:
            cache_set("google", company, None)
            return None
        top = cands[0]
        place_id = top.get("place_id", "")
        snippets: List[str] = []
        if place_id:
            det = (http or _http_get_json)("https://maps.googleapis.com/maps/api/place/details/json?" + urllib.parse.urlencode(
                {"place_id": place_id, "fields": "rating,user_ratings_total,reviews", "key": api_key}))
            for rev in (det or {}).get("result", {}).get("reviews", [])[:3]:
                txt = (rev.get("text") or "").strip().replace("\n", " ")
                if txt:
                    snippets.append(txt[:240])
        result = {"rating": top.get("rating"), "reviewCount": top.get("user_ratings_total"),
                  "snippets": snippets, "placeId": place_id}
    except Exception:
        return None
    cache_set("google", company, result)
    return result


def research_web(query: str, api_key: Optional[str] = None, http: Optional[Callable] = None,
                 refresh: bool = False) -> Optional[Dict]:
    """SerpAPI web mentions → {topHits:[{title,url,snippet}]}; None if no key."""
    api_key = api_key or os.environ.get("SERPAPI_API_KEY")
    if not query or not api_key:
        return None
    if not refresh:
        cached = cache_get("web", query)
        if cached is not _MISS:
            return cached
    url = "https://serpapi.com/search.json?" + urllib.parse.urlencode(
        {"engine": "google", "q": query, "num": 5, "api_key": api_key})
    try:
        data = (http or _http_get_json)(url)
        hits = [{"title": r.get("title", ""), "url": r.get("link", ""), "snippet": r.get("snippet", "")}
                for r in (data or {}).get("organic_results", [])[:5]]
        result = {"topHits": hits}
    except Exception:
        return None
    cache_set("web", query, result)
    return result


# --------------------------------------------------------------------------- verdict
def compose_verdict(google: Optional[Dict], reddit: Optional[Dict], web: Optional[Dict],
                    google_checked: bool) -> str:
    parts: List[str] = []
    if google:
        rating = google.get("rating")
        if rating:
            rc = google.get("reviewCount")
            parts.append("verified business · %s★%s" % (rating, " (%d reviews)" % rc if rc else ""))
        else:
            parts.append("listed business")
    elif google_checked:
        parts.append("no Google listing found")

    if reddit:
        if reddit.get("error"):
            parts.append("Reddit unavailable")
        else:
            n = reddit.get("mentions", 0)
            if n:
                neg = sum(1 for p in reddit.get("topPosts", []) if p.get("sentiment") == "negative")
                parts.append("%d negative Reddit thread%s" % (neg, "s" if neg != 1 else "") if neg
                             else "no negative Reddit chatter (%d mention%s)" % (n, "s" if n != 1 else ""))
            else:
                parts.append("no Reddit mentions")

    if web and web.get("topHits"):
        parts.append("%d web mention%s" % (len(web["topHits"]), "s" if len(web["topHits"]) != 1 else ""))

    return " · ".join(parts) if parts else "no public signals found"


# --------------------------------------------------------------------------- orchestrator
def research(company: str, name: str = "", *, use_google: bool = True, use_web: bool = True,
             http: Optional[Callable] = None, refresh: bool = False) -> Dict:
    """Assemble the dossier for one lead. Reddit always runs; Google/web gated by keys."""
    query = (company or name or "").strip()
    google_key = os.environ.get("GOOGLE_MAPS_API_KEY") if use_google else None
    web_key = os.environ.get("SERPAPI_API_KEY") if use_web else None
    notes: List[str] = []

    reddit = research_reddit(query, http=http, refresh=refresh)
    if reddit.get("error"):
        notes.append("Reddit unavailable (blocked or offline) — runs better from a residential IP")
    google = research_google(company, api_key=google_key, http=http, refresh=refresh) if google_key else None
    web = research_web(query, api_key=web_key, http=http, refresh=refresh) if web_key else None

    if not google_key:
        notes.append("Google not checked — set GOOGLE_MAPS_API_KEY" if use_google else "Google skipped (--no-google)")
    if not web_key:
        notes.append("Web not checked — set SERPAPI_API_KEY" if use_web else "Web skipped (--no-web)")

    return {
        "fetchedAt": datetime.datetime.now().isoformat(),
        "google": google,
        "reddit": reddit,
        "web": web,
        "verdict": compose_verdict(google, reddit, web, google_checked=bool(google_key)),
        "notes": notes,
    }
