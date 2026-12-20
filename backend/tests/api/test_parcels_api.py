import io
from typing import Any

from tests.conftest import CASA_CENTRE, ApiClient


def _new_parcel(api: ApiClient, **overrides: Any) -> dict[str, Any]:
    ref = api.get("/api/v1/reference").get_json()
    sector = next(s for s in ref["sectors"] if s["agency_id"] == CASA_CENTRE)
    payload = {
        "seller_id": ref["sellers"][0]["id"],
        "sector_id": sector["id"],
        "category_code": "MODE",
        "recipient_name": "Client Test",
        "recipient_phone": "+212 000 111222",
        "recipient_address": "12, rue des Tests, Maârif",
        "cod_amount_cents": 24_990,
        **overrides,
    }
    response = api.post("/api/v1/parcels", json=payload)
    assert response.status_code == 201, response.get_json()
    parcel: dict[str, Any] = response.get_json()["parcel"]
    return parcel


def test_search_paginates_sorts_and_filters(admin: ApiClient) -> None:
    page = admin.get("/api/v1/parcels?page=2&page_size=10&sort=cod_amount&order=desc").get_json()
    assert page["page"] == 2 and len(page["items"]) == 10 and page["total"] > 20_000
    amounts = [p["cod_amount_cents"] for p in page["items"]]
    assert amounts == sorted(amounts, reverse=True)
    delivered = admin.get("/api/v1/parcels?status=DELIVERED&page_size=50").get_json()["items"]
    assert {p["status"] for p in delivered} == {"DELIVERED"}
    one = delivered[0]["tracking_code"]
    found = admin.get(f"/api/v1/parcels?q={one}").get_json()["items"]
    assert [p["tracking_code"] for p in found] == [one]


def test_search_rejects_unknown_status_and_sort(admin: ApiClient) -> None:
    assert admin.get("/api/v1/parcels?status=LOST").status_code == 422
    assert admin.get("/api/v1/parcels?sort=recipient_phone").status_code == 422


def test_like_wildcards_are_escaped(admin: ApiClient) -> None:
    assert admin.get("/api/v1/parcels?q=%25").get_json()["total"] == 0


def test_create_parcel_snapshots_fees_and_logs_history(manager: ApiClient) -> None:
    parcel = _new_parcel(manager)
    assert parcel["status"] == "CREATED" and parcel["tracking_code"].startswith("SL")
    assert parcel["delivery_fee_cents"] > 0
    detail = manager.get(f"/api/v1/parcels/{parcel['id']}").get_json()
    assert [h["to_status"] for h in detail["history"]] == ["CREATED"]
    assert [t["to"] for t in detail["allowed_transitions"]] == ["RECEIVED", "CANCELLED"]


def test_create_parcel_validates_input(manager: ApiClient) -> None:
    response = manager.post("/api/v1/parcels", json={"seller_id": 1, "sector_id": 1, "category_code": "MODE",
                                                     "recipient_name": "A", "recipient_phone": "abc",
                                                     "recipient_address": "x", "cod_amount_cents": -5})
    assert response.status_code == 422
    fields = {d["field"] for d in response.get_json()["error"]["details"]}
    assert {"recipient_name", "recipient_phone", "recipient_address", "cod_amount_cents"} <= fields
    assert manager.post("/api/v1/parcels", json={"unexpected": True}).status_code == 422


def test_manager_cannot_create_in_another_agency(manager: ApiClient) -> None:
    response = manager.post("/api/v1/parcels", json={"seller_id": 1, "sector_id": 13, "category_code": "MODE",
                                                     "recipient_name": "Client", "recipient_phone": "+212 000 111222",
                                                     "recipient_address": "Rue 1, Agdal", "cod_amount_cents": 100})
    assert response.status_code == 403


