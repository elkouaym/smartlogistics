"""REST API (JSON) under /api/v1. Controllers stay thin: parse → service → serialise."""

from __future__ import annotations

from flask import Blueprint

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")

# Route modules register themselves on the blueprint when imported.
from . import (  # noqa: E402,F401
    analytics_routes,
    auth_routes,
    claim_routes,
    expense_routes,
    export_routes,
    parcel_routes,
    privacy_routes,
    reference_routes,
    run_routes,
    system_routes,
)
