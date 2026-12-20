from smartlogistics import clock
from tests.api.test_parcels_api import _new_parcel
from tests.conftest import CASA_CENTRE, RABAT, ApiClient


def test_claim_rules_and_lifecycle(manager: ApiClient) -> None:
    delivered = manager.get("/api/v1/parcels?status=DELIVERED&page_size=1").get_json()["items"][0]
    returned = manager.get("/api/v1/parcels?status=RETURNED&page_size=1").get_json()["items"][0]
    created = _new_parcel(manager)
    text = "Le client signale un problème sur ce colis."

    def claim(code: str, type_: str) -> object:
        return manager.post("/api/v1/claims", json={"tracking_code": code, "type": type_, "description": text})

    assert claim(created["tracking_code"], "LATE").get_json()["error"]["code"] == "PARCEL_NOT_HANDLED"
    assert claim(returned["tracking_code"], "COD_DISPUTE").get_json()["error"]["code"] == "COD_DISPUTE_NEEDS_DELIVERY"
    opened = claim(delivered["tracking_code"], "COD_DISPUTE").get_json()
    assert opened["status"] == "OPEN" and opened["response_due_at"] > opened["opened_at"]
    assert claim(delivered["tracking_code"], "COD_DISPUTE").get_json()["error"]["code"] == "DUPLICATE_CLAIM"

    url = f"/api/v1/claims/{opened['id']}/transitions"
    assert manager.post(url, json={"to_status": "RESOLVED", "resolution": "ok"}).status_code == 409
    in_progress = manager.post(url, json={"to_status": "IN_PROGRESS"}).get_json()
    assert in_progress["first_response_at"] is not None
    assert manager.post(url, json={"to_status": "RESOLVED"}).get_json()["error"]["code"] == "RESOLUTION_REQUIRED"
    resolved = manager.post(url, json={"to_status": "RESOLVED", "resolution": "Montant vérifié, conforme."}).get_json()
    assert resolved["status"] == "RESOLVED" and resolved["closed_at"] and resolved["allowed_transitions"] == []


def test_overdue_claims_filter(admin: ApiClient) -> None:
    page = admin.get("/api/v1/claims?overdue=true&page_size=100").get_json()
    assert page["total"] == page["summary"]["overdue"] > 0
    assert all(c["overdue"] and c["status"] == "OPEN" for c in page["items"])


def test_expenses_crud_and_rules(manager: ApiClient) -> None:
    today = clock.today().isoformat()
    created = manager.post("/api/v1/expenses", json={"agency_id": CASA_CENTRE, "category": "FUEL", "amount_cents": 45_000,
                                                     "spent_on": today, "description": "Plein du fourgon"})
    assert created.status_code == 201
    expense = created.get_json()
    listing = manager.get(f"/api/v1/expenses?from={today}&to={today}&category=FUEL").get_json()
    assert expense["id"] in [e["id"] for e in listing["items"]]
    assert listing["total_cents"] >= 45_000
    future = manager.post("/api/v1/expenses", json={"agency_id": CASA_CENTRE, "category": "FUEL", "amount_cents": 100,
                                                    "spent_on": "2999-01-01", "description": "Futur"})
    assert future.get_json()["error"]["code"] == "FUTURE_DATE"
    other = manager.post("/api/v1/expenses", json={"agency_id": RABAT, "category": "FUEL", "amount_cents": 100,
                                                   "spent_on": today, "description": "Autre agence"})
    assert other.status_code == 403
    assert manager.delete(f"/api/v1/expenses/{expense['id']}").status_code == 204
    assert manager.delete(f"/api/v1/expenses/{expense['id']}").status_code == 404
