"""Agency expenses (finance roles only)."""

from __future__ import annotations

import sqlite3
from typing import Any

from .. import clock
from ..schemas import ExpenseCreateIn, ExpenseQuery
from ..auth import CurrentUser, can_access_agency, effective_agency
from ..db import transaction
from ..domain.catalog import EXPENSE_CATEGORY_LABELS, ExpenseCategory
from ..errors import ApiError, not_found
from ..repositories import audit
from ..repositories import expenses as repo
from ..repositories import reference as ref
from .common import page_payload, resolve_period


def _dto(row: dict[str, Any]) -> dict[str, Any]:
    return {**row, "category_label": EXPENSE_CATEGORY_LABELS[ExpenseCategory(row["category"])]}


def search(conn: sqlite3.Connection, user: CurrentUser, q: ExpenseQuery) -> dict[str, Any]:
    agency_id = effective_agency(user, q.agency_id)
    period = resolve_period(conn, q.date_from, q.date_to, agency_id)
    category = q.category.value if q.category else None
    items, total = repo.search(
        conn, agency_id=agency_id, start=period.start, end=period.end, category=category, page=q.page, page_size=q.page_size
    )
    payload = page_payload([_dto(r) for r in items], total, q.page, q.page_size)
    totals = repo.totals_by_category(conn, agency_id=agency_id, start=period.start, end=period.end)
    payload["period"] = period.to_dict()
    payload["totals"] = [
        {**t, "category_label": EXPENSE_CATEGORY_LABELS[ExpenseCategory(t["category"])]} for t in totals
    ]
    payload["total_cents"] = sum(int(t["amount_cents"]) for t in totals)
    return payload


def create(conn: sqlite3.Connection, user: CurrentUser, data: ExpenseCreateIn) -> dict[str, Any]:
    if not can_access_agency(user, data.agency_id):
        raise ApiError(403, "FORBIDDEN_SCOPE", "Vous ne pouvez saisir des dépenses que pour votre agence.")
    if ref.agency(conn, data.agency_id) is None:
        raise ApiError(422, "UNKNOWN_AGENCY", "Agence inconnue.")
    if data.spent_on > clock.today():
        raise ApiError(422, "FUTURE_DATE", "La date de dépense ne peut pas être dans le futur.")
    now = clock.now_str()
    with transaction(conn):
        expense_id = repo.insert(
            conn,
            agency_id=data.agency_id,
            category=data.category.value,
            amount_cents=data.amount_cents,
            spent_on=data.spent_on,
            description=data.description,
            user_id=user.id,
            at=now,
        )
        audit.log(conn, user.id, "expense.create", "expense", expense_id, {"amount_cents": data.amount_cents}, now)
    row = repo.get(conn, expense_id)
    assert row is not None
    return _dto(row)


def delete(conn: sqlite3.Connection, user: CurrentUser, expense_id: int) -> None:
    with transaction(conn):
        row = repo.get(conn, expense_id)
        if row is None or not can_access_agency(user, row["agency_id"]):
            raise not_found("Dépense")
        repo.delete(conn, expense_id)
        audit.log(
            conn, user.id, "expense.delete", "expense", expense_id,
            {"amount_cents": row["amount_cents"], "category": row["category"]}, clock.now_str(),
        )
