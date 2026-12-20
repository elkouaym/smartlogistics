"""Parcels, their status history and delivery attempts."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from ..db import one, rows, scalar

SORTS: dict[str, str] = {
    "received_at": "COALESCE(p.received_at, p.created_at)",
    "updated_at": "p.updated_at",
    "cod_amount": "p.cod_amount_cents",
    "status": "p.status",
    "tracking_code": "p.tracking_code",
    "attempts": "p.attempts",
}

_SELECT = """
SELECT p.*, s.name AS seller_name, a.name AS agency_name, se.name AS sector_name,
       c.display_name AS courier_name, cat.label AS category_label
FROM parcels p
JOIN sellers s ON s.id = p.seller_id
JOIN agencies a ON a.id = p.agency_id
JOIN sectors se ON se.id = p.sector_id
JOIN categories cat ON cat.code = p.category_code
LEFT JOIN couriers c ON c.id = p.courier_id
"""

_UPDATABLE = frozenset(
    {
        "status",
        "courier_id",
        "current_run_id",
        "attempts",
        "return_reason",
        "received_at",
        "delivered_at",
        "return_decided_at",
        "returned_at",
        "updated_at",
        "recipient_name",
        "recipient_phone",
        "recipient_address",
        "anonymized_at",
    }
)

_INSERT_COLUMNS = (
    "tracking_code",
    "seller_id",
    "agency_id",
    "sector_id",
    "category_code",
    "recipient_name",
    "recipient_phone",
    "recipient_address",
    "cod_amount_cents",
    "delivery_fee_cents",
    "return_fee_cents",
    "status",
    "created_at",
    "updated_at",
)


@dataclass
class ParcelFilters:
    agency_id: int | None = None
    statuses: list[str] = field(default_factory=list)
    sector_id: int | None = None
    seller_id: int | None = None
    courier_id: int | None = None
    category: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    q: str | None = None


def _like_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _where(f: ParcelFilters) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    for column, value in (
        ("p.agency_id", f.agency_id),
        ("p.sector_id", f.sector_id),
        ("p.seller_id", f.seller_id),
        ("p.courier_id", f.courier_id),
        ("p.category_code", f.category),
    ):
        if value is not None:
            clauses.append(f"{column} = ?")
            params.append(value)
    if f.statuses:
        clauses.append(f"p.status IN ({', '.join('?' for _ in f.statuses)})")
        params.extend(f.statuses)
    if f.date_from is not None:
        clauses.append("date(COALESCE(p.received_at, p.created_at)) >= ?")
        params.append(f.date_from.isoformat())
    if f.date_to is not None:
        clauses.append("date(COALESCE(p.received_at, p.created_at)) <= ?")
        params.append(f.date_to.isoformat())
    if f.q:
        term = _like_escape(f.q.strip())
        clauses.append(
            "(p.tracking_code LIKE ? ESCAPE '\\' OR p.recipient_name LIKE ? ESCAPE '\\' OR s.name LIKE ? ESCAPE '\\')"
        )
        params.extend([f"{term.upper()}%", f"%{term}%", f"%{term}%"])
    return (f"WHERE {' AND '.join(clauses)}" if clauses else ""), params


def search(
    conn: sqlite3.Connection, filters: ParcelFilters, sort: str, order: str, page: int, page_size: int
) -> tuple[list[dict[str, Any]], int]:
    where, params = _where(filters)
    total = int(scalar(conn, f"SELECT COUNT(*) FROM parcels p JOIN sellers s ON s.id = p.seller_id {where}", params))
    direction = "ASC" if order == "asc" else "DESC"
    items = rows(
        conn,
        f"{_SELECT} {where} ORDER BY {SORTS[sort]} {direction}, p.id {direction} LIMIT ? OFFSET ?",
        [*params, page_size, (page - 1) * page_size],
    )
    return items, total


def get(conn: sqlite3.Connection, parcel_id: int) -> dict[str, Any] | None:
    return one(conn, f"{_SELECT} WHERE p.id = ?", (parcel_id,))


def get_by_tracking(conn: sqlite3.Connection, tracking_code: str) -> dict[str, Any] | None:
    return one(conn, f"{_SELECT} WHERE p.tracking_code = ?", (tracking_code.strip().upper(),))


def history(conn: sqlite3.Connection, parcel_id: int) -> list[dict[str, Any]]:
    return rows(
        conn,
        """SELECT h.id, h.from_status, h.to_status, h.reason, h.note, h.changed_at, u.full_name AS changed_by_name
           FROM parcel_status_history h LEFT JOIN users u ON u.id = h.changed_by
           WHERE h.parcel_id = ? ORDER BY h.changed_at, h.id""",
        (parcel_id,),
    )


def stops(conn: sqlite3.Connection, parcel_id: int) -> list[dict[str, Any]]:
    return rows(
        conn,
        """SELECT rs.run_id, rs.attempt_no, rs.outcome, rs.failure_reason, rs.pointed_at,
                  r.run_date, r.status AS run_status, c.display_name AS courier_name
           FROM run_stops rs
           JOIN delivery_runs r ON r.id = rs.run_id
           JOIN couriers c ON c.id = r.courier_id
           WHERE rs.parcel_id = ? ORDER BY rs.attempt_no""",
        (parcel_id,),
    )


def next_tracking_code(conn: sqlite3.Connection, at: datetime) -> str:
    prefix = f"SL{at:%y%m}-"
    last = scalar(conn, "SELECT MAX(tracking_code) FROM parcels WHERE tracking_code LIKE ?", (f"{prefix}%",))
    sequence = int(str(last)[len(prefix):]) + 1 if last else 1
    return f"{prefix}{sequence:05d}"


def insert(conn: sqlite3.Connection, values: dict[str, Any]) -> int:
    missing = set(_INSERT_COLUMNS) - set(values)
    if missing:
        raise ValueError(f"Missing parcel fields: {sorted(missing)}")
    columns = ", ".join(_INSERT_COLUMNS)
    placeholders = ", ".join("?" for _ in _INSERT_COLUMNS)
    cursor = conn.execute(
        f"INSERT INTO parcels ({columns}) VALUES ({placeholders})", [values[c] for c in _INSERT_COLUMNS]
    )
    return int(cursor.lastrowid or 0)


def update(conn: sqlite3.Connection, parcel_id: int, fields: dict[str, Any]) -> None:
    unknown = set(fields) - _UPDATABLE
    if unknown:
        raise ValueError(f"Fields cannot be updated: {sorted(unknown)}")
    assignments = ", ".join(f"{name} = ?" for name in fields)
    conn.execute(f"UPDATE parcels SET {assignments} WHERE id = ?", [*fields.values(), parcel_id])


def add_history(
    conn: sqlite3.Connection,
    parcel_id: int,
    from_status: str | None,
    to_status: str,
    reason: str | None,
    note: str | None,
    user_id: int | None,
    at: str,
) -> None:
    conn.execute(
        """INSERT INTO parcel_status_history (parcel_id, from_status, to_status, reason, note, changed_by, changed_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (parcel_id, from_status, to_status, reason, note, user_id, at),
    )


def _digits(phone: str) -> str:
    return "".join(ch for ch in phone if ch.isdigit() or ch == "+")


def anonymize_by_phone(conn: sqlite3.Connection, phone: str, at: str) -> int:
    """Replace the recipient's details on all their parcels. Spaces, dots and dashes are ignored."""
    cursor = conn.execute(
        """UPDATE parcels
           SET recipient_name = 'Destinataire anonymisé',
               recipient_phone = 'ANON-' || id,
               recipient_address = 'Adresse supprimée',
               anonymized_at = ?, updated_at = ?
           WHERE REPLACE(REPLACE(REPLACE(recipient_phone, ' ', ''), '.', ''), '-', '') = ?
             AND anonymized_at IS NULL""",
        (at, at, _digits(phone)),
    )
    return cursor.rowcount
