"""Configuration loaded from environment variables (prefix SL_)."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]

_DEFAULT_DB = str(ROOT_DIR / "var" / "smartlogistics.db")
MIN_SECRET_LENGTH = 32  # HS256 key: at least 256 bits (RFC 7518 §3.2)
_DEFAULT_DIST = str(ROOT_DIR / "frontend" / "dist")
_DEFAULT_MIGRATIONS = str(ROOT_DIR / "database" / "migrations")


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    env: str = "development"
    database_path: str = _DEFAULT_DB
    secret_key: str = ""
    cookie_secure: bool = False
    access_token_ttl_minutes: int = 480
    demo_mode: bool = True
    seed_demo_password: str = "Demo!2026"
    frontend_dist: str = _DEFAULT_DIST
    migrations_dir: str = _DEFAULT_MIGRATIONS
    auto_migrate: bool = True
    login_max_attempts: int = 5
    login_window_seconds: int = 900

    @classmethod
    def from_env(cls) -> Config:
        env = os.environ.get("SL_ENV", "development").strip().lower()
        secret = os.environ.get("SL_SECRET_KEY", "").strip()
        if env == "production" and len(secret) < MIN_SECRET_LENGTH:
            raise RuntimeError(
                f"SL_SECRET_KEY must be set to at least {MIN_SECRET_LENGTH} characters when SL_ENV=production"
            )
        if not secret:
            # Development fallback: random per process, so sessions end when the server restarts.
            secret = secrets.token_urlsafe(48)
        db_path = os.environ.get("SL_DATABASE_PATH", "").strip() or _DEFAULT_DB
        if db_path != ":memory:" and not os.path.isabs(db_path):
            db_path = str(ROOT_DIR / db_path)
        return cls(
            env=env,
            database_path=db_path,
            secret_key=secret,
            cookie_secure=_bool(os.environ.get("SL_COOKIE_SECURE"), env == "production"),
            access_token_ttl_minutes=int(os.environ.get("SL_ACCESS_TOKEN_TTL_MINUTES", "480")),
            demo_mode=_bool(os.environ.get("SL_DEMO_MODE"), env != "production"),
            seed_demo_password=os.environ.get("SL_SEED_DEMO_PASSWORD", "Demo!2026"),
            frontend_dist=os.environ.get("SL_FRONTEND_DIST", "").strip() or _DEFAULT_DIST,
            auto_migrate=_bool(os.environ.get("SL_AUTO_MIGRATE"), env != "production"),
        )

    def with_overrides(self, **changes: Any) -> Config:
        return replace(self, **changes)
