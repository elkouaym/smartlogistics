"""Authentication (cookie session), CSRF protection and role-based access control."""

from __future__ import annotations

import hmac
from collections.abc import Callable
from dataclasses import dataclass
from functools import wraps
from typing import Any, TypeVar

from flask import Flask, current_app, g, request

from .db import get_db
from .errors import ApiError
from .security import decode_access_token

ACCESS_COOKIE = "sl_session"
CSRF_COOKIE = "sl_csrf"
CSRF_HEADER = "X-CSRF-Token"
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
CSRF_EXEMPT_PATHS = frozenset({"/api/v1/auth/login", "/api/v1/auth/demo"})

ADMIN, MANAGER, DISPATCHER = "ADMIN", "MANAGER", "DISPATCHER"
FINANCE_ROLES = frozenset({ADMIN, MANAGER})
ROLE_LABELS = {ADMIN: "Direction réseau", MANAGER: "Chef d'agence", DISPATCHER: "Dispatcher"}

F = TypeVar("F", bound=Callable[..., Any])


@dataclass(frozen=True)
class CurrentUser:
    id: int
    email: str
    full_name: str
    role: str
    agency_id: int | None
    agency_name: str | None

    @property
    def is_admin(self) -> bool:
        return self.role == ADMIN

    @property
    def can_see_finance(self) -> bool:
        return self.role in FINANCE_ROLES

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "role_label": ROLE_LABELS[self.role],
            "agency_id": self.agency_id,
            "agency_name": self.agency_name,
            "can_see_finance": self.can_see_finance,
        }


def load_user(user_id: int) -> CurrentUser | None:
    row = get_db().execute(
        """SELECT u.id, u.email, u.full_name, u.role, u.agency_id, u.is_active, a.name AS agency_name
           FROM users u LEFT JOIN agencies a ON a.id = u.agency_id
           WHERE u.id = ?""",
        (user_id,),
    ).fetchone()
    if row is None or not row["is_active"]:
        return None
    return CurrentUser(
        id=row["id"],
        email=row["email"],
        full_name=row["full_name"],
        role=row["role"],
        agency_id=row["agency_id"],
        agency_name=row["agency_name"],
    )


def register_auth_hooks(app: Flask) -> None:
    @app.before_request
    def _authenticate() -> None:
        if not request.path.startswith("/api/"):
            return
        g.user = None
        token = request.cookies.get(ACCESS_COOKIE)
        if token:
            claims = decode_access_token(token, current_app.config["SL"].secret_key)
            if claims is not None:
                g.user = load_user(int(claims["sub"]))
        if request.method in UNSAFE_METHODS and g.user is not None and request.path not in CSRF_EXEMPT_PATHS:
            sent = request.headers.get(CSRF_HEADER, "")
            expected = request.cookies.get(CSRF_COOKIE, "")
            if not expected or not hmac.compare_digest(sent, expected):
                raise ApiError(403, "CSRF_FAILED", "Jeton de sécurité manquant ou invalide. Rechargez la page.")


def current_user() -> CurrentUser:
    user: CurrentUser | None = g.get("user")
    if user is None:
        raise ApiError(401, "UNAUTHENTICATED", "Session absente ou expirée. Connectez-vous.")
    return user


def require_auth(roles: frozenset[str] | set[str] | None = None, finance: bool = False) -> Callable[[F], F]:
    """Decorator for endpoints: authenticated user, optional role list, optional finance access."""

    def decorator(fn: F) -> F:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            user = current_user()
            if roles is not None and user.role not in roles:
                raise ApiError(403, "FORBIDDEN", "Action non autorisée pour votre rôle.")
            if finance and not user.can_see_finance:
                raise ApiError(403, "FORBIDDEN_FINANCE", "Les données financières sont réservées aux responsables.")
            return fn(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator


def effective_agency(user: CurrentUser, requested: int | None) -> int | None:
    """Agency filter applied to a query: administrators choose, other roles are pinned to their agency."""
    if user.is_admin:
        return requested
    if requested is not None and requested != user.agency_id:
        raise ApiError(403, "FORBIDDEN_SCOPE", "Vous ne pouvez consulter que les données de votre agence.")
    return user.agency_id


def can_access_agency(user: CurrentUser, agency_id: int) -> bool:
    return user.is_admin or user.agency_id == agency_id
