"""POST /auth/login · POST /auth/demo · POST /auth/logout · GET /auth/me · GET /auth/session · GET /meta"""

from __future__ import annotations

from flask import Response, current_app, g, jsonify, request

from ..auth import ACCESS_COOKIE, CSRF_COOKIE, CurrentUser, current_user, require_auth
from ..db import get_db
from ..errors import ApiError
from ..schemas import DemoLoginIn, LoginIn
from ..security import LoginRateLimiter, create_access_token, new_csrf_token
from ..services import auth_service
from . import api_bp
from .helpers import body


def _session_response(user: CurrentUser) -> Response:
    cfg = current_app.config["SL"]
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


@api_bp.post("/auth/login")
def login() -> Response:
    payload = body(LoginIn)
    limiter: LoginRateLimiter = current_app.extensions["sl_login_limiter"]
    key = f"{payload.email.lower()}|{request.remote_addr or '-'}"
    if limiter.is_blocked(key):
        raise ApiError(429, "TOO_MANY_ATTEMPTS", "Trop de tentatives échouées. Réessayez dans 15 minutes.")
    user = auth_service.authenticate(get_db(), payload.email, payload.password)
    if user is None:
        limiter.register_failure(key)
        raise ApiError(401, "INVALID_CREDENTIALS", "E-mail ou mot de passe incorrect.")
    limiter.reset(key)
    return _session_response(user)


@api_bp.post("/auth/demo")
def demo_login() -> Response:
    """One-click sign-in on the seeded demo accounts. Only exists when SL_DEMO_MODE is on."""
    if not current_app.config["SL"].demo_mode:
        raise ApiError(404, "NOT_FOUND", "Ressource introuvable.")
    payload = body(DemoLoginIn)
    user = auth_service.demo_user(get_db(), payload.email)
    if user is None:
        raise ApiError(404, "UNKNOWN_DEMO_ACCOUNT", "Compte de démonstration inconnu.")
    return _session_response(user)


@api_bp.get("/meta")
def meta() -> Response:
    """Public facts the sign-in page needs before authentication."""
    demo = current_app.config["SL"].demo_mode
    return jsonify({"demo_mode": demo, "demo_accounts": auth_service.DEMO_ACCOUNTS if demo else []})


@api_bp.get("/auth/session")
def session() -> Response:
    """Who is signed in: answers 200 with a null user instead of 401, so the app can ask on start-up."""
    user: CurrentUser | None = g.get("user")
    return jsonify({"user": user.to_dict() if user else None})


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
