"""Planning, start and end-of-day check (pointage) with cash reconciliation."""

from datetime import timedelta
from typing import Any

from smartlogistics import clock
from tests.api.test_parcels_api import _new_parcel
from tests.conftest import CASA_CENTRE, ApiClient


def _received_parcel(api: ApiClient, **overrides: Any) -> dict[str, Any]:
    parcel = _new_parcel(api, **overrides)
    api.post(f"/api/v1/parcels/{parcel['id']}/transitions", json={"to_status": "RECEIVED"})
    return parcel


def _couriers(api: ApiClient) -> list[dict[str, Any]]:
    return [c for c in api.get("/api/v1/reference").get_json()["couriers"] if c["agency_id"] == CASA_CENTRE]


def _plan(api: ApiClient, courier_id: int, parcel_ids: list[int], day: str | None = None) -> Any:
    return api.post("/api/v1/runs", json={"courier_id": courier_id, "run_date": day or clock.today().isoformat(),
                                          "parcel_ids": parcel_ids})


def test_planning_suggests_a_courier_per_district(dispatcher: ApiClient) -> None:
    parcel = _received_parcel(dispatcher)
    board = dispatcher.get("/api/v1/runs/planning").get_json()
    assert board["agency_id"] == CASA_CENTRE
    group = next(g for g in board["groups"] if any(p["id"] == parcel["id"] for p in g["parcels"]))
    covering = {c["id"] for c in board["couriers"] if group["sector"]["id"] in c["sector_ids"]}
    assert group["suggested_courier_id"] in covering


def test_admin_must_choose_an_agency_to_plan(admin: ApiClient) -> None:
    assert admin.get("/api/v1/runs/planning").get_json()["error"]["code"] == "AGENCY_REQUIRED"


def test_run_rules_past_date_capacity_and_status(dispatcher: ApiClient) -> None:
    parcel = _received_parcel(dispatcher)
    courier = _couriers(dispatcher)[0]
    yesterday = (clock.today() - timedelta(days=1)).isoformat()
    assert _plan(dispatcher, courier["id"], [parcel["id"]], yesterday).get_json()["error"]["code"] == "PAST_DATE"
    too_many = _plan(dispatcher, courier["id"], list(range(1, courier["capacity"] + 2)))
    assert too_many.get_json()["error"]["code"] == "CAPACITY_EXCEEDED"
    delivered = dispatcher.get("/api/v1/parcels?status=DELIVERED&page_size=1").get_json()["items"][0]
    refused = _plan(dispatcher, courier["id"], [delivered["id"]])
    assert refused.status_code == 409 and refused.get_json()["error"]["code"] == "PARCELS_NOT_ASSIGNABLE"


def test_full_run_with_cash_gap(dispatcher: ApiClient) -> None:
    first = _received_parcel(dispatcher, cod_amount_cents=30_000)
    second = _received_parcel(dispatcher, cod_amount_cents=12_000)
    third = _received_parcel(dispatcher, cod_amount_cents=5_000)
    courier = _couriers(dispatcher)[1]
    run = _plan(dispatcher, courier["id"], [first["id"], second["id"], third["id"]]).get_json()["run"]
    assert run["status"] == "PLANNED" and run["parcel_count"] == 3

    removed = dispatcher.delete(f"/api/v1/runs/{run['id']}/parcels/{third['id']}").get_json()
    assert removed["run"]["parcel_count"] == 2
    assert dispatcher.get(f"/api/v1/parcels/{third['id']}").get_json()["parcel"]["status"] == "RECEIVED"

    started = dispatcher.post(f"/api/v1/runs/{run['id']}/start").get_json()
    assert started["run"]["status"] == "IN_PROGRESS"
    assert {s["status"] for s in started["stops"]} == {"OUT_FOR_DELIVERY"}
    assert dispatcher.post(f"/api/v1/runs/{run['id']}/start").status_code == 409

    missing = dispatcher.post(f"/api/v1/runs/{run['id']}/close", json={
        "declared_cash_cents": 0, "stops": [{"parcel_id": first["id"], "outcome": "DELIVERED"}]})
    assert missing.status_code == 422 and missing.get_json()["error"]["details"] == [second["tracking_code"]]

    closed = dispatcher.post(f"/api/v1/runs/{run['id']}/close", json={
        "declared_cash_cents": 25_000,
        "stops": [{"parcel_id": first["id"], "outcome": "DELIVERED"},
                  {"parcel_id": second["id"], "outcome": "REFUSED"}]}).get_json()
    assert closed["run"]["status"] == "CLOSED"
    assert closed["summary"]["expected_cash_cents"] == 30_000
    assert closed["summary"]["cash_gap_cents"] == -5_000
    assert "Écart de caisse" in closed["summary"]["message"]
    statuses = {s["tracking_code"]: s["status"] for s in closed["stops"]}
    assert statuses == {first["tracking_code"]: "DELIVERED", second["tracking_code"]: "RETURNING"}


