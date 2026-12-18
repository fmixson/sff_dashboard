"""Database connection for the data layer: SQLite (data/sff.db) on the laptop, PostgreSQL (Neon) online.

Which one is used:
  - Neon when the Streamlit secrets (or the environment) say  SFF_DATABASE = "neon"  and give DATABASE_URL.
    Only the online app sets SFF_DATABASE, so the laptop keeps using data/sff.db (the campus network blocks
    Neon's port 5432; the laptop reaches Neon over HTTPS with tools/neon_sync.py instead).
  - data/sff.db otherwise.

The SQL in sff/data.py is written for SQLite ("?" placeholders); it is adapted here for PostgreSQL.
In the online app, only signed-in editors may write (sff_can_write in the session, set by simple/auth.py).
"""
from __future__ import annotations

import os
import re
import sqlite3
from contextlib import contextmanager

import pandas as pd

from . import config as C

_ENGINES: dict = {}
_SCHEMA_DONE: set = set()


def _secret(name: str):
    try:
        import streamlit as st
        return st.secrets.get(name)
    except Exception:   # no Streamlit, or no secrets file
        return None


def database_url() -> str | None:
    """The Neon connection string, or None to use data/sff.db."""
    mode = os.environ.get("SFF_DATABASE") or _secret("SFF_DATABASE")
    if str(mode or "").lower() != "neon":
        return None
    return os.environ.get("DATABASE_URL") or _secret("DATABASE_URL")


def is_pg() -> bool:
    return database_url() is not None


def engine():
    from sqlalchemy import create_engine
    url = database_url()
    if url not in _ENGINES:
        u = re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", url)
        _ENGINES[url] = create_engine(u, pool_pre_ping=True, pool_size=3, max_overflow=2, pool_recycle=300)
    return _ENGINES[url]


# ---------------------------------------------------------------- SQL adapted for PostgreSQL
def pg_sql(sql: str, has_params: bool) -> str:
    """SQLite-style SQL -> psycopg: "?" placeholders become %s (and literal % is doubled when there are params)."""
    if not has_params:
        return sql
    return sql.replace("%", "%%").replace("?", "%s")


def pg_schema(script: str) -> list[str]:
    """CREATE TABLE statements written for SQLite -> PostgreSQL, one statement per item."""
    script = re.sub(r"--[^\n]*", "", script)
    script = script.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
    script = re.sub(r"\bREAL\b", "DOUBLE PRECISION", script)
    return [s.strip() for s in script.split(";") if s.strip()]


_WRITE = re.compile(r"^\s*(INSERT|UPDATE|DELETE)\b", re.I)


def _check_write(sql: str):
    """Online, only signed-in editors may change data (a backstop for every page)."""
    if not _WRITE.match(sql):
        return
    try:
        import streamlit as st
        from streamlit.runtime import exists
        if exists() and not st.session_state.get("sff_can_write"):
            raise PermissionError("Only signed-in editors can save changes in the online app.")
    except ImportError:
        pass


class _Result:
    def __init__(self, rows=None, rowcount=-1, lastrowid=None):
        self._rows, self.rowcount, self.lastrowid = rows or [], rowcount, lastrowid

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def __iter__(self):
        return iter(self._rows)


class PgCon:
    """The few sqlite3-connection methods sff/data.py uses, on a SQLAlchemy connection to PostgreSQL."""

    def __init__(self, conn):
        self.conn = conn

    def execute(self, sql: str, params=()):
        _check_write(sql)
        params = tuple(params or ())
        r = self.conn.exec_driver_sql(pg_sql(sql, bool(params)), params) if params else self.conn.exec_driver_sql(sql)
        rows = r.fetchall() if r.returns_rows else []
        return _Result(rows, r.rowcount)

    def executemany(self, sql: str, seq):
        _check_write(sql)
        seq = [tuple(s) for s in seq]
        if seq:
            self.conn.exec_driver_sql(pg_sql(sql, True), seq)
        return _Result(rowcount=len(seq))

    def insert_id(self, sql: str, params=()) -> int:
        """Run an INSERT and return the new row's id."""
        _check_write(sql)
        return self.conn.exec_driver_sql(pg_sql(sql + " RETURNING id", True), tuple(params)).scalar_one()

    def executescript(self, script: str):
        for s in pg_schema(script):
            self.conn.exec_driver_sql(s)

    def columns(self, table: str) -> set[str]:
        r = self.conn.exec_driver_sql(
            "SELECT column_name FROM information_schema.columns WHERE table_name = %s", (table,))
        return {x[0] for x in r.fetchall()}


LIVE_MARK = C.DATA_DIR / ".neon_live"   # written by tools/neon_sync.py setup


def _check_local_write(sql: str):
    """After the move to Neon, the laptop copy is overwritten by every pull, so it must not take changes."""
    if _WRITE.match(sql) and LIVE_MARK.exists():
        raise PermissionError("Neon is now the live database: make this change in the online app. "
                              "(This laptop copy is refreshed from Neon and would lose it.)")


class SqliteCon:
    def __init__(self, con):
        self.con = con

    def execute(self, sql: str, params=()):
        _check_local_write(sql)
        cur = self.con.execute(sql, tuple(params or ()))
        return _Result(cur.fetchall() if cur.description else [], cur.rowcount, cur.lastrowid)

    def executemany(self, sql: str, seq):
        _check_local_write(sql)
        cur = self.con.executemany(sql, [tuple(s) for s in seq])
        return _Result(rowcount=cur.rowcount)

    def insert_id(self, sql: str, params=()) -> int:
        _check_local_write(sql)
        return self.con.execute(sql, tuple(params)).lastrowid

    def executescript(self, script: str):
        self.con.executescript(script)

    def columns(self, table: str) -> set[str]:
        return {r[1] for r in self.con.execute(f"PRAGMA table_info({table})")}


@contextmanager
def connect(schema: str = "", added_columns=()):
    """A connection that commits on success. schema: CREATE TABLE IF NOT EXISTS statements (SQLite syntax) run
    once per process; added_columns: (table, column, type) added when missing."""
    if is_pg():
        with engine().begin() as c:
            con = PgCon(c)
            _ensure(con, "pg", schema, added_columns)
            yield con
    else:
        if not C.DB_PATH.exists():
            raise FileNotFoundError("data/sff.db not found. Run:  python -m tools.build_db")
        raw = sqlite3.connect(C.DB_PATH)
        try:
            con = SqliteCon(raw)
            _ensure(con, "sqlite", schema, added_columns)
            yield con
            raw.commit()
        except Exception:
            raw.rollback()
            raise
        finally:
            raw.close()


def _ensure(con, kind: str, schema: str, added_columns):
    key = (kind, database_url() if kind == "pg" else str(C.DB_PATH), hash(schema))
    if key in _SCHEMA_DONE or not schema:
        return
    con.executescript(schema)
    for table, col, typ in added_columns:
        if col not in con.columns(table):
            typ = "DOUBLE PRECISION" if (kind == "pg" and typ == "REAL") else typ
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
    _SCHEMA_DONE.add(key)


def read_sql(sql: str, params=(), schema: str = "", added_columns=()) -> pd.DataFrame:
    params = tuple(params or ())
    if is_pg():
        with connect(schema, added_columns) as con:
            return pd.read_sql_query(pg_sql(sql, bool(params)), con.conn, params=params or None)
    with connect(schema, added_columns) as con:
        return pd.read_sql_query(sql, con.con, params=params)
