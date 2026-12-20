"""POST /auth/login · POST /auth/logout · GET /auth/me"""

from __future__ import annotations

from flask import Response, current_app, jsonify, request

from ..auth import ACCESS_COOKIE, CSRF_COOKIE, current_user, require_auth
from ..db import get_db
from ..errors import ApiError
from ..schemas import LoginIn
from ..security import LoginRateLimiter, create_access_token, new_csrf_token
from ..services import auth_service
from . import api_bp
from .helpers import body


@api_bp.post("/auth/login")
def login() -> Response:
    payload = body(LoginIn)
    cfg = current_app.config["SL"]
    limiter: LoginRateLimiter = current_app.extensions["sl_login_limiter"]
    key = f"{payload.email.lower()}|{request.remote_addr or '-'}"
    if limiter.is_blocked(key):
        raise ApiError(429, "TOO_MANY_ATTEMPTS", "Trop de tentatives échouées. Réessayez dans 15 minutes.")
    user = auth_service.authenticate(get_db(), payload.email, payload.password)
    if user is None:
        limiter.register_failure(key)
        raise ApiError(401, "INVALID_CREDENTIALS", "E-mail ou mot de passe incorrect.")
    limiter.reset(key)
    token = create_access_token(user.id, user.role, user.agency_id, cfg.secret_key, cfg.access_token_ttl_minutes)
    response = jsonify({"user": user.to_dict()})
    max_age = cfg.access_token_ttl_minutes * 60
    response.set_cookie(
        ACCESS_COOKIE, token, max_age=max_age, httponly=True, secure=cfg.cookie_secure, samesite="Strict", path="/"
    )
    response.set_cookie(
        CSRF_COOKIE, new_csrf_token(), max_age=max_age, httponly=False, secure=cfg.cookie_secure, samesite="Strict", path="/"
    )
    return response


@api_bp.post("/auth/logout")
def logout() -> Response:
    response = jsonify({"ok": True})
    response.delete_cookie(ACCESS_COOKIE, path="/", samesite="Strict")
    response.delete_cookie(CSRF_COOKIE, path="/", samesite="Strict")
    return response


@api_bp.get("/auth/me")
@require_auth()
def me() -> Response:
    return jsonify({"user": current_user().to_dict()})
