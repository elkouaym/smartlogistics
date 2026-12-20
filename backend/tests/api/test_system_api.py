from tests.conftest import ApiClient


def test_health_is_public(api: ApiClient) -> None:
    response = api.get("/api/v1/health")
    assert response.status_code == 200
    assert response.get_json()["database"] == "ok"


def test_openapi_lists_every_route(api: ApiClient) -> None:
    spec = api.get("/api/v1/openapi.json").get_json()
    assert spec["openapi"].startswith("3.1")
    paths = spec["paths"]
    assert "/api/v1/runs/{run_id}/close" in paths
    close = paths["/api/v1/runs/{run_id}/close"]["post"]
    assert close["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith("RunCloseIn")
    assert {"from", "to", "agency_id", "page"} <= {p["name"] for p in paths["/api/v1/parcels"]["get"]["parameters"]}
    flask_rules = {r.rule for r in api.client.application.url_map.iter_rules() if r.rule.startswith("/api/v1")}
    documented = {p.replace("{", "<int:").replace("}", ">") for p in paths}
    assert flask_rules == documented


def test_unknown_api_route_returns_json(api: ApiClient) -> None:
    response = api.get("/api/v1/nope")
    assert response.status_code == 404 and response.get_json()["error"]["code"] == "NOT_FOUND"


def test_spa_fallback_without_build(api: ApiClient) -> None:
    response = api.get("/tableau-de-bord")
    assert response.status_code == 503
    assert "npm run build" in response.get_data(as_text=True)
