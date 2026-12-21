<p align="center"><img src="docs/brand/logo-horizontal-clair.png" alt="SmartLogistics" width="360"></p>

# SmartLogistics

**Delivery operations platform for cash-on-delivery couriers: parcels, daily runs, end-of-day cash checks, returns analysis and profitability — agency by agency.**

![SmartLogistics dashboard: key figures, daily outcomes, alerts](docs/screenshots/dashboard-1920.png)

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063?logo=pydantic&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-6-3178C6?logo=typescript&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-STRICT-003B57?logo=sqlite&logoColor=white)
![pandas](https://img.shields.io/badge/pandas%20%2B%20SciPy-statistics-150458?logo=pandas&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-E2E-2EAD33?logo=playwright&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow)

## Overview

SmartLogistics is a back-office web application for a delivery company that carries e-commerce parcels paid **cash on delivery** across several agencies. Dispatchers register and check parcels in, plan the day's runs by district, start them and record the outcome of every stop at the end of the day, including the cash each courier hands back. Managers follow delivery and return rates, claims and costs; the network director compares agencies and sellers and can ask the question that matters most in this business: **is a courier's high return rate down to the courier, or to the parcels he is given?**

The interface is in French (the working language of Moroccan logistics teams); code and documentation are in English. All data is fictional.

## Business Problem

In Morocco most online orders are paid at the door, and the customer can refuse the parcel at no cost. Moroccan business press reports return rates of 30–40 % for non-food e-commerce ([Challenge via Le360, Oct. 2026](https://fr.le360.ma/economie/e-commerce-marocain-pourquoi-le-paiement-a-la-livraison-resiste_GI6D4MDOZVBLZNGSR7A5Q67B3M/)) and refusal rates of 20–40 % for merchants ([Le Matin](https://lematin.ma/societe/e-commerce-le-maroc-peut-il-creer-son-propre-paypal/346218/amp)). For a carrier this means:

- every return costs the same handling as a delivery but earns only a small return fee, so return-heavy sellers quietly destroy the margin;
- cash collected by couriers must be reconciled every evening, parcel by parcel;
- managers blame couriers for return rates that often come from the districts and sellers they serve — and sometimes miss a real problem.

## Proposed Solution

One web application that follows each parcel from registration to delivery or return, enforces the operational rules (state machine, three attempts, vehicle capacity, mandatory end-of-day check), and turns the same data into indicators with explicit definitions and thresholds:

| Indicator | Green | Amber | Red |
|---|---|---|---|
| Delivery rate | > 75 % | 65 – 75 % | < 65 % |
| Return rate | < 10 % | 10 – 20 % | > 20 % |

Below 20 parcels no colour is given (sample too small). Formulas, denominators and edge cases are documented in [`docs/kpi.md`](docs/kpi.md).

## Key Features

| Area | What it does |
|---|---|
| Parcels | Registration, CSV import checked line by line (all or nothing), check-in by scanning tracking codes, search with filters and sorting, full status history, manual steps guarded by a state machine |
| Runs | Planning board by district with a suggested courier (district priority, then load / vehicle capacity), capacity check, start on the day, **end-of-day check of every parcel**, automatic return after the third failed attempt, **cash reconciliation** with gap alerts |
| Returns analysis | Courier effect versus parcel mix: observed returns compared with the returns expected for the same districts and sellers, standardised ratio with confidence interval and z-test, chi-square by seller, district and category, worded as **associations, not causes** |
| Dashboard | Waybill-style key figures with change versus the previous period, stacked daily outcomes, rates with thresholds, alerts (courier excess, cash gaps, late claims, stuck parcels, return-heavy sellers) |
| Performance | Same table for couriers, sellers, agencies and districts; seller profitability (revenue, allocated cost, result, margin) |
| Claims | 48-hour first-response commitment, overdue tracking, workflow open → in progress → resolved / rejected |
| Expenses | By agency and category, pro-rated to the analysed period, feeding cost per delivered parcel |
| Exports | Excel workbook (with a definitions sheet) and PDF report |
| Roles | Network director (all agencies, finance, privacy), agency manager (own agency, finance), dispatcher (own agency, no financial data) — enforced by the API |
| Quality of use | Light and dark themes, responsive from 390 px, keyboard navigation, table view for every chart, privacy policy, terms and legal notice |

## Screenshots

| | |
|---|---|
| ![Return analysis for one courier](docs/screenshots/return-analysis-1366.png) Return analysis: the excess persists within the same districts and sellers | ![End-of-day check](docs/screenshots/pointage-1366.png) End-of-day check with cash reconciliation |
| ![Run planning](docs/screenshots/planning-1366.png) Planning board by district | ![Seller profitability](docs/screenshots/sellers-1366.png) Seller profitability |
| ![Dark theme](docs/screenshots/dashboard-dark-1366.png) Dark theme | ![Parcels](docs/screenshots/parcels-1366.png) Parcel search |
| ![Tablet](docs/screenshots/dashboard-tablet-768.png) Tablet (768 px) | ![Phone](docs/screenshots/dashboard-mobile-390.png) Phone (390 px) |

## Live Demo

There is no public deployment yet. The application runs locally in a few commands (see [Getting Started](#getting-started)) or with Docker; the sign-in page offers three demo profiles that sign in with one click.

## Technology Stack

| Layer | Technology | Why |
|---|---|---|
| API | Python 3.13, Flask 3.1, Pydantic 2 | Small, explicit request handling; strict validation of every input |
| Business rules | Pure Python modules, pandas, NumPy, SciPy | Testable without HTTP or a database; statistics for the returns analysis |
| Database | SQLite (STRICT tables, WAL), SQL migrations, views and window functions | Zero-setup demo with real constraints; portable SQL |
| Security | PyJWT in HttpOnly cookie, CSRF token, scrypt, CSP | No token readable by scripts, no inline script |
| Frontend | React 19, TypeScript 6, esbuild, hand-written SVG charts and CSS design system | 99 KiB gzipped JS, no third-party request, accessible charts |
| Exports | openpyxl, ReportLab | Native Excel and PDF |
| Tests | pytest, Playwright (Chromium), node:test, mypy | Unit, API, end-to-end and accessibility checks |
| Delivery | Docker (multi-stage, non-root, health check), docker compose, GitHub Actions | One image with API and interface |

## System Architecture

```mermaid
flowchart LR
  browser["Browser<br/>React + TypeScript"] -- "JSON, cookie session + CSRF" --> api
  subgraph server["Flask application"]
    api["api/<br/>routes + Pydantic validation"] --> services["services/<br/>use cases, transactions, agency scope"]
    services --> domain["domain/<br/>state machine, KPI, costs,<br/>return attribution"]
    services --> repos["repositories/<br/>parameterised SQL"]
    services --> exports["exports/<br/>Excel, PDF"]
  end
  repos --> db[("SQLite")]
```

Layers, request flow, security measures and the seven architecture decision records are in [`docs/architecture`](docs/architecture/README.md).

## UML Diagrams

Ten diagrams, written in Mermaid and exported to SVG, in [`docs/diagrams`](docs/diagrams/README.md): use cases, domain classes, parcel state machine, closing-a-run sequence, sign-in and CSRF sequence, daily activity, components, deployment, entity–relationship and analytics data flow.

```mermaid
stateDiagram-v2
  direction LR
  [*] --> CREATED : registered / imported
  CREATED --> RECEIVED : check-in at agency (manual)
  CREATED --> CANCELLED : cancelled before pickup (manual)
  RECEIVED --> ASSIGNED : added to a run
  RECEIVED --> RETURNING : seller cancels, damaged (manual)
  ASSIGNED --> RECEIVED : removed from a planned run
  ASSIGNED --> FAILED_ATTEMPT : removed from a planned run (attempts > 0)
  ASSIGNED --> OUT_FOR_DELIVERY : run started (attempts + 1)
  OUT_FOR_DELIVERY --> DELIVERED : pointage = delivered
  OUT_FOR_DELIVERY --> FAILED_ATTEMPT : pointage = failed
  OUT_FOR_DELIVERY --> RETURNING : pointage = refused
  FAILED_ATTEMPT --> ASSIGNED : re-planned (attempts < 3)
  FAILED_ATTEMPT --> RETURNING : 3rd failure (automatic) or manual decision
  RETURNING --> RETURNED : handed back to seller (manual)
  DELIVERED --> [*]
  RETURNED --> [*]
  CANCELLED --> [*]
```

## Database Schema

14 STRICT business tables plus a STRICT migration ledger, 17 indexes, 2 analytics views; money in integer centimes, local Moroccan time. Table-by-table description and seven reference queries (window functions, `RANK()`, `PARTITION BY`) in [`database/`](database/README.md).

```mermaid
erDiagram
  AGENCIES ||--o{ SECTORS : has
  AGENCIES ||--o{ COURIERS : employs
  COURIERS }o--o{ SECTORS : "courier_sectors"
  SELLERS ||--o{ PARCELS : ships
  SECTORS ||--o{ PARCELS : "delivered in"
  PARCELS ||--o{ PARCEL_STATUS_HISTORY : records
  DELIVERY_RUNS ||--o{ RUN_STOPS : contains
  PARCELS ||--o{ RUN_STOPS : "attempted in"
  COURIERS ||--o{ DELIVERY_RUNS : drives
  PARCELS ||--o{ CLAIMS : "subject of"
  AGENCIES ||--o{ EXPENSES : incurs
```

## Project Structure

```text
smartlogistics/
├── backend/
│   ├── smartlogistics/        # Flask app: api/, services/, domain/, repositories/, exports/
│   │   ├── seed.py            # reproducible demo data (90 days, ~24,000 parcels)
│   │   └── manage.py          # init-db, run, openapi
│   └── tests/                 # unit/ and api/ (pytest)
├── frontend/
│   └── src/                   # app/ (router, auth, data), components/, pages/, lib/, styles/
├── database/                  # migrations/, queries.sql, README
├── docs/                      # analysis/, architecture/ (+ ADRs), api/, diagrams/, screenshots/, kpi.md, …
├── e2e/                       # Playwright journeys and accessibility audit
├── scripts/                   # screenshots, performance, coverage, diagrams, Docker entrypoint
├── .github/workflows/ci.yml
├── Dockerfile · docker-compose.yml · .env.example
└── README.md · CONTRIBUTING.md · CHANGELOG.md · SECURITY.md · LICENSE
```

## Getting Started

### Prerequisites

- Python 3.13
- Node.js 22 and npm
- Optional: Docker with Compose; Chromium for the end-to-end tests (`python -m playwright install chromium`)

### Quick start (one command)

```bash
bash scripts/setup.sh && bash scripts/run.sh      # Windows PowerShell: scripts\setup.ps1 then scripts\run.ps1
```

The scripts create the virtual environment, install the Python and npm dependencies (including three.js for the sign-in illustration), build the interface and load the demo data. The manual steps below do the same thing.

### Installation

```bash
git clone https://github.com/elkouaym/smartlogistics.git
cd smartlogistics

python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r backend/requirements-dev.txt

cd frontend && npm install && npm run build && cd ..   # builds frontend/dist

cp .env.example .env                                    # optional: defaults suit local use
cd backend
python -m smartlogistics.manage init-db --reset --seed  # schema + demo data (~2 s)
python -m smartlogistics.manage run                     # http://127.0.0.1:8000
```

Open http://127.0.0.1:8000 and choose a demo profile. For frontend work, `npm run dev` in `frontend/` rebuilds on every change.

### Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `SL_ENV` | `development` | `production` enables secure cookies, disables demo mode and auto-migration by default, and requires a secret |
| `SL_SECRET_KEY` | random per process in development | Signing key for sessions; at least 32 characters in production |
| `SL_DATABASE_PATH` | `var/smartlogistics.db` | SQLite file (relative paths start at the repository root) |
| `SL_COOKIE_SECURE` | `true` in production | Adds the `Secure` flag; keep `true` behind HTTPS |
| `SL_ACCESS_TOKEN_TTL_MINUTES` | `480` | Session lifetime |
| `SL_DEMO_MODE` | `true` in development | One-click demo profiles on the sign-in page |
| `SL_SEED_DEMO_PASSWORD` | `Demo!2026` | Password of the generated demo accounts (demo data only) |
| `SL_AUTO_MIGRATE` | `true` in development | Apply migrations when the app starts (single process) |

### Running with Docker

```bash
echo "SL_SECRET_KEY=$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" > .env
docker compose up --build        # http://localhost:8000
```

The image builds the interface with Node, runs the API with gunicorn as a non-root user, applies migrations at start-up and loads the demo data into an empty volume. Set `SL_DEMO_MODE=false` and `SL_SEED_DEMO=false` for real use, and `SL_COOKIE_SECURE=true` behind HTTPS.

## API Documentation

37 operations on 33 paths under `/api/v1`, described in [`docs/api/openapi.json`](docs/api/openapi.json) (OpenAPI 3.1) and served at `/api/v1/openapi.json`. Conventions and examples are in [`docs/api`](docs/api/README.md).

```bash
B=http://127.0.0.1:8000/api/v1
curl -s -c jar.txt -H 'Content-Type: application/json' \
  -d '{"email":"manager.casa@smartlogistics.example","password":"Demo!2026"}' $B/auth/login
curl -s -b jar.txt "$B/analytics/return-attribution?courier_id=1&from=2026-11-21&to=2026-12-20"
```

```json
{"courier_name": "Karim T.", "returns": 175,
 "adjusted": {"expected_returns": 94.0, "srr": 1.86},
 "verdict": {"code": "EXCESS_NOT_EXPLAINED", "title": "Excès non expliqué par le portefeuille"}}
```

## Running Tests

```bash
cd backend && python -m pytest && python -m mypy                  # unit + API tests, static types
python scripts/line_coverage.py                                   # tests with line coverage
cd frontend && npm run typecheck && npm test                      # frontend types and unit tests
python -m playwright install chromium && cd e2e && python -m pytest   # end-to-end + accessibility
```

Results on 20 December 2026:

| Suite | Result |
|---|---|
| Backend unit and API tests (pytest) | 120 passed |
| Backend line coverage (`scripts/line_coverage.py`, Python `sys.monitoring`) | 93.8 % of 3,974 executable lines |
| Static types (mypy, strict options) | no issues in 52 files |
| Frontend unit tests (node:test) | 7 passed |
| End-to-end journeys (Playwright, Chromium) | 14 passed — sign-in, every page, phone and tablet layouts, role restrictions, parcel history, plan → start → close a run, missing check refused, returns analysis, claim workflow, dark theme, skip link, exports |
| Accessibility audit (in-browser, light and dark) | 3 passed — text contrast, accessible names, one `h1`, language, unique ids on 10 pages |

Every end-to-end test fails on a console error or a failed request; the layout tests also fail on horizontal scrolling.

## Performance

Measured on the demo data (about 24,000 parcels) on a 2-core development machine, server and browser on the same host, no network throttling. These are local measurements, not Lighthouse scores (Lighthouse was not available in the build environment).

| API call (median of 7) | Time |
|---|---|
| Dashboard key figures | 17 ms |
| Daily series | 11 ms |
| Seller performance with profitability | 22 ms |
| Return attribution for one courier | 83 ms |
| Alerts | 75 ms |
| Parcel search (page of 25) | 23 ms |
| Excel export | 51 ms |
| PDF report | 90 ms |

| Page (median of 5, `scripts/measure_performance.py`) | LCP | CLS |
|---|---|---|
| Dashboard | 116 ms | 0.064 |
| Parcels | 96 ms | 0.090 |
| Return analysis | 152 ms | 0.040 |

Bundle: 99 KiB of JavaScript and 6 KiB of CSS after gzip for the application; three font files of about 26 KiB each, served from the same origin. The animated 3D illustration on the sign-in page is a separate lazy chunk (about 276 KiB gzip, three.js included) plus roughly 1.3 MB of models and textures, loaded only on screens 900 px wide or more, never on phones, and not by the application itself.

## Technical Decisions

| Decision | Reason |
|---|---|
| Flask instead of the planned Spring Boot ([ADR 0001](docs/architecture/decisions/0001-python-flask-stack.md)) | Package registries were unreachable in the build environment; everything delivered had to be executed and tested. The layers map one-to-one to a Spring project. |
| KPIs by intake cohort ([ADR 0004](docs/architecture/decisions/0004-cohort-kpi.md)) | A parcel counts once, in the period it was received; delivered + returns + open = 100 %. |
| Indirect standardisation for returns ([ADR 0005](docs/architecture/decisions/0005-return-attribution.md)) | Compares a courier with other couriers on the same districts and sellers instead of the fleet average. |
| Cookie session + CSRF ([ADR 0006](docs/architecture/decisions/0006-cookie-session.md)) | No session readable by scripts. |
| Local Moroccan time ([ADR 0003](docs/architecture/decisions/0003-local-time.md)) | Business questions are about local days. |
| No UI kit or chart library ([ADR 0007](docs/architecture/decisions/0007-frontend-without-framework-kit.md)) | A distinct, accessible interface with no third-party requests and a small bundle. |

## Challenges and Solutions

| Challenge | Solution |
|---|---|
| The first version of the returns analysis flagged a courier whose districts were simply difficult, and reported significant results on tiny reference groups. | Reference rates now fall back from district × seller to district, seller and agency when a group has fewer than 30 parcels, broader levels use only the parcels not yet matched, and the test variance includes the uncertainty of the reference. The planted patterns are now recovered: one courier with a real excess (ratio 1.86), one explained by his portfolio (about 0.9). A later review found two wording problems — an easy portfolio could hide an excess behind a normal raw rate, and "explained by the portfolio" was shown even when the mix explained little — so the adjusted test now runs first and a `TO_CONFIRM` verdict covers unexplained but not yet significant gaps. |
| Rolling 7-day alerts turned six couriers red. | A courier alert now requires the **lower bound** of the Wilson 95 % interval to exceed the red threshold, so small samples no longer trigger alerts. |
| "Delivery rate for a month" is ambiguous and recent days look bad. | Cohort definition by intake date, documented edge cases, an "open" share shown everywhere, unsettled days greyed out in charts. |
| An SQL query failed with an ambiguous column only on the seller dimension. | Found by exercising every endpoint on the demo data; all revenue expressions are now built with an explicit table alias. |
| Building without package registries. | Used only what was installed, wrote the router, charts and design system by hand, measured coverage with Python's `sys.monitoring` instead of a plugin. |

## Limitations

- No public deployment; the Docker image and the GitHub Actions workflow were written but could not be run in the build environment (no Docker daemon, repository not yet pushed). The CI runs them on the first push.
- The frontend type check in the build environment used reduced React type declarations; the full check with `@types/react` runs in CI.
- SQLite allows one writer at a time and the sign-in throttle lives in each process' memory: suitable for one agency network, not for a national carrier.
- No maps: district boundaries would require external geographic data.
- No multi-factor authentication, password reset or user management screen; accounts come from the seed.
- Interface in French only. All data is generated and fictional.

## Future Improvements

- Port the API to Spring Boot and PostgreSQL to compare the two implementations of the same domain.
- District map of return rates with OpenStreetMap boundaries.
- Courier mobile view with proof of delivery and offline sync.
- Order confirmation (call or SMS) before dispatch, a common way to reduce refusals, with a before/after comparison of return rates.
- Built-in district rotation experiment to move from association to cause in the returns analysis.
- User management, password reset and audit log screen.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security issues: [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). Fira Sans is distributed under the SIL Open Font License 1.1.

## Project ownership and AI assistance

**Mohamed Elkouay** defined the project (scope, domain rules, the returns-analysis question, the roadmap and quality bar), directs it, reviews it and is responsible for maintaining it.

The implementation was AI-assisted: Claude (Anthropic) was used as a coding assistant for the analysis, design, code, tests and documentation, working from the author's specification. Every feature described here was executed and tested, and the measurements above come from real runs. The first commits were made in that assistant session; later work is committed under the author's name with an `Assisted-by: Claude` trailer where the assistant helped.

## Author

**Mohamed Elkouay**
Software Engineering Student | EMSI
GitHub: https://github.com/elkouaym
