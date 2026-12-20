"""Expenses (finance roles: ADMIN, MANAGER)."""

from __future__ import annotations

from flask import Response, jsonify

from ..auth import current_user, require_auth
from ..db import get_db
from ..schemas import ExpenseCreateIn, ExpenseQuery
from ..services import expense_service
from . import api_bp
from .helpers import body, query


@api_bp.get("/expenses")
@require_auth(finance=True)
def list_expenses() -> Response:
    return jsonify(expense_service.search(get_db(), current_user(), query(ExpenseQuery)))


@api_bp.post("/expenses")
@require_auth(finance=True)
def create_expense() -> tuple[Response, int]:
    return jsonify(expense_service.create(get_db(), current_user(), body(ExpenseCreateIn))), 201


@api_bp.delete("/expenses/<int:expense_id>")
@require_auth(finance=True)
def delete_expense(expense_id: int) -> tuple[str, int]:
    expense_service.delete(get_db(), current_user(), expense_id)
    return "", 204
