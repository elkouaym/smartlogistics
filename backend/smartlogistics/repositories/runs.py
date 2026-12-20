"""Delivery runs (tournées) and their stops."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any

from ..db import one, rows, scalar

_SELECT = """
SELECT r.*, c.display_name AS courier_name, c.vehicle, a.name AS agency_name,
       (SELECT COUNT(*) FROM run_stops s WHERE s.run_id = r.id) AS parcel_count,
       (SELECT COUNT(*) FROM run_stops s WHERE s.run_id = r.id AND s.outcome = 'DELIVERED') AS delivered,
       (SELECT COUNT(*) FROM run_stops s WHERE s.run_id = r.id AND s.outcome = 'FAILED') AS failed,
       (SELECT COUNT(*) FROM run_stops s WHERE s.run_id = r.id AND s.outcome = 'REFUSED') AS refused,
       (SELECT COALESCE(SUM(p.cod_amount_cents), 0) FROM run_stops s JOIN parcels p ON p.id = s.parcel_id
         WHERE s.run_id = r.id) AS cod_total_cents
FROM delivery_runs r
JOIN couriers c ON c.id = r.courier_id
JOIN agencies a ON a.id = r.agency_id
"""

_UPDATABLE = frozenset(
    {"status", "started_at", "closed_at", "closed_by", "expected_cash_cents", "declared_cash_cents", "cash_gap_cents"}
)


def search(
    conn: sqlite3.Connection,
    *,
    agency_id: int | None,
    run_date: date | None,
    courier_id: int | None,
    status: str | None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    for column, value in (("r.agency_id", agency_id), ("r.courier_id", courier_id), ("r.status", status)):
        if value is not None:
            clauses.append(f"{column} = ?")
            params.append(value)
    if run_date is not None:
        clauses.append("r.run_date = ?")
        params.append(run_date.isoformat())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return rows(conn, f"{_SELECT} {where} ORDER BY r.run_date DESC, c.display_name LIMIT ?", [*params, limit])


def get(conn: sqlite3.Connection, run_id: int) -> dict[str, Any] | None:
    return one(conn, f"{_SELECT} WHERE r.id = ?", (run_id,))


def find(conn: sqlite3.Connection, courier_id: int, run_date: date) -> dict[str, Any] | None:
    return one(conn, f"{_SELECT} WHERE r.courier_id = ? AND r.run_date = ?", (courier_id, run_date.isoformat()))


def stops(conn: sqlite3.Connection, run_id: int) -> list[dict[str, Any]]:
    return rows(
        conn,
        """SELECT rs.parcel_id, rs.attempt_no, rs.outcome, rs.failure_reason, rs.pointed_at,
                  p.tracking_code, p.status, p.recipient_name, p.recipient_address, p.cod_amount_cents, p.attempts,
                  se.name AS sector_name, s.name AS seller_name
           FROM run_stops rs
           JOIN parcels p ON p.id = rs.parcel_id
           JOIN sectors se ON se.id = p.sector_id
           JOIN sellers s ON s.id = p.seller_id
           WHERE rs.run_id = ? ORDER BY se.name, p.tracking_code""",
        (run_id,),
    )


def insert(
    conn: sqlite3.Connection, *, agency_id: int, courier_id: int, run_date: date, user_id: int | None, at: str
) -> int:
    cursor = conn.execute(
        """INSERT INTO delivery_runs (agency_id, courier_id, run_date, status, created_by, created_at)
           VALUES (?, ?, ?, 'PLANNED', ?, ?)""",
        (agency_id, courier_id, run_date.isoformat(), user_id, at),
    )
    return int(cursor.lastrowid or 0)


def update(conn: sqlite3.Connection, run_id: int, fields: dict[str, Any]) -> None:
    unknown = set(fields) - _UPDATABLE
    if unknown:
        raise ValueError(f"Fields cannot be updated: {sorted(unknown)}")
    assignments = ", ".join(f"{name} = ?" for name in fields)
    conn.execute(f"UPDATE delivery_runs SET {assignments} WHERE id = ?", [*fields.values(), run_id])


def add_stop(conn: sqlite3.Connection, run_id: int, parcel_id: int, attempt_no: int) -> None:
    conn.execute(
        "INSERT INTO run_stops (run_id, parcel_id, attempt_no) VALUES (?, ?, ?)", (run_id, parcel_id, attempt_no)
    )


def delete_stop(conn: sqlite3.Connection, run_id: int, parcel_id: int) -> None:
    conn.execute("DELETE FROM run_stops WHERE run_id = ? AND parcel_id = ?", (run_id, parcel_id))


def point_stop(
    conn: sqlite3.Connection, run_id: int, parcel_id: int, outcome: str, failure_reason: str | None, at: str
) -> None:
    conn.execute(
        """UPDATE run_stops SET outcome = ?, failure_reason = ?, pointed_at = ?
           WHERE run_id = ? AND parcel_id = ?""",
        (outcome, failure_reason, at, run_id, parcel_id),
    )


def planned_load(conn: sqlite3.Connection, agency_id: int, run_date: date) -> dict[int, int]:
    result = rows(
        conn,
        """SELECT r.courier_id, COUNT(s.parcel_id) AS planned
           FROM delivery_runs r LEFT JOIN run_stops s ON s.run_id = r.id
           WHERE r.agency_id = ? AND r.run_date = ? GROUP BY r.courier_id""",
        (agency_id, run_date.isoformat()),
    )
    return {int(r["courier_id"]): int(r["planned"]) for r in result}


def runs_for_date(conn: sqlite3.Connection, agency_id: int, run_date: date) -> list[dict[str, Any]]:
    return rows(conn, f"{_SELECT} WHERE r.agency_id = ? AND r.run_date = ? ORDER BY c.display_name",
                (agency_id, run_date.isoformat()))


def candidates(conn: sqlite3.Connection, agency_id: int, max_attempts: int) -> list[dict[str, Any]]:
    """Parcels ready to be planned: received, or failed with attempts left."""
    return rows(
        conn,
        """SELECT p.id, p.tracking_code, p.status, p.attempts, p.cod_amount_cents, p.sector_id, p.received_at,
                  s.name AS seller_name, se.name AS sector_name
           FROM parcels p
           JOIN sellers s ON s.id = p.seller_id
           JOIN sectors se ON se.id = p.sector_id
           WHERE p.agency_id = ?
             AND (p.status = 'RECEIVED' OR (p.status = 'FAILED_ATTEMPT' AND p.attempts < ?))
           ORDER BY se.name, p.received_at, p.id""",
        (agency_id, max_attempts),
    )


def previous_courier(conn: sqlite3.Connection, parcel_id: int, exclude_run_id: int) -> int | None:
    value = scalar(
        conn,
        """SELECT r.courier_id FROM run_stops s JOIN delivery_runs r ON r.id = s.run_id
           WHERE s.parcel_id = ? AND s.run_id <> ? ORDER BY r.run_date DESC LIMIT 1""",
        (parcel_id, exclude_run_id),
    )
    return int(value) if value is not None else None
