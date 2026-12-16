"""Suggested activity updates found by the weekly update search (BoardDocs, the President's Board Updates, Outlook).

The search writes data/suggestions/suggested_updates_YYYY-MM-DD.json; people review it on "Suggested updates" in
SFF at a Glance. Nothing reaches the dashboard until someone accepts a suggestion there. No Streamlit imports.

File format (one file per run):
    {"generated": "2026-12-04", "window": {...}, "rules": "...",
     "suggestions": [{"id", "activity_key", "fiscal_year", "strategy", "activity", "current_status",
                      "suggested_status", "what_has_happened", "confidence": "high|medium|low", "review_note",
                      "sources": [{"type", "title", "date", "link"}]}],
     "new_activity_candidates": [{"id", "title", "suggested_strategy", "amount", "status_note", "sources": [...]}]}

A suggestion may also carry "approved_by" (the manager who chose "Yes" under "Approve this finding?" in their update
sheet) and "replaces" (["<run file>:<suggestion id>", ...], the search suggestion it came from). Approved suggestions are
listed together on the page and saved in one click under the manager's name; the replaced ones are marked decided.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import config as C, data as D

PATTERN = "suggested_updates_*.json"
CONFIDENCE_ORDER = {"high": 0, "medium": 1, "low": 2}


def suggestion_id(generated: str, *parts) -> str:
    """Stable id for a suggestion in a given run (used when the file doesn't carry one)."""
    raw = "|".join([str(generated), *[str(p) for p in parts]])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def files(folder: Path = None) -> list[Path]:
    folder = folder or C.SUGGESTIONS_DIR
    return sorted(folder.glob(PATTERN)) if folder.exists() else []


def load(path: Path) -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    gen = d.get("generated", Path(path).stem)
    for s in d.get("suggestions", []):
        s.setdefault("id", suggestion_id(gen, s.get("activity_key"), s.get("suggested_status"),
                                         s.get("what_has_happened")))
    for n in d.get("new_activity_candidates", []):
        n.setdefault("id", suggestion_id(gen, "new", n.get("title")))
    d["_file"] = Path(path).name
    return d


def pending(d: dict) -> tuple[list[dict], list[dict], dict]:
    """Suggestions and new-activity candidates in d that nobody has decided on yet, plus {id: decision row}."""
    dec = D.load_suggestion_decisions()
    done = {r.suggestion_id: r._asdict() for r in dec.itertuples()} if not dec.empty else {}
    sug = [s for s in d.get("suggestions", []) if s["id"] not in done]
    sug.sort(key=lambda s: (CONFIDENCE_ORDER.get(s.get("confidence"), 3), str(s.get("strategy"))))
    new = [n for n in d.get("new_activity_candidates", []) if n["id"] not in done]
    return sug, new, done


def pending_count() -> int:
    """How many suggestions in the newest file still need a decision (0 if there is no file)."""
    fs = files()
    if not fs:
        return 0
    try:
        s, n, _ = pending(load(fs[-1]))
    except (OSError, ValueError, FileNotFoundError):
        return 0
    return len(s) + len(n)
