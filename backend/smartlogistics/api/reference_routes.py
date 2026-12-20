"""GET /reference — lists for filters and forms."""

from __future__ import annotations

from flask import Response, current_app, jsonify

from ..auth import current_user, require_auth
from ..db import get_db
from ..services import reference_service
from . import api_bp


@api_bp.get("/reference")
@require_auth()
def reference() -> Response:
    return jsonify(reference_service.reference(get_db(), current_user(), current_app.config["SL"].demo_mode))
