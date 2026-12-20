# API

REST API under `/api/v1`, JSON in and out, described in [`openapi.json`](openapi.json) (OpenAPI 3.1, 33 paths, 37 operations). The running server also exposes it at `GET /api/v1/openapi.json`. Regenerate the file with:

```bash
cd backend && python -m smartlogistics.manage openapi --output ../docs/api/openapi.json
```

## Conventions

| Topic | Rule |
|---|---|
| Authentication | `POST /auth/login` sets an `HttpOnly` session cookie (`sl_session`) and a readable `sl_csrf` cookie. |
| Writes | `POST`, `PUT`, `PATCH`, `DELETE` must send the `sl_csrf` value in the `X-CSRF-Token` header. |
| Scope | Managers and dispatchers only see their agency; `agency_id` is ignored for them. Dispatchers get no financial fields. |
| Periods | Analytics take `from` and `to` (`YYYY-MM-DD`, inclusive, at most 366 days). Default: the last 30 days of data. |
| Money | Integers in centimes (`cod_amount_cents: 108790` = 1 087,90 DH). |
| Errors | `{"error": {"code": "…", "message": "…", "details": …}}` with 401, 403, 404, 409 (state conflict), 415, 422 (validation) or 429 (too many sign-in attempts). |

## Examples

The examples use the demo data (`SL_DEMO_MODE=true`, password from `SL_SEED_DEMO_PASSWORD`, `Demo!2026` by default) and a server started with `python -m smartlogistics.manage run` (port 8000).

```bash
B=http://127.0.0.1:8000/api/v1

# Sign in and keep the cookies
curl -s -c jar.txt -H 'Content-Type: application/json' \
  -d '{"email":"manager.casa@smartlogistics.example","password":"Demo!2026"}' $B/auth/login
CSRF=$(awk '$6=="sl_csrf"{print $7}' jar.txt)

# Key figures of the agency for a period
curl -s -b jar.txt "$B/analytics/overview?from=2026-11-21&to=2026-12-20"

# Is Karim T.'s return rate explained by his districts and sellers?
curl -s -b jar.txt "$B/analytics/return-attribution?courier_id=1&from=2026-11-21&to=2026-12-20"

# Open a claim (a write: the CSRF header is required)
curl -s -b jar.txt -X POST -H "X-CSRF-Token: $CSRF" -H 'Content-Type: application/json' \
  -d '{"tracking_code":"SL2612-00001","type":"LATE","description":"Le vendeur signale un retard de livraison."}' \
  $B/claims

# Exports
curl -s -b jar.txt -o report.pdf "$B/exports/report.pdf?from=2026-11-21&to=2026-12-20"
curl -s -b jar.txt -o sellers.xlsx "$B/exports/performance.xlsx?dimension=seller"
```

Excerpts of the real answers on the demo data (Casablanca Centre, 21 Nov – 20 Dec 2026):

```json
{"kpis": {"volume": 2166, "delivered": 1665, "returns": 397, "open": 104,
          "delivery_rate": 0.7687, "return_rate": 0.1833, "delivery_rag": "GREEN", "return_rag": "YELLOW"}}
```

```json
{"courier_name": "Karim T.", "returns": 175,
 "adjusted": {"expected_returns": 94.0, "srr": 1.86},
 "verdict": {"code": "EXCESS_NOT_EXPLAINED", "title": "Excès non expliqué par le portefeuille"}}
```

A write without the CSRF header is refused:

```json
{"error": {"code": "CSRF_FAILED", "message": "Jeton de sécurité manquant ou invalide. Rechargez la page."}}
```

## Endpoints

| Area | Endpoints |
|---|---|
| Session | `POST /auth/login`, `POST /auth/demo` (demo mode only), `POST /auth/logout`, `GET /auth/me`, `GET /auth/session`, `GET /meta` |
| Reference | `GET /reference` (agencies, districts, couriers, sellers, labels, thresholds) |
| Parcels | `GET /parcels` (search, filters, sort, pages), `POST /parcels`, `GET /parcels/{id}`, `POST /parcels/{id}/transitions`, `POST /parcels/receive`, `POST /parcels/import` (CSV, all-or-nothing), `GET /parcels/import/template` |
| Runs | `GET /runs`, `GET /runs/planning`, `POST /runs`, `GET /runs/{id}`, `POST /runs/{id}/start`, `POST /runs/{id}/close`, `DELETE /runs/{id}/parcels/{parcel_id}` |
| Claims | `GET /claims`, `POST /claims`, `POST /claims/{id}/transitions` |
| Expenses | `GET /expenses`, `POST /expenses`, `DELETE /expenses/{id}` (managers and admins) |
| Analytics | `GET /analytics/overview`, `/timeseries`, `/performance`, `/return-attribution`, `/alerts` |
| Exports | `GET /exports/performance.xlsx`, `GET /exports/report.pdf` |
| Privacy | `POST /privacy/anonymize` (admins) |
| System | `GET /health`, `GET /openapi.json` |
