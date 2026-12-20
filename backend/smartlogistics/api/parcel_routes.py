"""Parcels: search, create, detail, manual transitions, batch check-in, CSV import."""

from __future__ import annotations

from flask import Response, jsonify, request

from ..auth import current_user, require_auth
from ..db import get_db
from ..errors import ApiError
from ..schemas import ParcelCreateIn, ParcelQuery, ReceiveBatchIn, TransitionIn
from ..services import parcel_service
from . import api_bp
from .helpers import body, query


@api_bp.get("/parcels")
@require_auth()
def list_parcels() -> Response:
    return jsonify(parcel_service.search(get_db(), current_user(), query(ParcelQuery)))


@api_bp.post("/parcels")
@require_auth()
def create_parcel() -> tuple[Response, int]:
    return jsonify(parcel_service.create(get_db(), current_user(), body(ParcelCreateIn))), 201


@api_bp.get("/parcels/<int:parcel_id>")
@require_auth()
def get_parcel(parcel_id: int) -> Response:
    return jsonify(parcel_service.detail(get_db(), current_user(), parcel_id))


@api_bp.post("/parcels/<int:parcel_id>/transitions")
@require_auth()
def transition_parcel(parcel_id: int) -> Response:
    return jsonify(parcel_service.transition(get_db(), current_user(), parcel_id, body(TransitionIn)))


@api_bp.post("/parcels/receive")
@require_auth()
def receive_parcels() -> Response:
    data = body(ReceiveBatchIn)
    return jsonify(parcel_service.receive_batch(get_db(), current_user(), data.tracking_codes))


@api_bp.post("/parcels/import")
@require_auth()
def import_parcels() -> tuple[Response, int]:
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        raise ApiError(400, "FILE_REQUIRED", "Ajoutez un fichier CSV (champ « file »).")
    if not upload.filename.lower().endswith(".csv"):
        raise ApiError(415, "CSV_REQUIRED", "Seuls les fichiers .csv sont acceptés.")
    return jsonify(parcel_service.import_csv(get_db(), current_user(), upload.read())), 201


@api_bp.get("/parcels/import/template")
@require_auth()
def import_template() -> Response:
    return Response(
        "\ufeff" + parcel_service.CSV_TEMPLATE,
        mimetype="text/csv",
        headers={"Content-Disposition": 'attachment; filename="modele-import-colis.csv"'},
    )
