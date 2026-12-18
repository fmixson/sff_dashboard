"""Suggested activity updates found by the weekly update search (BoardDocs, the President's Board Updates, Outlook).

The search writes data/suggestions/suggested_updates_YYYY-MM-DD.json; people review it on "Suggested updates" in
SFF at a Glance. Online (Neon), the same files are read from the suggestion_files table, which tools/neon_sync.py
fills from the laptop. Nothing reaches the dashboard until someone accepts a suggestion there. No Streamlit imports.

File format (one file per run):
    {"generated": "2026-12-04", "window": {...}, "rules": "...",
     "suggestions": [{"id", "activity_key", "fiscal_year", "strategy", "activity", "current_status",
                      "suggested_status", "what_has_happened", "confidence": "high|medium|low", "review_note",
                      "sources": [{"type", "title", "date", "link"}]}],
     "new_activity_candidates": [{"id", "title", "suggested_strategy", "amount", "status_note", "sources": [...]}]}

A suggestion may also carry "approved_by" (the manager who chose "Yes" under "Approve this finding?" in their update
sheet) and "replaces" (["<run file>:<suggestion id>", ...], the search suggestion it came from). Approved suggestions are
listed together on the page and saved in one click under the manager's name; the replaced ones are marked decided.

A suggestion may also carry "new_activity_text": new wording for the activity itself (for example a VP's request in an
approval sheet). Accepting it on the page saves the new wording too, as "Update activities" does.

A managers run (suggested_updates_YYYY-MM-DD_managers.json) may also carry "reassignments": rows a manager marked
"Am I the right person? No", with who they named:
    {"id", "activity_key", "fiscal_year", "strategy", "activity", "current_status", "from_manager", "named_owner",
     "suggested_owner", "suggested_email", "note", "sources": [...]}
The VP accepts or rejects each one on the page. Accepting records decision "Owner accepted" with saved_status
"Name <email>"; rejecting records "Owner kept". After acceptance, the weekly run builds an update sheet for the new
owner (tools/build_owner_sheet.py), puts an email draft in Frank's Outlook, and logs it in OWNER_LOG
(data/suggestions/owner_handoffs.json: {"handoffs": [{"decision_id", "activity_key", "owner", "email", "sheet",
"sheet_link", "draft_link", "built"}]}).

Another VP can decide owner changes in an approval sheet on OneDrive ("SFF owner changes - <VP>.xlsx", built and read
by tools/owner_approvals.py). The weekly run copies their answers to OWNER_DECISIONS
(data/suggestions/owner_decisions.json: {"decisions": [{"suggestion_id", "source_file", "activity_key", "decision",
"saved_status", "decided_by", "timestamp", "via"}]}), with the same decision values as the page. These count as
decided here exactly like decisions saved on the page.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from . import config as C, data as D, db

PATTERN = "suggested_updates_*.json"
OWNER_LOG = "owner_handoffs.json"
OWNER_DECISIONS = "owner_decisions.json"
OWNER_ACCEPTED, OWNER_KEPT = "Owner accepted", "Owner kept"
CONFIDENCE_ORDER = {"high": 0, "medium": 1, "low": 2}


def suggestion_id(generated: str, *parts) -> str:
    """Stable id for a suggestion in a given run (used when the file doesn't carry one)."""
    raw = "|".join([str(generated), *[str(p) for p in parts]])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _glob(folder: Path) -> list[Path]:
    return sorted(folder.glob(PATTERN)) if folder.exists() else []


class StoredFile:
    """A suggestion file kept in the database (online app); behaves like a Path for .name and .stem."""

    def __init__(self, name: str):
        self.name, self.stem = name, Path(name).stem

    def __repr__(self):
        return f"StoredFile({self.name!r})"


def files(folder: Path = None) -> list:
    """Suggestion files, oldest first. Online (Neon): the files tools/neon_sync.py uploaded. On the laptop:
    data/suggestions, or, where that folder has none, the shareable copies in data/suggestions_shared."""
    if folder is not None:
        return _glob(folder)
    if db.is_pg():
        names = D.stored_files()["name"].tolist()
        return [StoredFile(n) for n in sorted(n for n in names if Path(n).match(PATTERN))]
    return _glob(C.SUGGESTIONS_DIR) or _glob(C.SUGGESTIONS_SHARED_DIR)


def using_shared_copy() -> bool:
    """True when the page shows the shareable copies rather than the working files (never with Neon)."""
    if db.is_pg():
        return False
    return not _glob(C.SUGGESTIONS_DIR) and bool(_glob(C.SUGGESTIONS_SHARED_DIR))


def _read_json(name: str, folder: Path = None) -> dict:
    """A JSON file from data/suggestions on the laptop, or from the database online."""
    try:
        if db.is_pg() and folder is None:
            txt = D.stored_file(name)
            return json.loads(txt) if txt else {}
        return json.loads(((folder or C.SUGGESTIONS_DIR) / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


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
        for s in d.get("suggestions", []) + d.get("new_activity_candidates", []) + d.get("reassignments", []):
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


def load(path) -> dict:
    if isinstance(path, StoredFile):
        d = json.loads(D.stored_file(path.name) or "{}")
    else:
        path = Path(path)
        d = json.loads(path.read_text(encoding="utf-8"))
    gen = d.get("generated", path.stem)
    for s in d.get("suggestions", []):
        s.setdefault("id", suggestion_id(gen, s.get("activity_key"), s.get("suggested_status"),
                                         s.get("what_has_happened")))
    for n in d.get("new_activity_candidates", []):
        n.setdefault("id", suggestion_id(gen, "new", n.get("title")))
    for r in d.get("reassignments", []):
        r.setdefault("id", suggestion_id(gen, "owner", r.get("activity_key"), r.get("from_manager")))
    d["_file"] = path.name
    return d


def pending(d: dict) -> tuple[list[dict], list[dict], dict]:
    """Suggestions and new-activity candidates in d that nobody has decided on yet, plus {id: decision row}."""
    done = {r["suggestion_id"]: r for r in all_decisions()}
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
        d = load(fs[-1])
        s, n, done = pending(d)
    except (OSError, ValueError, FileNotFoundError):
        return 0
    return len(s) + len(n) + len(pending_reassignments(d, done))


def pending_reassignments(d: dict, done: dict) -> list[dict]:
    """Owner changes in d that the VP hasn't accepted or rejected yet (done: from pending())."""
    return [r for r in d.get("reassignments", []) if r["id"] not in done]


def owner_from_decision(saved_status: str) -> tuple[str, str]:
    """'Name <email>' (as saved when an owner change is accepted) -> (name, email)."""
    m = re.match(r"\s*(.*?)\s*<([^>]*)>\s*$", str(saved_status or ""))
    return (m.group(1), m.group(2)) if m else (str(saved_status or "").strip(), "")


def handoffs(folder: Path = None) -> list[dict]:
    """Sheets already built for accepted owner changes (the weekly run writes this log)."""
    return _read_json(OWNER_LOG, folder).get("handoffs", [])


def file_decisions(folder: Path = None) -> list[dict]:
    """Owner-change decisions another VP made in an approval sheet (copied to OWNER_DECISIONS by the weekly run)."""
    return _read_json(OWNER_DECISIONS, folder).get("decisions", [])


def all_decisions() -> list[dict]:
    """Decisions saved on the page (suggestion_decisions table) plus the ones from approval sheets, oldest first."""
    dec = D.load_suggestion_decisions()
    rows = [r._asdict() for r in dec.itertuples(index=False)] if not dec.empty else []
    rows += [{**r, "timestamp": r.get("timestamp", "")} for r in file_decisions()]
    return sorted(rows, key=lambda r: str(r.get("timestamp") or ""))


def accepted_owner_changes() -> list[dict]:
    """Accepted owner changes still waiting for a sheet: [{decision_id, activity_key, owner, email, source_file,
    decided_by, timestamp}]. The weekly run builds one sheet per owner from these."""
    built = {h.get("decision_id") for h in handoffs()}
    latest = {}
    for r in all_decisions():   # the latest decision on each owner change wins
        if r.get("decision") in (OWNER_ACCEPTED, OWNER_KEPT):
            latest[r["suggestion_id"]] = r
    out = []
    for sid, r in latest.items():
        if r["decision"] != OWNER_ACCEPTED or sid in built:
            continue
        name, email = owner_from_decision(r.get("saved_status"))
        out.append({"decision_id": sid, "activity_key": r.get("activity_key"), "owner": name, "email": email,
                    "source_file": r.get("source_file"), "decided_by": r.get("decided_by"),
                    "timestamp": r.get("timestamp")})
    return out
