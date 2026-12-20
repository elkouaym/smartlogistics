"""Delivery runs: list, planning, create, start, close (pointage + cash), remove a parcel."""

from __future__ import annotations

from flask import Response, jsonify

from ..auth import current_user, require_auth
from ..db import get_db
from ..schemas import PlanningQuery, RunCloseIn, RunCreateIn, RunQuery
from ..services import run_service
from . import api_bp
from .helpers import body, query


@api_bp.get("/runs")
@require_auth()
def list_runs() -> Response:
    return jsonify(run_service.search(get_db(), current_user(), query(RunQuery)))


@api_bp.get("/runs/planning")
@require_auth()
def planning() -> Response:
    return jsonify(run_service.planning(get_db(), current_user(), query(PlanningQuery)))


@api_bp.post("/runs")
@require_auth()
def create_run() -> tuple[Response, int]:
    return jsonify(run_service.create(get_db(), current_user(), body(RunCreateIn))), 201


@api_bp.get("/runs/<int:run_id>")
@require_auth()
def get_run(run_id: int) -> Response:
    return jsonify(run_service.detail(get_db(), current_user(), run_id))


@api_bp.post("/runs/<int:run_id>/start")
@require_auth()
def start_run(run_id: int) -> Response:
    return jsonify(run_service.start(get_db(), current_user(), run_id))


@api_bp.post("/runs/<int:run_id>/close")
@require_auth()
def close_run(run_id: int) -> Response:
    return jsonify(run_service.close(get_db(), current_user(), run_id, body(RunCloseIn)))


@api_bp.delete("/runs/<int:run_id>/parcels/<int:parcel_id>")
@require_auth()
def remove_parcel(run_id: int, parcel_id: int) -> Response:
    return jsonify(run_service.remove_parcel(get_db(), current_user(), run_id, parcel_id))
