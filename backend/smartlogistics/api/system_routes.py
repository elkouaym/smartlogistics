"""GET /health · GET /openapi.json (public)."""

from __future__ import annotations

import sqlite3

from flask import Response, jsonify

from .. import __version__
from ..db import get_db
from . import api_bp
from .openapi import build_spec


@api_bp.get("/health")
def health() -> tuple[Response, int]:
    try:
        get_db().execute("SELECT 1 FROM schema_migrations LIMIT 1").fetchone()
        database = "ok"
    except sqlite3.Error:
        database = "unavailable"
    status = 200 if database == "ok" else 503
    return jsonify({"status": "ok" if status == 200 else "degraded", "database": database, "version": __version__}), status


@api_bp.get("/openapi.json")
def openapi() -> Response:
    return jsonify(build_spec(__version__))
