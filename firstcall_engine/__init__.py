"""FirstCall engine — local CSV→ranked-leads + research dossier for Meta lead-gen exports.

Required path is stdlib-only. See the individual modules:
  parsing   — Meta CSV → raw lead dicts (UTF-16 / TSV / p: / header-map)
  dedup     — phone_key (last 10 digits) + grouping
  cleaner   — title-case, filler strip, industry detection, junk/echo flagging
  scoring   — A–F closing-probability heuristic
  messaging — screened-call WhatsApp opener
  tracker   — firstcall_tracker_v1 JSON load/save (wire-compatible with the board)
  research  — Google/Reddit/web dossier with SQLite cache (Reddit keyless)
  pipeline  — csv → parse → dedup → clean → score → [research] → enriched leads
  cli       — `firstcall research|score`
"""

__version__ = "0.1.0"
