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
import re
from pathlib import Path

from . import config as C, data as D

PATTERN = "suggested_updates_*.json"
CONFIDENCE_ORDER = {"high": 0, "medium": 1, "low": 2}


def suggestion_id(generated: str, *parts) -> str:
    """Stable id for a suggestion in a given run (used when the file doesn't carry one)."""
    raw = "|".join([str(generated), *[str(p) for p in parts]])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _glob(folder: Path) -> list[Path]:
    return sorted(folder.glob(PATTERN)) if folder.exists() else []


def files(folder: Path = None) -> list[Path]:
    """Suggestion files, oldest first. Without a folder: data/suggestions on Frank's computer, or, where that folder
    has none (the online copy, since data/suggestions is not in git), the shareable copies in data/suggestions_shared."""
    if folder is not None:
        return _glob(folder)
    return _glob(C.SUGGESTIONS_DIR) or _glob(C.SUGGESTIONS_SHARED_DIR)


def using_shared_copy() -> bool:
    """True when the page shows the shareable copies (the online app) rather than the working files."""
    return not _glob(C.SUGGESTIONS_DIR) and bool(_glob(C.SUGGESTIONS_SHARED_DIR))


_PUBLIC_LINK = ("https://go.boarddocs.com/",)
_EVIDENCE = re.compile(r"\s*Evidence link: \S+")


def _strip(src: dict) -> dict:
    s = dict(src)
    if not str(s.get("link") or "").startswith(_PUBLIC_LINK):
        s["link"] = ""
    return s


def share(src_dir: Path = None, dst_dir: Path = None) -> list[Path]:
    """Write shareable copies of the suggestion files for GitHub and the online app: Outlook, SharePoint and other
    private links are removed (public BoardDocs links stay), and so are evidence links in review notes. Copies whose
    source file is gone are deleted. Returns the files written."""
    src_dir, dst_dir = src_dir or C.SUGGESTIONS_DIR, dst_dir or C.SUGGESTIONS_SHARED_DIR
    dst_dir.mkdir(parents=True, exist_ok=True)
    written, names = [], set()
    for f in _glob(src_dir):
        d = json.loads(f.read_text(encoding="utf-8"))
        for s in d.get("suggestions", []) + d.get("new_activity_candidates", []):
            s["sources"] = [_strip(x) for x in s.get("sources", [])]
            if s.get("review_note"):
                s["review_note"] = _EVIDENCE.sub("", s["review_note"])
        d["shared_copy"] = "Links to Outlook, SharePoint and other private pages removed for sharing."
        out = dst_dir / f.name
        out.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
        written.append(out)
        names.add(f.name)
    for old in _glob(dst_dir):
        if old.name not in names:
            old.unlink()
    return written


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
