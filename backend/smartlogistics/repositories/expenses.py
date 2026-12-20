"""Agency expenses."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any

from ..db import one, rows, scalar

_SELECT = """
SELECT e.id, e.agency_id, a.name AS agency_name, e.category, e.amount_cents, e.spent_on, e.description,
       e.created_at, u.full_name AS created_by_name
FROM expenses e JOIN agencies a ON a.id = e.agency_id LEFT JOIN users u ON u.id = e.created_by
"""


def _where(agency_id: int | None, start: date, end: date, category: str | None) -> tuple[str, dict[str, Any]]:
    clauses = ["e.spent_on BETWEEN :start AND :end"]
    params: dict[str, Any] = {"start": start.isoformat(), "end": end.isoformat()}
    if agency_id is not None:
        clauses.append("e.agency_id = :agency_id")
        params["agency_id"] = agency_id
    if category is not None:
        clauses.append("e.category = :category")
        params["category"] = category
    return f"WHERE {' AND '.join(clauses)}", params


def search(
    conn: sqlite3.Connection,
    *,
    agency_id: int | None,
    start: date,
    end: date,
    category: str | None,
    page: int,
    page_size: int,
) -> tuple[list[dict[str, Any]], int]:
    where, params = _where(agency_id, start, end, category)
    total = int(scalar(conn, f"SELECT COUNT(*) FROM expenses e {where}", params))
    items = rows(
        conn,
        f"{_SELECT} {where} ORDER BY e.spent_on DESC, e.id DESC LIMIT :limit OFFSET :offset",
        {**params, "limit": page_size, "offset": (page - 1) * page_size},
    )
    return items, total


def totals_by_category(
    conn: sqlite3.Connection, *, agency_id: int | None, start: date, end: date
) -> list[dict[str, Any]]:
    where, params = _where(agency_id, start, end, None)
    return rows(
        conn,
        f"SELECT e.category, SUM(e.amount_cents) AS amount_cents, COUNT(*) AS entries FROM expenses e {where} "
        "GROUP BY e.category ORDER BY amount_cents DESC",
        params,
    )


def get(conn: sqlite3.Connection, expense_id: int) -> dict[str, Any] | None:
    return one(conn, f"{_SELECT} WHERE e.id = ?", (expense_id,))


def insert(
    conn: sqlite3.Connection,
    *,
    agency_id: int,
    category: str,
    amount_cents: int,
    spent_on: date,
    description: str,
    user_id: int | None,
    at: str,
) -> int:
    cursor = conn.execute(
        """INSERT INTO expenses (agency_id, category, amount_cents, spent_on, description, created_by, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (agency_id, category, amount_cents, spent_on.isoformat(), description, user_id, at),
    )
    return int(cursor.lastrowid or 0)


def delete(conn: sqlite3.Connection, expense_id: int) -> None:
    conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
