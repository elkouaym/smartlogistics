"""Request parsing helpers shared by controllers."""

from __future__ import annotations

from typing import TypeVar

from flask import request
from pydantic import BaseModel

from ..errors import ApiError

M = TypeVar("M", bound=BaseModel)


def body(model: type[M]) -> M:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ApiError(400, "INVALID_JSON", "Le corps de la requête doit être un objet JSON (Content-Type: application/json).")
    return model.model_validate(payload)


def query(model: type[M]) -> M:
    return model.model_validate({key: value for key, value in request.args.items() if value != ""})
