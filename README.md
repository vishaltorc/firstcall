# FirstCall

**Know which Meta (Facebook / Instagram) leads are worth calling.** FirstCall turns a Meta lead-gen CSV export
into a ranked **A–F call list** — it scores every lead, flags junk, cleans messy fields, shows which leads fit
*what you sell*, and gives one-click call / WhatsApp with a screened-call opener pre-filled. **Your lead data
never leaves your machine.**

Two parts, both in this repo:

- **[`FirstCall.html`](./FirstCall.html)** — a single-file, no-build board. Open it in a browser (or drop it on
  any static host). Load your CSV → instantly-scored, click-to-call list with a built-in tracker. Nothing is uploaded.
- **[`firstcall_engine/`](./firstcall_engine)** — an optional local Python CLI that adds a **research dossier**
  per lead (Google listing, Reddit chatter, web mentions, one-line verdict) and can derive your ICP from your website.

## Quickstart — the board (no install)

1. Open `FirstCall.html` in any modern browser (double-click it, or deploy to Netlify Drop / GitHub Pages).
2. Click **Try sample leads** to see the A–F spread, or **Load my CSV** to import your own Meta export
   (it handles Meta's UTF-16 / tab format automatically).
3. Click **🎯 My offer** so each lead gets a fit chip. Then call / WhatsApp / track — all in the browser.

## The research engine (optional Python CLI)

The local engine turns a Meta CSV into a ranked, cleaned, **research-enriched** `leads.json` the board reads.
Everything runs on your machine; lead data is only ever sent to a third party during an explicit
`firstcall research` lookup.

## Install

```bash
pip install -e ".[dev]"     # from this directory (or: pip install firstcall-engine once published)
```

Required path is **stdlib-only** — no third-party packages needed.

## Usage

```bash
# Clean + score only (no network):
firstcall score leads.csv -o leads.json

# Clean + score + research dossier (Google listing, Reddit chatter, web mentions, verdict):
firstcall research leads.csv -o leads.json

# Reddit works with no API key. To enable the paid sources, set:
export GOOGLE_MAPS_API_KEY=...     # Google Places (business rating/reviews)
export SERPAPI_API_KEY=...         # SerpAPI (web mentions)
# Without them, those sections degrade gracefully to null.

firstcall research leads.csv --no-google --no-web   # force keyless run
firstcall research leads.csv --refresh              # ignore the SQLite cache
```

Open `FirstCall.html`, click **Restore from file**, and choose the generated `leads.json` — the board loads the
leads with their research dossiers (verdict line + a collapsed *Research* panel per card).

Research API responses are cached in `~/.firstcall/research_cache.sqlite`, so re-runs are free.

## ICP fit & extra fields

FirstCall can tell you which leads fit *what you sell*, and it captures every answer your form collected.

- **Set your ICP** in the board: click **🎯 My offer** and enter what you sell + target industries (plus optional good/anti-fit signals). Each lead then shows a **fit chip** — strong / maybe / off-ICP. Fit is *shown, never ranked* (your A–F order doesn't change), and there's a **"Strong-fit only"** filter.
- **Derive your ICP from your website:**
  ```bash
  firstcall icp https://youragency.com -o icp.json   # keyless; add --no-ai to stay fully offline
  firstcall research leads.csv --icp icp.json        # or load icp.json in the board via "Restore from file"
  ```
  Keyless extraction is rough — edit it in the board. With `ANTHROPIC_API_KEY` set it's sharper (see Privacy). Override the model with `FIRSTCALL_ICP_MODEL` (default `claude-haiku-4-5-20251001`).
- **Extra form fields:** any question beyond name/company/email/phone (budget, timeline, "what service", website, role…) is captured automatically — shown under **Form answers** on each card, with high-signal ones flagged. The "what service" answer also feeds the fit read.

## Privacy — what stays local, what doesn't

- **The board (`FirstCall.html`)** never sends lead data anywhere. Parsing, cleaning, scoring, and the tracker all run in your browser; a strict Content-Security-Policy blocks any network egress.
- **`firstcall score`** is fully offline — no network calls.
- **`firstcall research`** is the *only* path that sends data off your machine, and only the lead's **business/personal name** is sent — to Reddit (always), and to Google Places / SerpAPI **only if** you set their API keys. **Phone numbers and emails never leave your machine.** The CLI prints a one-line notice listing exactly which services will be queried before it makes any call. Results cache to `~/.firstcall/research_cache.sqlite` (created `0600`).
- **`firstcall icp <url>`** fetches *your own* website (never lead data), with an SSRF guard (no private/loopback hosts) and a 2 MB cap. Keyless by default; if `ANTHROPIC_API_KEY` is set it sends up to ~6 KB of your page text to api.anthropic.com to sharpen the ICP — the CLI prints a notice first, and `--no-ai` keeps it fully offline. The generated `icp.json` never contains your API key and is written `0600`.
- Loading a `leads.json` or `icp.json` via **Restore** is safe even if the file is untrusted: the board re-derives all display fields locally, coerces imported data to strings, and never executes HTML from the file.

## Develop

```bash
pytest -q
```
