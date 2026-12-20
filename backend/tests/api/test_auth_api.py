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
