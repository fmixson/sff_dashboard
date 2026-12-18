"""Owner changes decided by another VP in an Excel approval sheet ("SFF owner changes - <VP>.xlsx" on OneDrive).

A manager said "Am I the right person? No" in their update sheet and named someone. Frank decides most of these on
Suggested updates; ones another VP must decide go in this sheet instead. The weekly run reads the sheet and copies
each answer to data/suggestions/owner_decisions.json, which counts as decided exactly like a decision on the page.

Build (from the project folder; reads data/suggestions/ and data/sff.db, writes only the .xlsx):
    python -m tools.owner_approvals build --vp "Robyn Brammer" --ids 0a1b2c3d4e5f ... --out "SFF owner changes - Robyn Brammer.xlsx"
    (--ids: reassignment ids; omit to include every owner change nobody has decided yet)
Read (prints the new decisions as JSON; the run appends them to owner_decisions.json):
    python -m tools.owner_approvals read --vp "Robyn Brammer" --sheet "<downloaded .xlsx>"
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from sff import config as C, suggestions as SG

NAVY, YELLOW, GREY = "FF1E2761", "FFFFF2CC", "FFF2F2F2"
ACCEPT, KEEP = "Accept new owner", "Keep with manager"
HEADERS = ["School year", "Activity", "Manager who said it isn't theirs", "Who they named",
           "New owner (edit if needed)", "New owner's email", "Your decision", "Comments"]
WIDTHS = dict(zip("ABCDEFGH", [10, 55, 20, 30, 22, 28, 20, 30]))


def pending_moves(ids: list[str] | None = None) -> list[tuple[str, dict]]:
    """[(run file, reassignment)] not yet decided, optionally only the given ids."""
    done = {r["suggestion_id"] for r in SG.all_decisions()}
    out = []
    for f in SG.files(C.SUGGESTIONS_DIR):
        d = SG.load(f)
        for m in d.get("reassignments", []):
            if m["id"] not in done and (not ids or m["id"] in ids):
                out.append((f.name, m))
    return out


def school_year(fy: str) -> str:
    y = int(str(fy)[2:])
    return f"20{y - 1:02d}-{y:02d}"


def build(vp: str, out: Path, ids: list[str] | None = None) -> dict:
    moves = pending_moves(ids)
    wb = openpyxl.Workbook()
    ins = wb.active
    ins.title = "Instructions"
    ins.column_dimensions["A"].width = 110
    lines = [
        f"Students First Framework: activity owner changes for {vp}",
        "",
        "Each spring and fall, the manager responsible for each SFF activity gives a short update on it. In their "
        "update sheets, some managers said an activity isn't theirs and named who should answer instead. Before we "
        "send that person a sheet, the VP over the area needs to agree.",
        "",
        "What to do (about 5 minutes):",
        "1. Go to the 'Owner changes' tab. Each row is one activity and who the manager named.",
        "2. Check the yellow 'New owner' and email cells. Change them if someone else should answer; when the manager "
        "named a group or an office, type the one person who should answer.",
        f"3. Under 'Your decision', choose '{ACCEPT}' or '{KEEP}' (the manager keeps answering for it).",
        "4. Just save the file. Each week we pick up your answers: for each accepted row, the new owner gets an update "
        "sheet and an email from Frank.",
        "",
        "Questions or a better person to ask? Use the Comments column or reply to Frank's email.",
    ]
    for i, line in enumerate(lines, 1):
        c = ins.cell(i, 1, line or None)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if i == 1:
            c.font = Font(bold=True, size=14)

    ws = wb.create_sheet("Owner changes")
    for j, h in enumerate(HEADERS, 1):
        c = ws.cell(1, j, h)
        c.fill = PatternFill("solid", fgColor=NAVY)
        c.font = Font(bold=True, color="FFFFFFFF")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for col, w in WIDTHS.items():
        ws.column_dimensions[col].width = w
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "C2"
    org = wb.create_sheet("Original")
    org.append(["Row", "Reassignment id", "Run file", "Activity ID", "Built"])
    yellow, grey = PatternFill("solid", fgColor=YELLOW), PatternFill("solid", fgColor=GREY)
    built = datetime.now().date().isoformat()
    for i, (run, m) in enumerate(moves, 2):
        vals = [school_year(m.get("fiscal_year", "FY27")), m.get("activity"), m.get("from_manager"),
                m.get("named_owner"), m.get("suggested_owner") or None, m.get("suggested_email") or None, None, None]
        for j, v in enumerate(vals, 1):
            c = ws.cell(i, j, v)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.fill = yellow if j >= 5 else grey
        ws.row_dimensions[i].height = 45
        org.append([i, m["id"], run, m["activity_key"], built])
    dv = DataValidation(type="list", formula1=f'"{ACCEPT},{KEEP}"', allow_blank=True)
    dv.add(f"G2:G{len(moves) + 1}")
    ws.add_data_validation(dv)
    org.sheet_state = "hidden"
    wb.active = 1
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return {"file": str(out), "vp": vp, "rows": [{"id": m["id"], "activity_key": m["activity_key"],
                                                  "suggested_owner": m.get("suggested_owner")} for _, m in moves]}


def read(vp: str, sheet: Path) -> dict:
    """New decisions in the sheet (skips rows with no decision and ones already decided anywhere)."""
    wb = openpyxl.load_workbook(sheet, data_only=True)
    ws, org = wb["Owner changes"], wb["Original"]
    meta = {r[0]: r for r in org.iter_rows(min_row=2, values_only=True) if r[0]}
    done = {r["suggestion_id"] for r in SG.all_decisions()}
    new, problems = [], []
    now = datetime.now().isoformat(timespec="seconds")
    for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
        if i not in meta:
            continue
        _, rid, run, key, _ = meta[i]
        choice = str(row[6] or "").strip()
        owner, email = str(row[4] or "").strip(), str(row[5] or "").strip()
        comment = str(row[7] or "").strip()
        if not choice or rid in done:
            if comment and rid not in done:
                problems.append({"activity_key": key, "issue": "comment, no decision", "comment": comment})
            continue
        if choice.lower().startswith("accept"):
            if not owner or not re.match(r"[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                problems.append({"activity_key": key, "issue": "accepted without a name and email", "comment": comment})
                continue
            new.append({"suggestion_id": rid, "source_file": run, "activity_key": key, "decision": SG.OWNER_ACCEPTED,
                        "saved_status": f"{owner} <{email}>", "decided_by": f"{vp} (approval sheet)",
                        "timestamp": now, "via": sheet.name, "comment": comment or None})
        elif choice.lower().startswith("keep"):
            new.append({"suggestion_id": rid, "source_file": run, "activity_key": key, "decision": SG.OWNER_KEPT,
                        "saved_status": None, "decided_by": f"{vp} (approval sheet)", "timestamp": now,
                        "via": sheet.name, "comment": comment or None})
        else:
            problems.append({"activity_key": key, "issue": f"unclear decision: {choice}", "comment": comment})
    return {"vp": vp, "new_decisions": new, "problems": problems,
            "rows": len(meta), "answered": sum(1 for r in ws.iter_rows(min_row=2, values_only=True) if r[6])}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--vp", required=True)
    b.add_argument("--ids", nargs="*")
    b.add_argument("--out", required=True)
    r = sub.add_parser("read")
    r.add_argument("--vp", required=True)
    r.add_argument("--sheet", required=True)
    a = p.parse_args()
    res = build(a.vp, Path(a.out), a.ids) if a.cmd == "build" else read(a.vp, Path(a.sheet))
    print(json.dumps(res, indent=1, default=str))
