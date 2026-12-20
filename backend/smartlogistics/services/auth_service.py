"""Sign-in use case."""

from __future__ import annotations

import sqlite3

from .. import clock
from ..auth import CurrentUser, load_user
from ..db import transaction
from ..repositories import audit
from ..repositories import users as users_repo
from ..security import dummy_hash, verify_password


DEMO_DOMAIN = "@smartlogistics.example"
DEMO_ACCOUNTS = [
    {"email": "admin@smartlogistics.example", "label": "Direction réseau", "description": "Toutes les agences, finances et confidentialité"},
    {"email": "manager.casa@smartlogistics.example", "label": "Chef d'agence", "description": "Casablanca Centre, avec les finances"},
    {"email": "dispatch.casa@smartlogistics.example", "label": "Dispatcher", "description": "Casablanca Centre, opérations sans finances"},
]


def demo_user(conn: sqlite3.Connection, email: str) -> CurrentUser | None:
    """Demo accounts only (seeded, fictional domain). The caller checks that demo mode is on."""
    if not email.lower().endswith(DEMO_DOMAIN):
        return None
    row = users_repo.by_email(conn, email)
    if row is None or not row["is_active"]:
        return None
    now = clock.now_str()
    with transaction(conn):
        users_repo.touch_login(conn, row["id"], now)
        audit.log(conn, row["id"], "auth.demo_login", "user", row["id"], None, now)
    return load_user(int(row["id"]))


def authenticate(conn: sqlite3.Connection, email: str, password: str) -> CurrentUser | None:
    row = users_repo.by_email(conn, email)
    if row is None or not row["is_active"]:
        verify_password(password, dummy_hash())  # same cost as a real check: no account enumeration by timing
        return None
    if not verify_password(password, row["password_hash"]):
        return None
    now = clock.now_str()
    with transaction(conn):
        users_repo.touch_login(conn, row["id"], now)
        audit.log(conn, row["id"], "auth.login", "user", row["id"], None, now)
    return load_user(int(row["id"]))
