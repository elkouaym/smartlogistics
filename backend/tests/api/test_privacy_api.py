"""Right to erasure: an administrator anonymises a recipient on all their parcels."""

from tests.conftest import ApiClient


def test_admin_anonymises_a_recipient_whatever_the_phone_format(admin: ApiClient) -> None:
    parcel = admin.get("/api/v1/parcels?page_size=1").get_json()["items"][0]
    phone = admin.get(f"/api/v1/parcels/{parcel['id']}").get_json()["parcel"]["recipient_phone"]
    compact = phone.replace(" ", "")
    response = admin.post("/api/v1/privacy/anonymize", json={"recipient_phone": compact})
    assert response.status_code == 200
    assert response.get_json()["anonymized"] >= 1
    detail = admin.get(f"/api/v1/parcels/{parcel['id']}").get_json()["parcel"]
    assert detail["recipient_name"] == "Destinataire anonymisé"
    assert detail["recipient_address"] == "Adresse supprimée"
    assert detail["recipient_phone"].startswith("ANON-")
    assert detail["anonymized_at"] is not None
    # A second request finds nothing left to anonymise.
    again = admin.post("/api/v1/privacy/anonymize", json={"recipient_phone": phone})
    assert again.get_json()["anonymized"] == 0


def test_invalid_phone_is_rejected(admin: ApiClient) -> None:
    response = admin.post("/api/v1/privacy/anonymize", json={"recipient_phone": "abc"})
    assert response.status_code == 422
