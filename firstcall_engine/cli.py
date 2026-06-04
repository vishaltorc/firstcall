"""`firstcall` CLI — score or research a Meta lead-gen CSV; writes a board-readable leads.json."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

from . import pipeline


def _counts(leads: List[Dict]) -> Dict[str, int]:
    d = {k: 0 for k in "ABCDF"}
    for lead in leads:
        d[lead["priority"]] = d.get(lead["priority"], 0) + 1
    return d


def _default_out(csv_path: str) -> str:
    return str(Path(csv_path).with_suffix(".json"))


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="firstcall",
        description="FirstCall — clean, score (A–F) and research Meta lead-gen CSVs locally.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, help_ in (("research", "score + Google/Reddit/web dossier"),
                        ("score", "clean + score only (no network)")):
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("csv", help="path to the Meta lead-gen CSV export")
        sp.add_argument("-o", "--out", default=None, help="output JSON path (default: <csv>.json)")
        sp.add_argument("--icp", default=None, help="path to an icp.json; adds an ICP 'fit' read per lead")
        if name == "research":
            sp.add_argument("--no-google", action="store_true", help="skip Google Places")
            sp.add_argument("--no-web", action="store_true", help="skip SerpAPI web search")
            sp.add_argument("--limit", type=int, default=None, help="only research the top N leads")
            sp.add_argument("--refresh", action="store_true", help="ignore the SQLite cache")
    icp_p = sub.add_parser("icp", help="derive an ICP from your website -> icp.json")
    icp_p.add_argument("url", help="your company website URL")
    icp_p.add_argument("-o", "--out", default="icp.json", help="output path (default: icp.json)")
    icp_p.add_argument("--no-ai", action="store_true", help="skip the optional AI refinement")
    return ap


def _run_icp(args) -> int:
    from . import icp as icp_mod
    if not args.no_ai and os.environ.get("ANTHROPIC_API_KEY"):
        print("\u2139 AI refinement ON: up to ~6 KB of %s's page text will be sent to "
              "api.anthropic.com. Use --no-ai to stay fully local." % args.url, file=sys.stderr)
    try:
        data = icp_mod.derive_icp(args.url, use_ai=not args.no_ai)
    except Exception as e:  # noqa: BLE001 - any fetch/parse failure should exit cleanly
        print("Couldn't derive ICP from %s: %s" % (args.url, e), file=sys.stderr)
        return 2
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    try:
        os.chmod(args.out, 0o600)
    except OSError:
        pass
    inds = ", ".join(data.get("targetIndustries", []))
    print("ICP written -> %s" % args.out)
    print("  what you sell: %s" % ((data.get("sell") or "")[:80] or "(none extracted)"))
    print("  target industries: %s" % (inds or "(none found - edit the file, or set ANTHROPIC_API_KEY for sharper results)"))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    if args.cmd == "icp":
        return _run_icp(args)
    out = args.out or _default_out(args.csv)
    do_research = args.cmd == "research"

    icp = None
    if getattr(args, "icp", None):
        try:
            with open(args.icp, encoding="utf-8") as f:
                icp = json.load(f)
        except (OSError, ValueError) as e:
            print("Couldn't read --icp file: %s" % e, file=sys.stderr)
            return 2

    if do_research:
        svc = ["Reddit"]
        if not getattr(args, "no_google", False) and os.environ.get("GOOGLE_MAPS_API_KEY"):
            svc.append("Google")
        if not getattr(args, "no_web", False) and os.environ.get("SERPAPI_API_KEY"):
            svc.append("SerpAPI")
        print("\u2139 research sends each lead's business/personal name to: %s. "
              "Phone & email never leave your machine." % ", ".join(svc), file=sys.stderr)

    def progress(lead: Dict) -> None:
        verdict = lead.get("research", {}).get("verdict", "")
        print("  %s  %-22.22s  %s" % (lead["priority"], lead["name"], verdict))

    try:
        leads = pipeline.build_leads(
            args.csv,
            do_research=do_research,
            use_google=not getattr(args, "no_google", False),
            use_web=not getattr(args, "no_web", False),
            limit=getattr(args, "limit", None),
            refresh=getattr(args, "refresh", False),
            icp=icp,
            progress=progress if do_research else None,
        )
    except FileNotFoundError:
        print("File not found: %s" % args.csv, file=sys.stderr)
        return 2

    if not leads:
        print("No leads found — is this a Meta lead-gen CSV export?", file=sys.stderr)
        return 2

    for lead in leads:
        lead.pop("_signal", None)  # internal ranking tiebreaker — keep it out of the artifact
    with open(out, "w", encoding="utf-8") as f:
        json.dump(leads, f, indent=2, ensure_ascii=False)

    c = _counts(leads)
    print("%d leads · A:%d B:%d C:%d D:%d F:%d → %s"
          % (len(leads), c["A"], c["B"], c["C"], c["D"], c["F"], out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
