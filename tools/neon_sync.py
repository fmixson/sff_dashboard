"""Keep the laptop's data/sff.db and the online database (Neon) in step, over HTTPS (port 443).

The campus network blocks PostgreSQL's port 5432, so this uses Neon's HTTP SQL endpoint instead, which works from
campus. The connection string is read from .streamlit/secrets.toml (DATABASE_URL) or the DATABASE_URL variable.

Run from the project folder, with the project's Python:
    python -m tools.neon_sync check     test the connection and show row counts on both sides
    python -m tools.neon_sync setup     ONE TIME: create the tables in Neon and copy everything from data/sff.db
    python -m tools.neon_sync sync      pull, then push (what the hourly Windows task runs)
    python -m tools.neon_sync pull      Neon -> laptop: decisions, statuses and edits made online, so the weekly
                                        search (which reads the laptop's sff.db) sees them
    python -m tools.neon_sync code EMAIL   make a new access code for a user of the online app (shown once)
    python -m tools.neon_sync push      laptop -> Neon: the tables tools.build_db rebuilds from the source files,
                                        and the weekly search's files in data/suggestions

After setup, Neon is the live database: the laptop app stops saving (data/.neon_live) so that nothing typed there
is overwritten by the next pull. Make changes in the online app. Delete data/.neon_live to undo this.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import sys
try:
    import tomllib
except ImportError:   # Python before 3.11
    tomllib = None
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from sff import config as C, data as D, db

# tables rebuilt from the source files by tools.build_db: Neon gets a fresh copy on every push
SOURCE_TABLES = ["elements", "requests", "kpi_results", "award_counts", "strategy_kpis", "meta"]
# tables people write to in the app: Neon is the master after setup; pull copies them to the laptop
PERSISTENT_TABLES = ["reviews", "measure_results", "activity_status", "request_approvals", "manual_activities",
                     "activity_strategy", "activity_text", "suggestion_decisions", "kpi_targets"]
LIVE_MARK = C.DATA_DIR / ".neon_live"
BACKUP_DIR = C.DATA_DIR / "backups"
FIRST_USERS = [   # email, name, role, area
    ("fmixson@cerritos.edu", "Frank Mixson", "admin", None),
    ("rbrammer@cerritos.edu", "Robyn Brammer", "vp", "Student Services"),
    ("flopez@cerritos.edu", "Felipe Lopez", "vp", "Business Services"),
    ("vsimmons@cerritos.edu", "Victoria Simmons", "vp", "Human Resources"),
]
CHUNK_PARAMS = 20000


# ---------------------------------------------------------------- Neon's HTTP SQL endpoint
def connection_string() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        f = C.ROOT / ".streamlit" / "secrets.toml"
        if f.exists():
            text = f.read_text(encoding="utf-8")
            if tomllib:
                url = tomllib.loads(text).get("DATABASE_URL")
            else:
                m = re.search(r'^\s*DATABASE_URL\s*=\s*["\']([^"\']+)["\']', text, re.M)
                url = m.group(1) if m else None
    if not url:
        sys.exit("No DATABASE_URL found in .streamlit\\secrets.toml or the environment.")
    return url


class Neon:
    def __init__(self, url: str):
        self.url = url
        host = urlparse(url).hostname
        self.endpoints = [f"https://{host}/sql"]
        if "-pooler." in host:
            self.endpoints.append(f"https://{host.replace('-pooler.', '.')}/sql")
        if os.environ.get("NEON_HTTP_ENDPOINT"):   # for testing against a stand-in
            self.endpoints = [os.environ["NEON_HTTP_ENDPOINT"]]

    def _post(self, body: dict) -> dict:
        data = json.dumps(body).encode("utf-8")
        last = None
        for ep in self.endpoints:
            req = urllib.request.Request(ep, data=data, method="POST", headers={
                "Content-Type": "application/json", "Neon-Connection-String": self.url,
                "Neon-Raw-Text-Output": "true", "Neon-Array-Mode": "true"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                msg = e.read().decode("utf-8", "replace")
                if e.code == 404:
                    last = RuntimeError(f"{ep}: 404 {msg[:200]}")
                    continue
                raise RuntimeError(f"Neon said {e.code}: {msg[:500]}") from None
            except urllib.error.URLError as e:
                last = RuntimeError(f"Could not reach {ep}: {e.reason}")
        raise last

    def query(self, sql: str, params=()) -> list[list]:
        return self._post({"query": sql, "params": [_param(p) for p in params]}).get("rows", [])

    def batch(self, queries: list[tuple[str, list]]) -> list:
        """Several statements in one transaction."""
        if not queries:
            return []
        return self._post({"queries": [{"query": q, "params": [_param(p) for p in ps]} for q, ps in queries]}
                          ).get("results", [])


def _param(v):
    if v is None:
        return None
    if isinstance(v, float) and v != v:   # NaN
        return None
    return str(v)


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


# ---------------------------------------------------------------- copying tables
def _sqlite() -> sqlite3.Connection:
    if not C.DB_PATH.exists():
        sys.exit("data/sff.db not found. Run:  python -m tools.build_db")
    return sqlite3.connect(C.DB_PATH)


def _pg_type(sqlite_type: str) -> str:
    t = (sqlite_type or "").upper()
    if "INT" in t:
        return "BIGINT"
    if "REAL" in t or "FLOA" in t or "DOUB" in t:
        return "DOUBLE PRECISION"
    return "TEXT"


def _insert_chunks(table: str, cols: list[str], rows: list[tuple]) -> list[tuple[str, list]]:
    per = max(1, CHUNK_PARAMS // max(1, len(cols)))
    out = []
    for i in range(0, len(rows), per):
        part = rows[i:i + per]
        ph, params, n = [], [], 1
        for r in part:
            ph.append("(" + ", ".join(f"${n + j}" for j in range(len(cols))) + ")")
            params.extend(r)
            n += len(cols)
        out.append((f"INSERT INTO {_q(table)} ({', '.join(map(_q, cols))}) VALUES {', '.join(ph)}", params))
    return out


def push_source_tables(neon: Neon, con: sqlite3.Connection):
    """Replace each rebuilt table in Neon: filled as <table>__new, then swapped in one transaction."""
    for t in SOURCE_TABLES:
        info = con.execute(f"PRAGMA table_info({_q(t)})").fetchall()
        if not info:
            continue
        cols = [c[1] for c in info]
        rows = con.execute(f"SELECT {', '.join(map(_q, cols))} FROM {_q(t)}").fetchall()
        tmp = f"{t}__new"
        defs = ", ".join(f"{_q(c[1])} {_pg_type(c[2])}" for c in info)
        neon.batch([(f"DROP TABLE IF EXISTS {_q(tmp)}", []), (f"CREATE TABLE {_q(tmp)} ({defs})", [])])
        for q, ps in _insert_chunks(tmp, cols, rows):
            neon.query(q, ps)
        neon.batch([(f"DROP TABLE IF EXISTS {_q(t)}", []), (f"ALTER TABLE {_q(tmp)} RENAME TO {_q(t)}", [])])
        print(f"  pushed {t}: {len(rows)} rows")


def create_persistent_schema(neon: Neon):
    neon.batch([(s, []) for s in db.pg_schema(D.PERSISTENT_SCHEMA)])
    have = {}
    for t, c in neon.query("SELECT table_name, column_name FROM information_schema.columns "
                           "WHERE table_schema = 'public'"):
        have.setdefault(t, set()).add(c)
    for table, col, typ in D._ADDED_COLUMNS:
        if col not in have.get(table, set()):
            neon.query(f"ALTER TABLE {_q(table)} ADD COLUMN {_q(col)} {_pg_type(typ)}")
    neon.query("CREATE TABLE IF NOT EXISTS sync_info (key TEXT PRIMARY KEY, value TEXT)")


def copy_persistent_to_neon(neon: Neon, con: sqlite3.Connection):
    for t in PERSISTENT_TABLES:
        info = con.execute(f"PRAGMA table_info({_q(t)})").fetchall()
        if not info:
            continue
        cols = [c[1] for c in info]
        rows = con.execute(f"SELECT {', '.join(map(_q, cols))} FROM {_q(t)} ORDER BY id").fetchall()
        queries = [(f"DELETE FROM {_q(t)}", [])] + _insert_chunks(t, cols, rows)
        queries.append((f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), "
                        f"GREATEST(COALESCE((SELECT MAX(id) FROM {_q(t)}), 0), 1), "
                        f"(SELECT COUNT(*) > 0 FROM {_q(t)}))", []))
        neon.batch(queries)
        print(f"  copied {t}: {len(rows)} rows")


def pull_persistent(neon: Neon, con: sqlite3.Connection):
    """Neon -> laptop, table by table, in one local transaction (a backup of sff.db is kept first)."""
    con.executescript(D.PERSISTENT_SCHEMA)
    for table, col, typ in D._ADDED_COLUMNS:
        if col not in {r[1] for r in con.execute(f"PRAGMA table_info({table})")}:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
    data = {}
    for t in PERSISTENT_TABLES:
        local_cols = [c[1] for c in con.execute(f"PRAGMA table_info({_q(t)})").fetchall()]
        remote_cols = [r[0] for r in neon.query(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = 'public' AND table_name = $1 "
            "ORDER BY ordinal_position", [t])]
        cols = [c for c in local_cols if c in remote_cols]
        data[t] = (cols, neon.query(f"SELECT {', '.join(map(_q, cols))} FROM {_q(t)} ORDER BY id"))
    with con:
        for t, (cols, rows) in data.items():
            con.execute(f"DELETE FROM {_q(t)}")
            con.executemany(f"INSERT INTO {_q(t)} ({', '.join(map(_q, cols))}) VALUES ({', '.join('?' * len(cols))})",
                            rows)
            print(f"  pulled {t}: {len(rows)} rows")


def push_files(neon: Neon) -> int:
    """Upload the weekly search's files (and the owner-change logs); only changed ones are rewritten."""
    n = 0
    now = datetime.now().isoformat(timespec="seconds")
    for f in sorted(C.SUGGESTIONS_DIR.glob("*.json")):
        text = f.read_text(encoding="utf-8")
        try:
            gen = json.loads(text).get("generated")
        except ValueError:
            print(f"  skipped {f.name}: not valid JSON")
            continue
        rows = neon.query("INSERT INTO suggestion_files (name, generated, content, uploaded) VALUES ($1, $2, $3, $4) "
                          "ON CONFLICT (name) DO UPDATE SET generated = EXCLUDED.generated, content = EXCLUDED.content, "
                          "uploaded = EXCLUDED.uploaded WHERE suggestion_files.content IS DISTINCT FROM EXCLUDED.content "
                          "RETURNING name", [f.name, gen, text, now])
        if rows:
            n += 1
            print(f"  uploaded {f.name}")
    return n