def test_third_failed_attempt_returns_the_parcel(dispatcher: ApiClient) -> None:
    parcel = _received_parcel(dispatcher)
    couriers = _couriers(dispatcher)[:3]  # one run per courier and day: three couriers, three attempts today
    for attempt, courier in enumerate(couriers, start=1):
        run = _plan(dispatcher, courier["id"], [parcel["id"]]).get_json()["run"]
        dispatcher.post(f"/api/v1/runs/{run['id']}/start")
        closed = dispatcher.post(f"/api/v1/runs/{run['id']}/close", json={
            "declared_cash_cents": 0,
            "stops": [{"parcel_id": parcel["id"], "outcome": "FAILED", "failure_reason": "UNREACHABLE"}]}).get_json()
        detail = dispatcher.get(f"/api/v1/parcels/{parcel['id']}").get_json()["parcel"]
        assert detail["attempts"] == attempt
        if attempt < 3:
            assert detail["status"] == "FAILED_ATTEMPT"
        else:
            assert closed["summary"]["auto_returned"] == 1
            assert detail["status"] == "RETURNING" and detail["return_reason"] == "UNREACHABLE"
    blocked = _plan(dispatcher, _couriers(dispatcher)[3]["id"], [parcel["id"]])
    assert blocked.status_code == 409


def test_failed_outcome_needs_a_reason(dispatcher: ApiClient) -> None:
    response = dispatcher.post("/api/v1/runs/1/close", json={
        "declared_cash_cents": 0, "stops": [{"parcel_id": 1, "outcome": "FAILED"}]})
    assert response.status_code == 422


def test_closing_a_seeded_in_progress_run(dispatcher: ApiClient) -> None:
    run = dispatcher.get("/api/v1/runs?status=IN_PROGRESS").get_json()["items"][0]
    stops = dispatcher.get(f"/api/v1/runs/{run['id']}").get_json()["stops"]
    expected = sum(s["cod_amount_cents"] for s in stops)
    closed = dispatcher.post(f"/api/v1/runs/{run['id']}/close", json={
        "declared_cash_cents": expected,
        "stops": [{"parcel_id": s["parcel_id"], "outcome": "DELIVERED"} for s in stops]}).get_json()
    assert closed["summary"]["cash_gap_cents"] == 0 and closed["summary"]["delivered"] == len(stops)


def test_planning_skips_couriers_already_on_the_road(dispatcher: ApiClient) -> None:
    courier = _couriers(dispatcher)[0]
    parcel = _received_parcel(dispatcher)
    run = _plan(dispatcher, courier["id"], [parcel["id"]]).get_json()["run"]
    assert dispatcher.post(f"/api/v1/runs/{run['id']}/start").status_code == 200
    _received_parcel(dispatcher)  # something left to plan today
    board = dispatcher.get("/api/v1/runs/planning").get_json()
    entry = next(c for c in board["couriers"] if c["id"] == courier["id"])
    assert entry["available"] is False
    assert all(g["suggested_courier_id"] != courier["id"] for g in board["groups"])
