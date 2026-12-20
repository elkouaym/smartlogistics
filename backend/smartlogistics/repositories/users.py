"""User accounts."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..db import one


def by_email(conn: sqlite3.Connection, email: str) -> dict[str, Any] | None:
    return one(
        conn,
        "SELECT id, email, full_name, role, agency_id, password_hash, is_active FROM users WHERE email = ?",
        (email.strip(),),
    )


def touch_login(conn: sqlite3.Connection, user_id: int, at: str) -> None:
    conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (at, user_id))


def insert(
    conn: sqlite3.Connection,
    *,
    email: str,
    full_name: str,
    role: str,
    agency_id: int | None,
    password_hash: str,
    created_at: str,
) -> int:
    cursor = conn.execute(
        """INSERT INTO users (email, full_name, role, agency_id, password_hash, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (email, full_name, role, agency_id, password_hash, created_at),
    )
    return int(cursor.lastrowid or 0)
