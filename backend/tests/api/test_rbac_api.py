"""Role-based access control and agency scoping (business rule BR-12)."""

from tests.conftest import CASA_CENTRE, RABAT, ApiClient


def test_manager_only_sees_his_agency(manager: ApiClient) -> None:
    parcels = manager.get("/api/v1/parcels?page_size=100").get_json()["items"]
    assert parcels and {p["agency"]["id"] for p in parcels} == {CASA_CENTRE}
    assert manager.get(f"/api/v1/parcels?agency_id={RABAT}").status_code == 403
    reference = manager.get("/api/v1/reference").get_json()
    assert [a["id"] for a in reference["agencies"]] == [CASA_CENTRE]
    assert {c["agency_id"] for c in reference["couriers"]} == {CASA_CENTRE}


def test_resources_of_another_agency_are_hidden(manager: ApiClient, admin: ApiClient) -> None:
    rabat_parcel = admin.get(f"/api/v1/parcels?agency_id={RABAT}&page_size=1").get_json()["items"][0]
    admin.post("/api/v1/auth/logout")
    manager.login("manager.casa@smartlogistics.example")
    assert manager.get(f"/api/v1/parcels/{rabat_parcel['id']}").status_code == 404


def test_dispatcher_has_no_access_to_finance(dispatcher: ApiClient) -> None:
    assert dispatcher.get("/api/v1/expenses").status_code == 403
    overview = dispatcher.get("/api/v1/analytics/overview").get_json()
    assert overview["finance"] is None
    sellers = dispatcher.get("/api/v1/analytics/performance?dimension=seller").get_json()
    assert sellers["finance"] is False
    assert "margin" not in sellers["rows"][0]


def test_manager_sees_finance(manager: ApiClient) -> None:
    overview = manager.get("/api/v1/analytics/overview").get_json()
    assert overview["finance"]["revenue_cents"] > 0
    sellers = manager.get("/api/v1/analytics/performance?dimension=seller").get_json()
    assert sellers["finance"] is True and "margin" in sellers["rows"][0]


def test_admin_can_filter_any_agency(admin: ApiClient) -> None:
    rabat = admin.get(f"/api/v1/analytics/overview?agency_id={RABAT}").get_json()
    network = admin.get("/api/v1/analytics/overview").get_json()
    assert 0 < rabat["kpis"]["volume"] < network["kpis"]["volume"]


def test_privacy_requests_are_admin_only(manager: ApiClient) -> None:
    response = manager.post("/api/v1/privacy/anonymize", json={"recipient_phone": "+212 000 123456"})
    assert response.status_code == 403