def backup_local():
    BACKUP_DIR.mkdir(exist_ok=True)
    dst = BACKUP_DIR / f"sff_{datetime.now():%Y%m%d_%H%M%S}.db"
    shutil.copy2(C.DB_PATH, dst)
    for old in sorted(BACKUP_DIR.glob("sff_*.db"))[:-20]:   # keep the last 20
        old.unlink()
    return dst


def counts_local(con) -> dict:
    out = {}
    for t in SOURCE_TABLES + PERSISTENT_TABLES:
        try:
            out[t] = con.execute(f"SELECT COUNT(*) FROM {_q(t)}").fetchone()[0]
        except sqlite3.OperationalError:
            out[t] = None
    return out


def counts_neon(neon: Neon) -> dict:
    have = {r[0] for r in neon.query("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")}
    out = {}
    for t in SOURCE_TABLES + PERSISTENT_TABLES + ["app_users", "suggestion_files"]:
        out[t] = int(neon.query(f"SELECT COUNT(*) FROM {_q(t)}")[0][0]) if t in have else None
    return out


def is_set_up(neon: Neon) -> bool:
    try:
        return bool(neon.query("SELECT value FROM sync_info WHERE key = 'setup'"))
    except RuntimeError:
        return False


# ---------------------------------------------------------------- commands
def cmd_check(neon: Neon):
    v = neon.query("SELECT version()")[0][0]
    print("Connected over HTTPS:", v.split(",")[0])
    print("Set up:", "yes" if is_set_up(neon) else "not yet (run: python -m tools.neon_sync setup)")
    loc, rem = counts_local(_sqlite()), counts_neon(neon)
    print(f"{'table':24} {'laptop':>8} {'Neon':>8}")
    for t in sorted(set(loc) | set(rem)):
        print(f"{t:24} {str(loc.get(t, '-')):>8} {str(rem.get(t, '-')):>8}")


