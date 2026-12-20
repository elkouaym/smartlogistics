"""POST /privacy/anonymize — recipient data deletion requests (administrators only)."""

from __future__ import annotations

from flask import Response, jsonify

from ..auth import ADMIN, current_user, require_auth
from ..db import get_db
from ..schemas import AnonymizeIn
from ..services import privacy_service
from . import api_bp
from .helpers import body


@api_bp.post("/privacy/anonymize")
@require_auth(roles=frozenset({ADMIN}))
def anonymize() -> Response:
    data = body(AnonymizeIn)
    return jsonify(privacy_service.anonymize_recipient(get_db(), current_user(), data.recipient_phone))
