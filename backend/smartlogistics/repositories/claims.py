"""Customer and seller claims."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..db import one, rows, scalar

_SELECT = """
SELECT cl.*, p.tracking_code, p.agency_id, p.status AS parcel_status, a.name AS agency_name,
       c.display_name AS courier_name, u.full_name AS created_by_name,
       CASE WHEN cl.status = 'OPEN' AND cl.response_due_at < :now THEN 1 ELSE 0 END AS overdue
FROM claims cl
JOIN parcels p ON p.id = cl.parcel_id
JOIN agencies a ON a.id = p.agency_id
LEFT JOIN couriers c ON c.id = p.courier_id
LEFT JOIN users u ON u.id = cl.created_by
"""


def _where(agency_id: int | None, status: str | None, type_: str | None, overdue: bool | None) -> str:
    clauses = []
    if agency_id is not None:
        clauses.append("p.agency_id = :agency_id")
    if status is not None:
        clauses.append("cl.status = :status")
    if type_ is not None:
        clauses.append("cl.type = :type")
    if overdue is True:
        clauses.append("cl.status = 'OPEN' AND cl.response_due_at < :now")
    elif overdue is False:
        clauses.append("NOT (cl.status = 'OPEN' AND cl.response_due_at < :now)")
    return f"WHERE {' AND '.join(clauses)}" if clauses else ""


def search(
    conn: sqlite3.Connection,
    *,
    now: str,
    agency_id: int | None,
    status: str | None,
    type_: str | None,
    overdue: bool | None,
    page: int,
    page_size: int,
) -> tuple[list[dict[str, Any]], int]:
    params: dict[str, Any] = {
        "now": now,
        "agency_id": agency_id,
        "status": status,
        "type": type_,
        "limit": page_size,
        "offset": (page - 1) * page_size,
    }
    where = _where(agency_id, status, type_, overdue)
    total = int(scalar(conn, f"SELECT COUNT(*) FROM claims cl JOIN parcels p ON p.id = cl.parcel_id {where}", params))
    items = rows(
        conn,
        f"{_SELECT} {where} ORDER BY overdue DESC, cl.status = 'OPEN' DESC, cl.opened_at DESC LIMIT :limit OFFSET :offset",
        params,
    )
    return items, total


def summary(conn: sqlite3.Connection, *, now: str, agency_id: int | None) -> dict[str, int]:
    row = one(
        conn,
        """SELECT COALESCE(SUM(cl.status = 'OPEN'), 0) AS open,
                  COALESCE(SUM(cl.status = 'IN_PROGRESS'), 0) AS in_progress,
                  COALESCE(SUM(cl.status = 'OPEN' AND cl.response_due_at < :now), 0) AS overdue
           FROM claims cl JOIN parcels p ON p.id = cl.parcel_id
           WHERE (:agency_id IS NULL OR p.agency_id = :agency_id)""",
        {"now": now, "agency_id": agency_id},
    )
    return {k: int(v) for k, v in (row or {}).items()}


def get(conn: sqlite3.Connection, claim_id: int, now: str) -> dict[str, Any] | None:
    return one(conn, f"{_SELECT} WHERE cl.id = :id", {"now": now, "id": claim_id})


def for_parcel(conn: sqlite3.Connection, parcel_id: int, now: str) -> list[dict[str, Any]]:
    return rows(conn, f"{_SELECT} WHERE cl.parcel_id = :pid ORDER BY cl.opened_at", {"now": now, "pid": parcel_id})


def has_open(conn: sqlite3.Connection, parcel_id: int, type_: str) -> bool:
    return bool(
        scalar(
            conn,
            "SELECT 1 FROM claims WHERE parcel_id = ? AND type = ? AND status IN ('OPEN', 'IN_PROGRESS')",
            (parcel_id, type_),
        )
    )


def insert(
    conn: sqlite3.Connection,
    *,
    parcel_id: int,
    type_: str,
    description: str,
    opened_at: str,
    response_due_at: str,
    user_id: int | None,
) -> int:
    cursor = conn.execute(
        """INSERT INTO claims (parcel_id, type, status, description, opened_at, response_due_at, created_by)
           VALUES (?, ?, 'OPEN', ?, ?, ?, ?)""",
        (parcel_id, type_, description, opened_at, response_due_at, user_id),
    )
    return int(cursor.lastrowid or 0)


def update(conn: sqlite3.Connection, claim_id: int, fields: dict[str, Any]) -> None:
    allowed = {"status", "resolution", "first_response_at", "closed_at"}
    if set(fields) - allowed:
        raise ValueError("Unexpected claim fields")
    assignments = ", ".join(f"{name} = ?" for name in fields)
    conn.execute(f"UPDATE claims SET {assignments} WHERE id = ?", [*fields.values(), claim_id])