def test_manual_transitions_follow_the_state_machine(manager: ApiClient) -> None:
    parcel = _new_parcel(manager)
    url = f"/api/v1/parcels/{parcel['id']}/transitions"
    assert manager.post(url, json={"to_status": "ASSIGNED"}).get_json()["error"]["code"] == "INVALID_TRANSITION"
    assert manager.post(url, json={"to_status": "DELIVERED"}).status_code == 409
    received = manager.post(url, json={"to_status": "RECEIVED"}).get_json()
    assert received["parcel"]["status"] == "RECEIVED" and received["parcel"]["received_at"]
    assert manager.post(url, json={"to_status": "ASSIGNED"}).get_json()["error"]["code"] == "WORKFLOW_ONLY"
    refused = manager.post(url, json={"to_status": "RETURNING", "return_reason": "REFUSED"})
    assert refused.get_json()["error"]["code"] == "REASON_NOT_APPLICABLE"
    returning = manager.post(url, json={"to_status": "RETURNING", "return_reason": "SELLER_CANCELLED"}).get_json()
    assert returning["parcel"]["status"] == "RETURNING"
    returned = manager.post(url, json={"to_status": "RETURNED"}).get_json()
    assert returned["parcel"]["status"] == "RETURNED"
    assert manager.post(url, json={"to_status": "RECEIVED"}).get_json()["error"]["code"] == "TERMINAL_STATUS"
    assert len(returned["history"]) == 4


def test_batch_check_in_reports_each_code(dispatcher: ApiClient) -> None:
    first = _new_parcel(dispatcher)
    second = _new_parcel(dispatcher)
    response = dispatcher.post(
        "/api/v1/parcels/receive",
        json={"tracking_codes": [first["tracking_code"], second["tracking_code"].lower(), first["tracking_code"], "SL0000-99999"]},
    ).get_json()
    assert response["received"] == [first["tracking_code"], second["tracking_code"]]
    messages = {e["tracking_code"]: e["message"] for e in response["errors"]}
    assert "double" in messages[first["tracking_code"]] and "introuvable" in messages["SL0000-99999"]


def _csv(*rows: str) -> io.BytesIO:
    header = "seller_name;agency_code;sector_name;category_code;recipient_name;recipient_phone;recipient_address;cod_amount_mad"
    return io.BytesIO(("\n".join([header, *rows]) + "\n").encode("utf-8"))


def test_csv_import_is_all_or_nothing(manager: ApiClient) -> None:
    before = manager.get("/api/v1/parcels?status=CREATED").get_json()["total"]
    bad = manager.post(
        "/api/v1/parcels/import",
        data={"file": (_csv("Atelier Lina;CAS-C;Maârif;MODE;Client A;+212 000 100200;Rue 1, Maârif;199,90",
                            "Inconnu;CAS-C;Nulle part;XXX;B;123;x;abc"), "lot.csv")},
        content_type="multipart/form-data",
    )
    assert bad.status_code == 422
    errors = bad.get_json()["error"]["details"]
    assert {e["field"] for e in errors} >= {"seller_name", "sector_name", "category_code", "recipient_phone", "cod_amount_mad"}
    assert all(e["line"] == 3 for e in errors)
    assert manager.get("/api/v1/parcels?status=CREATED").get_json()["total"] == before
    good = manager.post(
        "/api/v1/parcels/import",
        data={"file": (_csv("Atelier Lina;CAS-C;Maârif;MODE;Client A;+212 000 100200;Rue 1, Maârif;199,90",
                            "Nour Gadgets;CAS-C;Racine;HIGHTECH;Client B;+212 000 100201;Rue 2, Racine;1250"), "lot.csv")},
        content_type="multipart/form-data",
    )
    assert good.status_code == 201 and good.get_json()["created"] == 2
    assert manager.get("/api/v1/parcels?status=CREATED").get_json()["total"] == before + 2


def test_csv_import_rejects_other_agencies_and_wrong_files(manager: ApiClient) -> None:
    other = manager.post(
        "/api/v1/parcels/import",
        data={"file": (_csv("Atelier Lina;RAB;Agdal;MODE;Client A;+212 000 100200;Rue 1, Agdal;99"), "lot.csv")},
        content_type="multipart/form-data",
    )
    assert other.get_json()["error"]["details"][0]["message"] == "Agence hors de votre périmètre."
    wrong = manager.post("/api/v1/parcels/import", data={"file": (io.BytesIO(b"x"), "lot.xlsx")},
                         content_type="multipart/form-data")
    assert wrong.status_code == 415
    template = manager.get("/api/v1/parcels/import/template")
    assert template.status_code == 200 and "seller_name;agency_code" in template.get_data(as_text=True)
