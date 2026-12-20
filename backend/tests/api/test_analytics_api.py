"""Analytics on the seeded dataset (anchor 2026-12-19, planted patterns documented in seed.py)."""

import io

from openpyxl import load_workbook

from tests.conftest import ApiClient

PERIOD = "from=2026-11-20&to=2026-12-19"


def test_overview_is_consistent(admin: ApiClient) -> None:
    data = admin.get(f"/api/v1/analytics/overview?{PERIOD}").get_json()
    k = data["kpis"]
    assert k["delivered"] + k["returns"] + k["open"] == k["volume"]
    assert abs(k["delivery_rate"] + k["return_rate"] + k["open_rate"] - 1) < 1e-9
    assert data["previous_period"] == {"from": "2026-10-21", "to": "2026-11-19", "days": 30}
    finance = data["finance"]
    assert finance["profit_cents"] == finance["revenue_cents"] - finance["expenses_cents"]


def test_default_period_ends_at_the_last_data_day(admin: ApiClient) -> None:
    period = admin.get("/api/v1/analytics/overview").get_json()["period"]
    assert period["to"] <= "2026-12-19" and period["days"] == 30


def test_period_validation(admin: ApiClient) -> None:
    assert admin.get("/api/v1/analytics/overview?from=2026-12-10&to=2026-12-01").get_json()["error"]["code"] == "INVALID_PERIOD"
    assert admin.get("/api/v1/analytics/overview?from=2024-01-01&to=2026-12-01").get_json()["error"]["code"] == "PERIOD_TOO_LONG"


def test_timeseries_fills_every_day(admin: ApiClient) -> None:
    data = admin.get(f"/api/v1/analytics/timeseries?{PERIOD}").get_json()
    assert len(data["points"]) == 30
    monthly = admin.get("/api/v1/analytics/timeseries?from=2026-09-21&to=2026-12-19&granularity=month").get_json()
    assert [p["date"] for p in monthly["points"]] == ["2026-09", "2026-10", "2026-11", "2026-12"]


def test_performance_tables_use_thresholds(admin: ApiClient) -> None:
    rows = admin.get(f"/api/v1/analytics/performance?dimension=courier&{PERIOD}").get_json()["rows"]
    assert len(rows) == 20
    for row in rows:
        expected = "GREEN" if row["return_rate"] < 0.10 else "YELLOW" if row["return_rate"] <= 0.20 else "RED"
        assert row["return_rag"] == expected
    karim = next(r for r in rows if r["label"] == "Karim T.")
    assert karim["return_rag"] == "RED"


def test_seller_profitability(admin: ApiClient) -> None:
    rows = admin.get(f"/api/v1/analytics/performance?dimension=seller&{PERIOD}").get_json()["rows"]
    nour = next(r for r in rows if r["label"] == "Nour Gadgets")
    assert nour["return_rag"] == "RED"
    best = max(rows, key=lambda r: r["margin"])
    assert nour["margin"] < best["margin"]
    for row in rows:
        assert row["profit_cents"] == row["revenue_cents"] - row["cost_cents"]


def test_attribution_finds_the_planted_patterns(admin: ApiClient) -> None:
    couriers = {c["display_name"]: c["id"] for c in admin.get("/api/v1/reference").get_json()["couriers"]}
    karim = admin.get(f"/api/v1/analytics/return-attribution?courier_id={couriers['Karim T.']}&{PERIOD}").get_json()
    assert karim["verdict"]["code"] == "EXCESS_NOT_EXPLAINED" and karim["adjusted"]["srr"] > 1.4
    hamza = admin.get(f"/api/v1/analytics/return-attribution?courier_id={couriers['Hamza B.']}&{PERIOD}").get_json()
    assert hamza["verdict"]["code"] == "EXPLAINED_BY_MIX"
    assert {d["dimension"] for d in hamza["dimensions"]} == {"seller", "sector", "category"}
    assert "cause" in hamza["caveat"]


def test_attribution_scope(manager: ApiClient) -> None:
    assert manager.get("/api/v1/analytics/return-attribution?courier_id=5").status_code == 404  # Casablanca Est courier
    assert manager.get("/api/v1/analytics/return-attribution?courier_id=1").status_code == 200


def test_alerts(admin: ApiClient) -> None:
    alerts = admin.get(f"/api/v1/analytics/alerts?{PERIOD}").get_json()["alerts"]
    types = {a["type"] for a in alerts}
    assert {"CASH_GAP", "CLAIMS_OVERDUE", "SELLER_RETURNS"} <= types
    severities = [a["severity"] for a in alerts]
    assert severities == sorted(severities, key=lambda s: 0 if s == "critical" else 1)


def test_excel_export(manager: ApiClient) -> None:
    response = manager.get(f"/api/v1/exports/performance.xlsx?dimension=seller&{PERIOD}")
    assert response.status_code == 200 and "attachment" in response.headers["Content-Disposition"]
    workbook = load_workbook(io.BytesIO(response.data))
    sheet = workbook["Performance"]
    assert sheet["A5"].value == "Vendeur" and sheet["P5"].value == "Marge"
    assert "Définitions" in workbook.sheetnames


def test_pdf_report(dispatcher: ApiClient) -> None:
    response = dispatcher.get(f"/api/v1/exports/report.pdf?{PERIOD}")
    assert response.status_code == 200 and response.data.startswith(b"%PDF")
