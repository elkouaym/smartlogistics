# Architecture

SmartLogistics is a single deployable web application: a Flask JSON API that also serves the compiled React single-page app, backed by one SQLite database. The code is organised in layers so that the business rules can be tested without HTTP or a database.

```mermaid
flowchart LR
  browser["Browser<br/>React 19 + TypeScript"] -- "JSON over HTTPS<br/>cookie session + CSRF header" --> api
  subgraph server["Flask application (Python 3.13)"]
    api["api/<br/>routes, validation (Pydantic)"] --> services["services/<br/>use cases, transactions, RBAC scope"]
    services --> domain["domain/<br/>state machine, KPI, profitability,<br/>return attribution (pure functions)"]
    services --> repos["repositories/<br/>parameterised SQL"]
    services --> exports["exports/<br/>Excel (openpyxl), PDF (ReportLab)"]
    web["web.py<br/>SPA files + security headers"]
  end
  repos --> db[("SQLite<br/>STRICT tables, WAL")]
  browser -- "GET /, /assets/*" --> web
```

## Layers and rules

| Layer | Folder | May import | Responsibility |
|---|---|---|---|
| Domain | `backend/smartlogistics/domain` | standard library, numpy/pandas/scipy | Parcel state machine, KPI thresholds and Wilson intervals, cost allocation, return attribution. No I/O. |
| Repositories | `backend/smartlogistics/repositories` | `db` | SQL only, always parameterised; sort columns come from a whitelist. |
| Services | `backend/smartlogistics/services` | domain, repositories | One function per use case; opens the transaction, applies the agency scope of the signed-in user, writes the audit log. |
| API | `backend/smartlogistics/api` | services, `schemas` | Parses and validates input with Pydantic, maps errors to JSON (`{"error": {"code", "message", "details"}}`). |
| Frontend | `frontend/src` | — | Pages, shared components, typed API client; no business rule is trusted on the client side. |

## A request, end to end: closing a run

1. The dispatcher submits the end-of-day check. The browser sends `POST /api/v1/runs/{id}/close` with the session cookie and the `X-CSRF-Token` header.
2. `auth.py` decodes the JWT from the HttpOnly cookie, loads the user and compares the CSRF header with the CSRF cookie.
3. `run_routes.close_run` validates the body with `RunCloseIn` (every stop has an outcome; a failure has a reason).
4. `run_service.close` opens an `IMMEDIATE` transaction, checks that the run is in progress and that every parcel is checked exactly once, applies each outcome through the state machine (third failure → automatic return), computes the expected cash and the gap, and writes history and audit rows.
5. The response carries the updated run and a summary; the page shows it without reloading.

The sequence diagram is in [`docs/diagrams`](../diagrams/README.md) ("Sequence — closing a run").

## Security

- Session: JWT (HS256, 8 h) in an `HttpOnly`, `SameSite=Strict` cookie, `Secure` in production; CSRF double-submit token on every write.
- Passwords: scrypt (n = 2¹⁴, r = 8, p = 1) with a per-user salt; constant-time comparison; same answer for unknown e-mail and wrong password; 5 failed attempts per 15 minutes per e-mail and address.
- Authorisation: three roles. Managers and dispatchers only see their agency (enforced in services, not in the UI); dispatchers never receive financial fields.
- Headers: strict Content-Security-Policy (`default-src 'self'`, no inline script), `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, HSTS when served over HTTPS.
- Privacy: data minimisation (three recipient fields), anonymisation endpoint, no phone numbers in logs.

## Decisions

| # | Decision |
|---|---|
| [0001](decisions/0001-python-flask-stack.md) | Python + Flask instead of the planned Spring Boot |
| [0002](decisions/0002-sqlite-strict.md) | SQLite in STRICT mode with plain SQL migrations |
| [0003](decisions/0003-local-time.md) | Store local Moroccan time, not UTC |
| [0004](decisions/0004-cohort-kpi.md) | KPIs by intake cohort, open parcels kept in the denominator |
| [0005](decisions/0005-return-attribution.md) | Indirect standardisation to separate courier effect and parcel mix |
| [0006](decisions/0006-cookie-session.md) | Cookie session with CSRF token rather than a token in `localStorage` |
| [0007](decisions/0007-frontend-without-framework-kit.md) | React with esbuild and a hand-written design system |
