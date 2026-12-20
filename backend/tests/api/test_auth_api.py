from tests.conftest import ADMIN, PASSWORD, ApiClient


def test_login_sets_secure_cookies_and_returns_the_user(api: ApiClient) -> None:
    response = api.client.post("/api/v1/auth/login", json={"email": ADMIN, "password": PASSWORD})
    assert response.status_code == 200
    assert response.get_json()["user"]["role"] == "ADMIN"
    cookies = response.headers.getlist("Set-Cookie")
    session = next(c for c in cookies if c.startswith("sl_session="))
    assert "HttpOnly" in session and "SameSite=Strict" in session
    csrf = next(c for c in cookies if c.startswith("sl_csrf="))
    assert "HttpOnly" not in csrf


def test_wrong_password_and_unknown_email_get_the_same_answer(api: ApiClient) -> None:
    wrong = api.client.post("/api/v1/auth/login", json={"email": ADMIN, "password": "nope"})
    unknown = api.client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.get_json() == unknown.get_json()


def test_login_is_throttled_after_five_failures(api: ApiClient) -> None:
    for _ in range(5):
        assert api.client.post("/api/v1/auth/login", json={"email": ADMIN, "password": "bad"}).status_code == 401
    blocked = api.client.post("/api/v1/auth/login", json={"email": ADMIN, "password": PASSWORD})
    assert blocked.status_code == 429


def test_invalid_login_body_is_rejected(api: ApiClient) -> None:
    response = api.client.post("/api/v1/auth/login", json={"email": "not-an-email", "password": "x"})
    assert response.status_code == 422
    assert response.get_json()["error"]["code"] == "VALIDATION_ERROR"
    assert api.client.post("/api/v1/auth/login", data="email=x").status_code == 400


def test_protected_endpoints_need_a_session(api: ApiClient) -> None:
    response = api.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "UNAUTHENTICATED"


def test_writes_need_the_csrf_header(admin: ApiClient) -> None:
    response = admin.client.post("/api/v1/parcels/receive", json={"tracking_codes": ["SL0000-00000"]})
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "CSRF_FAILED"
    assert admin.post("/api/v1/parcels/receive", json={"tracking_codes": ["SL0000-00000"]}).status_code == 200


def test_me_and_logout(admin: ApiClient) -> None:
    assert admin.get("/api/v1/auth/me").get_json()["user"]["email"] == ADMIN
    assert admin.post("/api/v1/auth/logout").status_code == 200
    assert admin.get("/api/v1/auth/me").status_code == 401


def test_security_headers_are_set(api: ApiClient) -> None:
    response = api.get("/api/v1/health")
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_demo_login_only_for_demo_accounts(api: ApiClient) -> None:
    meta = api.get("/api/v1/meta").get_json()
    assert meta["demo_mode"] is True and len(meta["demo_accounts"]) == 3
    response = api.client.post("/api/v1/auth/demo", json={"email": "dispatch.casa@smartlogistics.example"})
    assert response.status_code == 200 and response.get_json()["user"]["role"] == "DISPATCHER"
    assert api.client.post("/api/v1/auth/demo", json={"email": "someone@gmail.com"}).status_code == 404


def test_demo_login_is_disabled_outside_demo_mode(app: object, db_path: object, tmp_path: object) -> None:
    from pathlib import Path

    from smartlogistics import create_app
    from smartlogistics.config import Config

    prod_like = create_app(Config(env="test", database_path=str(db_path), secret_key="s" * 48, demo_mode=False,
                                  frontend_dist=str(Path(str(tmp_path)) / "none")))
    client = prod_like.test_client()
    assert client.post("/api/v1/auth/demo", json={"email": ADMIN}).status_code == 404
    assert client.get("/api/v1/meta").get_json() == {"demo_mode": False, "demo_accounts": []}


def test_session_answers_without_error_when_signed_out(api: ApiClient) -> None:
    response = api.get("/api/v1/auth/session")
    assert response.status_code == 200
    assert response.get_json() == {"user": None}


def test_session_returns_the_signed_in_user(admin: ApiClient) -> None:
    response = admin.get("/api/v1/auth/session")
    assert response.status_code == 200
    assert response.get_json()["user"]["role"] == "ADMIN"