def cmd_setup(neon: Neon, force: bool):
    if is_set_up(neon) and not force:
        sys.exit("Neon is already set up; this would overwrite what was saved online. Use 'sync' instead "
                 "(or 'setup --force' only if you are sure).")
    con = _sqlite()
    print("Creating tables in Neon…")
    create_persistent_schema(neon)
    print("Copying the tables rebuilt from the source files…")
    push_source_tables(neon, con)
    print("Copying everything people have saved (statuses, decisions, activities added)…")
    copy_persistent_to_neon(neon, con)
    print("Uploading the weekly search's files…")
    push_files(neon)
    for email, name, role, area in FIRST_USERS:
        neon.query("INSERT INTO app_users (email, name, role, area, added) VALUES ($1, $2, $3, $4, $5) "
                   "ON CONFLICT (email) DO NOTHING", [email, name, role, area, datetime.now().isoformat("T", "seconds")])
    neon.query("INSERT INTO sync_info (key, value) VALUES ('setup', $1) ON CONFLICT (key) DO UPDATE SET value = $1",
               [datetime.now().isoformat(timespec="seconds")])
    LIVE_MARK.write_text("Neon is the live database since " + datetime.now().isoformat(timespec="seconds") +
                         ". The laptop app no longer saves; delete this file to undo.\n", encoding="utf-8")
    print("Done. Neon is now the live database; make changes in the online app.")
    cmd_check(neon)


