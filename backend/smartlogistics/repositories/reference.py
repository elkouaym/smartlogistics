"""Reference data: agencies, sectors, categories, sellers, couriers."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..db import one, rows


def agencies(conn: sqlite3.Connection, agency_id: int | None = None) -> list[dict[str, Any]]:
    if agency_id is None:
        return rows(conn, "SELECT id, code, name, city FROM agencies ORDER BY id")
    return rows(conn, "SELECT id, code, name, city FROM agencies WHERE id = ?", (agency_id,))


def agency(conn: sqlite3.Connection, agency_id: int) -> dict[str, Any] | None:
    return one(conn, "SELECT id, code, name, city FROM agencies WHERE id = ?", (agency_id,))


def sectors(conn: sqlite3.Connection, agency_id: int | None = None) -> list[dict[str, Any]]:
    sql = "SELECT id, agency_id, name FROM sectors"
    if agency_id is None:
        return rows(conn, f"{sql} ORDER BY agency_id, name")
    return rows(conn, f"{sql} WHERE agency_id = ? ORDER BY name", (agency_id,))


def sector(conn: sqlite3.Connection, sector_id: int) -> dict[str, Any] | None:
    return one(conn, "SELECT id, agency_id, name FROM sectors WHERE id = ?", (sector_id,))


def categories(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return rows(conn, "SELECT code, label FROM categories ORDER BY label")


def category(conn: sqlite3.Connection, code: str) -> dict[str, Any] | None:
    return one(conn, "SELECT code, label FROM categories WHERE code = ?", (code,))


def sellers(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return rows(
        conn,
        """SELECT id, name, city, main_category, delivery_fee_cents, return_fee_cents, is_active
           FROM sellers ORDER BY name""",
    )


def seller(conn: sqlite3.Connection, seller_id: int) -> dict[str, Any] | None:
    return one(
        conn,
        """SELECT id, name, city, main_category, delivery_fee_cents, return_fee_cents, is_active
           FROM sellers WHERE id = ?""",
        (seller_id,),
    )


def couriers(conn: sqlite3.Connection, agency_id: int | None = None, active_only: bool = False) -> list[dict[str, Any]]:
    clauses, params = [], []
    if agency_id is not None:
        clauses.append("c.agency_id = ?")
        params.append(agency_id)
    if active_only:
        clauses.append("c.is_active = 1")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return rows(
        conn,
        f"""SELECT c.id, c.agency_id, a.name AS agency_name, c.display_name, c.vehicle, c.is_active, c.hired_on
            FROM couriers c JOIN agencies a ON a.id = c.agency_id
            {where} ORDER BY c.agency_id, c.display_name""",
        params,
    )


def courier(conn: sqlite3.Connection, courier_id: int) -> dict[str, Any] | None:
    return one(
        conn,
        """SELECT c.id, c.agency_id, a.name AS agency_name, c.display_name, c.vehicle, c.is_active, c.hired_on
           FROM couriers c JOIN agencies a ON a.id = c.agency_id WHERE c.id = ?""",
        (courier_id,),
    )


def coverage(conn: sqlite3.Connection, agency_id: int) -> list[dict[str, Any]]:
    return rows(
        conn,
        """SELECT cs.courier_id, cs.sector_id, cs.priority
           FROM courier_sectors cs JOIN couriers c ON c.id = cs.courier_id
           WHERE c.agency_id = ? ORDER BY cs.sector_id, cs.priority""",
        (agency_id,),
    )


def data_range(conn: sqlite3.Connection, agency_id: int | None = None) -> dict[str, Any]:
    row = one(
        conn,
        """SELECT MIN(intake_date) AS first_date, MAX(intake_date) AS last_date
           FROM v_parcel_outcomes WHERE (:agency_id IS NULL OR agency_id = :agency_id)""",
        {"agency_id": agency_id},
    )
    return row or {"first_date": None, "last_date": None}
