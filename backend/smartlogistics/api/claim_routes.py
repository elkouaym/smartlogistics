"""Claims: list with SLA flags, create, change status."""

from __future__ import annotations

from flask import Response, jsonify

from ..auth import current_user, require_auth
from ..db import get_db
from ..schemas import ClaimCreateIn, ClaimQuery, ClaimTransitionIn
from ..services import claim_service
from . import api_bp
from .helpers import body, query


@api_bp.get("/claims")
@require_auth()
def list_claims() -> Response:
    return jsonify(claim_service.search(get_db(), current_user(), query(ClaimQuery)))


@api_bp.post("/claims")
@require_auth()
def create_claim() -> tuple[Response, int]:
    return jsonify(claim_service.create(get_db(), current_user(), body(ClaimCreateIn))), 201


@api_bp.post("/claims/<int:claim_id>/transitions")
@require_auth()
def transition_claim(claim_id: int) -> Response:
    return jsonify(claim_service.transition(get_db(), current_user(), claim_id, body(ClaimTransitionIn)))
