"""Shared fixtures: one seeded database per test session, copied for every test that writes."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from flask import Flask
from flask.testing import FlaskClient

from smartlogistics import create_app, db
from smartlogistics.config import Config
from smartlogistics.seed import seed_database

ANCHOR = date(2026, 12, 19)
PASSWORD = "Test-Password-2026"
ADMIN = "admin@smartlogistics.example"
MANAGER_CASA = "manager.casa@smartlogistics.example"
DISPATCH_CASA = "dispatch.casa@smartlogistics.example"
MANAGER_RABAT = "manager.rabat@smartlogistics.example"
CASA_CENTRE, CASA_EST, RABAT = 1, 2, 3


@pytest.fixture(scope="session")
def seeded_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("seed") / "seed.db"
    conn = db.connect(str(path))
    db.migrate(conn, Config().migrations_dir)
    seed_database(conn, anchor=ANCHOR, password=PASSWORD)
    conn.close()
    return path


@pytest.fixture
def db_path(seeded_db: Path, tmp_path: Path) -> Path:
    target = tmp_path / "test.db"
    shutil.copy(seeded_db, target)
    return target


@pytest.fixture
def app(db_path: Path, tmp_path: Path) -> Flask:
    config = Config(
        env="test",
        database_path=str(db_path),
        secret_key="test-secret-" + "x" * 40,
        cookie_secure=False,
        demo_mode=True,
        frontend_dist=str(tmp_path / "no-dist"),
    )
    return create_app(config)


class ApiClient:
    """Test client that signs in and sends the CSRF header on writes, like the React app."""

    def __init__(self, client: FlaskClient) -> None:
        self.client = client

    def login(self, email: str, password: str = PASSWORD) -> ApiClient:
        response = self.client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.get_json()
        return self

    def _headers(self) -> dict[str, str]:
        cookie = self.client.get_cookie("sl_csrf")
        return {"X-CSRF-Token": cookie.value if cookie else ""}

    def get(self, url: str, **kwargs: Any) -> Any:
        return self.client.get(url, **kwargs)

    def post(self, url: str, json: Any = None, **kwargs: Any) -> Any:
        return self.client.post(url, json=json, headers=self._headers(), **kwargs)

    def delete(self, url: str) -> Any:
        return self.client.delete(url, headers=self._headers())


@pytest.fixture
def api(app: Flask) -> Iterator[ApiClient]:
    yield ApiClient(app.test_client())


@pytest.fixture
def admin(api: ApiClient) -> ApiClient:
    return api.login(ADMIN)


@pytest.fixture
def manager(api: ApiClient) -> ApiClient:
    return api.login(MANAGER_CASA)


@pytest.fixture
def dispatcher(api: ApiClient) -> ApiClient:
    return api.login(DISPATCH_CASA)