def cmd_pull(neon: Neon):
    if not is_set_up(neon):
        sys.exit("Neon isn't set up yet, so there is nothing to pull (run setup first).")
    print("Backup:", backup_local().name)
    pull_persistent(neon, _sqlite())


def cmd_push(neon: Neon):
    if not is_set_up(neon):
        sys.exit("Neon isn't set up yet (run setup first).")
    push_source_tables(neon, _sqlite())
    n = push_files(neon)
    print(f"  {n} suggestion file(s) uploaded or changed")
    neon.query("INSERT INTO sync_info (key, value) VALUES ('last_push', $1) ON CONFLICT (key) DO UPDATE SET value = $1",
               [datetime.now().isoformat(timespec="seconds")])


def main(argv: list[str]):
    cmd = argv[0] if argv else "check"
    neon = Neon(connection_string())
    if cmd == "check":
        cmd_check(neon)
    elif cmd == "setup":
        cmd_setup(neon, "--force" in argv)
    elif cmd == "pull":
        cmd_pull(neon)
    elif cmd == "push":
        cmd_push(neon)
    elif cmd == "code":
        if len(argv) < 2:
            sys.exit("Usage: python -m tools.neon_sync code name@cerritos.edu")
        email = argv[1].strip().lower()
        neon.query("ALTER TABLE app_users ADD COLUMN IF NOT EXISTS code_hash TEXT")
        code = D.new_code()
        rows = neon.query("UPDATE app_users SET code_hash = $1 WHERE email = $2 RETURNING name", [D.hash_code(code), email])
        if not rows:
            sys.exit(f"{email} isn't a user yet. Users: " + ", ".join(r[0] for r in neon.query("SELECT email FROM app_users")))
        print(f"New access code for {rows[0][0]} ({email}):  {code}")
        print("Give it to them privately. Only a scrambled copy is stored; making a new code replaces this one.")
    elif cmd == "sync":
        cmd_pull(neon)
        cmd_push(neon)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
