"""Build an SFF activity update sheet (layout v3) for a new owner of activities that another manager passed on.

Used by the weekly update search after Frank accepts an owner change on "Suggested updates" (decision
"Owner accepted"). The sheet has the same layout as the December pilot sheets (v3), so the weekly run reads it the
same way: "My activities" (A-L, yellow cells to edit, grey search finding, "Approve this finding?") and a hidden
"Original" tab holding the status and update at send time.

Run from the project folder (it reads data/sff.db and data/suggestions/, and never writes to them):
    python -m tools.build_owner_sheet --owner "Yvette Tafoya" --keys manual#73 manual#72 \
        --due "Friday, January 8, 2027" --out "SFF activity updates - Yvette Tafoya (added 2026-12-18).xlsx"
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from sff import config as C, data as D, suggestions as SG

NAVY, YELLOW, GREY = "FF1E2761", "FFFFF2CC", "FFF2F2F2"
STATUSES = ["Not started", "In progress", "Ongoing", "Completed", "Not funded", "Cancelled"]
HEADERS = ["Activity ID", "School year", "SFF strategy", "Activity", "Status (edit if needed)",
           "Update: what has happened (edit, add to or replace)", "Also found by our search (not on the dashboard yet)",
           "Approve this finding? (Yes puts it on the dashboard)", "Am I the right person?", "If not, who?",
           "Evidence link (optional)", "Comments or questions"]
WIDTHS = dict(zip("ABCDEFGHIJKL", [12, 10, 9, 50, 15, 70, 40, 16, 12, 20, 24, 13]))


def school_year(fy: str) -> str:
    y = int(str(fy)[2:])
    return f"20{y - 1:02d}-{y:02d}"


def newest_findings(keys: set[str], folder: Path = None) -> dict[str, tuple[str, dict]]:
    """Newest pending search suggestion per activity (weekly runs only; skips decided ones and ones a manager already
    approved in a sheet)."""
    dec = D.load_suggestion_decisions()
    done = set(dec["suggestion_id"].astype(str)) if not dec.empty else set()
    fs = SG.files(folder or C.SUGGESTIONS_DIR)
    for f in fs:   # findings a manager already approved in a sheet are on their way to the dashboard
        if f.stem.endswith("_managers"):
            for s in SG.load(f).get("suggestions", []):
                done.update(str(x).rpartition(":")[2] for x in s.get("replaces", []))
    out = {}
    for f in fs:
        if f.stem.endswith("_managers"):
            continue
        d = SG.load(f)
        for s in d.get("suggestions", []):
            if s["activity_key"] in keys and s["id"] not in done and not s.get("approved_by"):
                out[s["activity_key"]] = (f.name, s)   # files are oldest first, so the newest wins
    return out


def instructions(owner: str, due: str) -> list[str]:
    return [
        f"Students First Framework: activity updates for {owner}",
        "",
        "Why: as part of our Students First Framework process, we are reaching out to you to verify that our activities "
        "are being carried out. Each activity on the SFF dashboard needs a short, current update from the manager "
        "responsible for it. A colleague told us you are the right person for the activities in this sheet.",
        "",
        "What to do (about 15 minutes):",
        "1. Go to the 'My activities' tab. Each row is one activity the college funded or committed to under the SFF.",
        "2. The two yellow columns already show what the dashboard says today: the status and the update text. Edit them "
        "so they are correct and current. Change, add to or delete any of the text. If the update cell is empty, write "
        "one or two sentences. Numbers and dates help (for example, 'Workshops held Oct 9 and Nov 6; 140 students "
        "attended').",
        "3. If nothing has changed and the yellow cells are right, leave them as they are.",
        "4. The grey column shows what our search of Board updates and email found that is not on the dashboard yet, "
        "with the status it suggests. If it's right, choose 'Yes' in the next column: it goes onto the dashboard under "
        "your name, and you don't need to retype it. If it's wrong or only partly right, choose 'No' and fix the yellow "
        "cells or say why in Comments.",
        "5. If the row isn't yours, choose 'No' under 'Am I the right person?' and tell us who is.",
        "6. Optional: paste a link to a flyer, report, agenda or data.",
        "7. Something you're doing for the SFF isn't listed? Add it on a new row at the bottom: leave Activity ID "
        "blank, type the SFF strategy if you know it (for example B.4), describe the activity, choose a status and say "
        "what has happened. It comes to us as a possible new activity.",
        "",
        f"Due: {due}. Just save the file; Frank's office will pick up the answers. Findings you approve go onto the "
        "dashboard as they are; your other edits replace the text on the dashboard after Frank's office reviews them.",
        "",
        "If anything is confusing, say so in the last column or reply to the email.",
        "",
        "Status choices:",
        "Not started: no work yet.",
        "In progress: started, but not fully in place yet.",
        "Ongoing: fully in place and running this year (a program or service that continues each year).",
        "Completed: one-time work that is finished (for example, a purchase made or a system launched).",
        "Not funded / Cancelled: the activity will not happen. Say why under 'Update'.",
    ]


def build(owner: str, keys: list[str], due: str, out: Path, built: str = None) -> dict:
    built = built or date.today().isoformat()
    acts = D.with_activity_status(D.all_activities(D.load_requests()), D.load_activity_status())
    acts = acts.set_index("activity_key")
    missing = [k for k in keys if k not in acts.index]
    keys = [k for k in keys if k in acts.index]
    keys.sort(key=lambda k: (-int(str(acts.loc[k, "fiscal_year"])[2:]), str(acts.loc[k, "strategy"])))
    finds = newest_findings(set(keys))

    wb = openpyxl.Workbook()
    ins = wb.active
    ins.title = "Instructions"
    ins.column_dimensions["A"].width = 110
    for i, line in enumerate(instructions(owner, due), 1):
        c = ins.cell(i, 1, line or None)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if i == 1:
            c.font = Font(bold=True, size=14)

    ws = wb.create_sheet("My activities")
    for j, h in enumerate(HEADERS, 1):
        c = ws.cell(1, j, h)
        c.fill = PatternFill("solid", fgColor=NAVY)
        c.font = Font(bold=True, color="FFFFFFFF")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for col, w in WIDTHS.items():
        ws.column_dimensions[col].width = w
    ws.row_dimensions[1].height = 45
    ws.freeze_panes = "E2"

    org = wb.create_sheet("Original")
    for j, h in enumerate(["Activity ID", "Status at send", "Update at send", "Built", "Search finding (run:id)"], 1):
        org.cell(1, j, h)

    yellow, grey = PatternFill("solid", fgColor=YELLOW), PatternFill("solid", fgColor=GREY)
    approve_cells = []
    for i, k in enumerate(keys, 2):
        r = acts.loc[k]
        status = r["activity_status"] if r["activity_status"] in STATUSES else "Not started"
        outcome = "" if pd.isna(r.get("outcome")) else str(r.get("outcome") or "")
        run, s = finds.get(k, (None, None))
        finding = f"Suggested status: {s['suggested_status']}. {s['what_has_happened']}" if s else None
        vals = [k, school_year(r["fiscal_year"]), r["strategy"], r["activity"], status, outcome or None, finding,
                None, None, None, None, None]
        for j, v in enumerate(vals, 1):
            c = ws.cell(i, j, v)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if j in (5, 6, 9, 10, 11, 12) or (j == 8 and finding):
                c.fill = yellow
            elif j in (7, 8):
                c.fill = grey
                if j == 7:
                    c.font = Font(color="FF595959")
        if finding:
            approve_cells.append(f"H{i}")
        ws.row_dimensions[i].height = 45
        org.append([k, status, outcome or None, built, f"{run}:{s['id']}" if s else None])
    n = len(keys) + 1
    dv = DataValidation(type="list", formula1='"' + ",".join(STATUSES) + '"', allow_blank=True)
    dv.add(f"E2:E{n}")
    yn = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
    yn.add(f"I2:I{n}")
    for a in approve_cells:
        yn.add(a)
    ws.add_data_validation(dv)
    ws.add_data_validation(yn)
    org.sheet_state = "hidden"
    wb.active = 1
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return {"file": str(out), "owner": owner, "rows": keys, "missing": missing,
            "findings": {k: f"{v[0]}:{v[1]['id']}" for k, v in finds.items()}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--owner", required=True)
    p.add_argument("--keys", nargs="+", required=True)
    p.add_argument("--due", required=True, help='e.g. "Friday, January 8, 2027"')
    p.add_argument("--out", required=True)
    p.add_argument("--built", default=None, help="date written to the Original tab (default today)")
    a = p.parse_args()
    print(json.dumps(build(a.owner, a.keys, a.due, Path(a.out), a.built), indent=1))
