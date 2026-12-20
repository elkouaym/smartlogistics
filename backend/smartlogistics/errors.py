"""API error type and JSON error handlers.

Every error body has the shape ``{"error": {"code", "message", "details?"}}``.
Messages are written in French for the end users of the interface.
"""

from __future__ import annotations

import logging
from typing import Any

from flask import Flask, Response, jsonify, request
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException

log = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def not_found(entity: str) -> ApiError:
    return ApiError(404, "NOT_FOUND", f"{entity} introuvable.")


def forbidden(message: str = "Action non autorisée pour votre rôle.", code: str = "FORBIDDEN") -> ApiError:
    return ApiError(403, code, message)


def conflict(code: str, message: str, details: Any = None) -> ApiError:
    return ApiError(409, code, message, details)


def unprocessable(code: str, message: str, details: Any = None) -> ApiError:
    return ApiError(422, code, message, details)


def _payload(code: str, message: str, details: Any = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"error": error}


_HTTP_MESSAGES = {
    400: "Requête invalide.",
    401: "Authentification requise.",
    403: "Accès refusé.",
    404: "Ressource introuvable.",
    405: "Méthode non autorisée.",
    413: "Fichier trop volumineux (2 Mo maximum).",
    415: "Type de contenu non pris en charge.",
}


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def _api_error(err: ApiError) -> tuple[Response, int]:
        return jsonify(_payload(err.code, err.message, err.details)), err.status

    @app.errorhandler(ValidationError)
    def _validation_error(err: ValidationError) -> tuple[Response, int]:
        details = [
            {"field": ".".join(str(part) for part in item["loc"]) or "body", "message": item["msg"]}
            for item in err.errors()
        ]
        return jsonify(_payload("VALIDATION_ERROR", "Certaines données sont invalides.", details)), 422

    @app.errorhandler(HTTPException)
    def _http_error(err: HTTPException) -> Any:
        if request.path.startswith("/api/"):
            status = err.code or 500
            code = (err.name or "HTTP_ERROR").upper().replace(" ", "_")
            return jsonify(_payload(code, _HTTP_MESSAGES.get(status, err.description or "Erreur."))), status
        return err

    @app.errorhandler(Exception)
    def _unhandled(err: Exception) -> tuple[Response, int]:
        log.exception("Unhandled error on %s %s", request.method, request.path)
        return jsonify(_payload("INTERNAL_ERROR", "Une erreur inattendue est survenue.")), 500
