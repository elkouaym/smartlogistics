# Database

SQLite 3 in **STRICT** mode, versioned SQL migrations, foreign keys on, WAL journal. The full entity–relationship diagram is in [`docs/diagrams`](../docs/diagrams/README.md#entity-relationship-diagram).

| File | Content |
|---|---|
| [`migrations/0001_initial_schema.sql`](migrations/0001_initial_schema.sql) | 14 tables, `CHECK` constraints for every business rule the database can enforce, 17 indexes |
| [`migrations/0002_analytics_views.sql`](migrations/0002_analytics_views.sql) | `v_parcel_outcomes` (one row per parcel with its outcome) and `v_courier_daily` (7-day rolling sums with a window function) |
| [`queries.sql`](queries.sql) | Seven reference queries (rates per agency, courier ranking with `RANK()`, rolling return rate, cash gaps, status history, late claims, return reasons with `PARTITION BY`) — all run on the demo data |

Migrations are applied in order by `python -m smartlogistics.manage init-db` and recorded in `schema_migrations`; a migration never runs twice.

## Tables

| Table | Purpose | Notable constraints |
|---|---|---|
| `agencies`, `sectors` | Network: 5 agencies, 30 delivery districts | sector names unique per agency |
| `categories` | Product categories (beauty, high-tech, fashion…) | code is the primary key |
| `users` | Staff accounts, role `ADMIN` / `MANAGER` / `DISPATCHER` | an admin has no agency, the others must have one |
| `couriers`, `courier_sectors` | Couriers, vehicle, usual districts (priority 1 = main, 2 = backup) | vehicle in `BIKE`/`SCOOTER`/`CAR`/`VAN` |
| `sellers` | E-commerce merchants and their tariff (delivery fee, return fee) | fees ≥ 0, in centimes |
| `parcels` | One shipment, cash-on-delivery amount, recipient, current status | status list, 0–3 attempts, return reason required once a return is decided, delivered parcels have a delivery date |
| `parcel_status_history` | Every status change with who, when and why | append-only from the services |
| `delivery_runs`, `run_stops` | One run per courier and day, its parcels and the outcome of each stop | unique (courier, day); a closed run has expected and declared cash and `gap = declared − expected` |
| `claims` | Complaints with a 48-hour first-response deadline | status and type lists, a resolution once resolved or rejected |
| `expenses` | Agency costs by category | amount > 0 |
| `audit_log` | Sensitive actions (run closed, expense deleted, recipient anonymised) | the anonymisation entry stores a count, never the phone number |

## Conventions

- Money is stored as **integer centimes** (no floating-point rounding); the UI formats dirhams.
- Timestamps are local Moroccan time (`Africa/Casablanca`) as `YYYY-MM-DD HH:MM:SS` text — see [ADR 0003](../docs/architecture/decisions/0003-local-time.md).
- Lookup values are `CHECK` lists mirrored by Python enums in `backend/smartlogistics/domain`, and unit tests verify that both stay in sync.
- No personal data in logs; recipients can be anonymised (`POST /api/v1/privacy/anonymize`).

## Demo data

`python -m smartlogistics.manage init-db --reset --seed` generates 90 days of fictional activity in about two seconds: about 24,000 parcels, 1,500 runs, 30,000 stops, 250 claims and 200 expenses. Names are first name + initial, addresses follow Moroccan formats (résidence, lotissement, derb, boulevard), phone numbers use the unassigned `+212 000` range, and the generator is seeded for reproducibility. Three patterns are planted on purpose so the analytics have something to find (they are documented in [`docs/return-attribution.md`](../docs/return-attribution.md)).
