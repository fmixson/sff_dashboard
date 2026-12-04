"""Copy the transfer figures (National Student Clearinghouse) from the Cohort KPI Dashboard's aggregate_snapshot.json
into data/source/nsc_transfers.json, so SFF at a Glance can show them on the Career & Transfer Success lever.

The snapshot's "transfers" block is aggregate-only (counts per entering cohort, small cells already withheld); this
tool copies only that block and refuses anything that looks like a student-level record.

    python -m tools.import_transfers                       # default: ..\\KPI Cohort Dashboard\\aggregate_snapshot.json
    python -m tools.import_transfers path\\to\\aggregate_snapshot.json
"""
import json
import sys
from pathlib import Path

from sff import config as C

DEFAULT = Path(__file__).resolve().parents[2] / "KPI Cohort Dashboard" / "aggregate_snapshot.json"
OUT = C.SOURCE_DIR / "nsc_transfers.json"
ALLOWED = {"cohort", "students", "found_in_nsc", "transferred", "sectors", "within_years", "bachelors",
           "other_2yr", "years_observed"}


def run(src: Path = DEFAULT) -> dict:
    snap = json.loads(Path(src).read_text(encoding="utf-8"))
    t = snap.get("transfers")
    if not t or not t.get("cohorts"):
        raise SystemExit(f"No transfers block in {src}")
    for r in t["cohorts"]:
        extra = set(r) - ALLOWED
        if extra:
            raise SystemExit(f"Unexpected fields {sorted(extra)} in the transfers block; not copied.")
    out = {k: t.get(k) for k in ("source", "built", "search_term_inferred", "definition")}
    out["cohorts"] = t["cohorts"]
    out["copied_from"] = f"{Path(src).name} (data as of {snap.get('data_as_of', '?')})"
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = run(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)
    print(f"Copied transfer figures for {len(o['cohorts'])} cohorts (NSC data through {o['search_term_inferred']}) "
          f"to {OUT}")
