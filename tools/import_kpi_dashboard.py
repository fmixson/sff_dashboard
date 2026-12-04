"""Copy figures from the Cohort KPI Dashboard's aggregate_snapshot.json into SFF at a Glance, so both dashboards show
the same numbers:

  * data/source/kpi_overview.json: the "Institutional Overview - All Cohorts" metric table (rates and goals per
    tracked cohort), shown at the bottom of "How our students are doing";
  * data/source/nsc_transfers.json: the National Student Clearinghouse transfer counts (via tools.import_transfers),
    shown on the Career & Transfer Success lever.

Run after each weekly publish of the KPI dashboard, then commit and push:

    python -m tools.import_kpi_dashboard                    # default: ..\\KPI Cohort Dashboard\\aggregate_snapshot.json
    python -m tools.import_kpi_dashboard path\\to\\aggregate_snapshot.json

Aggregate figures only: rates per cohort, never student records.
"""
import json
import sys
from pathlib import Path

from sff import config as C
from tools import import_transfers

DEFAULT = import_transfers.DEFAULT
OUT = C.SOURCE_DIR / "kpi_overview.json"
# Same rows and order as the KPI dashboard's table. The as-of-now totals (60+ units, any award, graduated) were
# dropped from both dashboards on 12/3/2026 at F. Mixson's request.
ROWS = ["csep_dpp", "english_attempted", "english_completed", "math_attempted", "math_completed",
        "cte_units_attempted", "cte_units_completed"]
BY_YEAR = {"csep_dpp"}          # by-year metric: each cohort's most recent year is its current standing


def _metric(cohort: dict, key: str):
    if key in BY_YEAR:
        by = cohort.get("by_year") or {}
        if not by:
            return None
        return by[str(max(int(y) for y in by))].get(key)
    return (cohort.get("overall") or {}).get(key)


def run(src: Path = DEFAULT) -> dict:
    snap = json.loads(Path(src).read_text(encoding="utf-8"))
    cohorts = snap.get("cohorts") or {}
    if not cohorts:
        raise SystemExit(f"No cohorts in {src}")
    rows = []
    for key in ROWS:
        ms = {lab: _metric(c, key) for lab, c in cohorts.items()}
        sample = next((m for m in ms.values() if m), None)
        if not sample:
            continue
        goal = next((m.get("target") for m in ms.values() if m and m.get("target") is not None), None)
        rows.append({"key": key, "label": sample.get("label", key), "note": sample.get("note", ""), "goal": goal,
                     "values": {lab: (None if not m or m.get("value") is None else float(m["value"]))
                                for lab, m in ms.items()},
                     "targets": {lab: (None if not m else m.get("target")) for lab, m in ms.items()}})
    out = {"copied_from": Path(src).name, "data_as_of": snap.get("data_as_of"), "generated_at": snap.get("generated_at"),
           "cohorts": [{"cohort": lab, "n_students": c.get("n_students")} for lab, c in cohorts.items()],
           "rows": rows}
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    o = run(src)
    print(f"Copied the metric table ({len(o['rows'])} rows, {len(o['cohorts'])} cohorts; data as of {o['data_as_of']}) "
          f"to {OUT}")
    t = import_transfers.run(src)
    print(f"Copied transfer figures for {len(t['cohorts'])} cohorts (NSC data through {t['search_term_inferred']}) "
          f"to {import_transfers.OUT}")
