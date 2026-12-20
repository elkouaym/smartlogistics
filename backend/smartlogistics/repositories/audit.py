"""Audit trail of sensitive operations (who did what, when)."""

from __future__ import annotations

import json
import sqlite3
from typing import Any


def log(
    conn: sqlite3.Connection,
    user_id: int | None,
    action: str,
    entity: str,
    entity_id: int | None,
    details: dict[str, Any] | None,
    at: str,
) -> None:
    conn.execute(
        "INSERT INTO audit_log (user_id, action, entity, entity_id, details, at) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, action, entity, entity_id, json.dumps(details, ensure_ascii=False) if details else None, at),
    )
