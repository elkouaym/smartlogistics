"""SQLite access: connections, explicit transactions and SQL migrations."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from flask import Flask, current_app, g

from . import clock

_VERSION_RE = re.compile(r"^\d{4}_[a-z0-9_]+$")

Params = Sequence[Any] | dict[str, Any]


def connect(path: str) -> sqlite3.Connection:
    """Open a connection in autocommit mode; writes use :func:`transaction`."""
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    if path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Run a block in one write transaction (BEGIN IMMEDIATE serialises concurrent writers)."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def migrate(conn: sqlite3.Connection, migrations_dir: str) -> list[str]:
    """Apply pending ``NNNN_name.sql`` files in order; each file runs in its own transaction."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL) STRICT"
    )
    applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
    done: list[str] = []
    for file in sorted(Path(migrations_dir).glob("*.sql")):
        version = file.stem
        if not _VERSION_RE.match(version):
            raise RuntimeError(f"Invalid migration file name: {file.name}")
        if version in applied:
            continue
        sql = file.read_text(encoding="utf-8")
        script = (
            f"BEGIN;\n{sql}\n"
            f"INSERT INTO schema_migrations (version, applied_at) VALUES ('{version}', '{clock.now_str()}');\n"
            "COMMIT;"
        )
        try:
            conn.executescript(script)
        except sqlite3.Error:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        done.append(version)
    return done


def rows(conn: sqlite3.Connection, sql: str, params: Params = ()) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute(sql, params)]


def one(conn: sqlite3.Connection, sql: str, params: Params = ()) -> dict[str, Any] | None:
    row = conn.execute(sql, params).fetchone()
    return dict(row) if row is not None else None


def scalar(conn: sqlite3.Connection, sql: str, params: Params = ()) -> Any:
    row = conn.execute(sql, params).fetchone()
    return row[0] if row is not None else None


def get_db() -> sqlite3.Connection:
    """Connection bound to the current request (closed on teardown)."""
    if "db" not in g:
        g.db = connect(current_app.config["SL"].database_path)
    conn: sqlite3.Connection = g.db
    return conn


def _close_db(_exc: BaseException | None = None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_app(app: Flask) -> None:
    app.teardown_appcontext(_close_db)
    cfg = app.config["SL"]
    if cfg.auto_migrate:
        conn = connect(cfg.database_path)
        try:
            migrate(conn, cfg.migrations_dir)
        finally:
            conn.close()
