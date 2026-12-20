-- SmartLogistics — initial schema (SQLite 3.37+, STRICT tables).
-- Money is stored in centimes (INTEGER) to avoid floating-point rounding.
-- Timestamps are naive local time 'YYYY-MM-DD HH:MM:SS' (Africa/Casablanca, see ADR 0003).

CREATE TABLE agencies (
  id          INTEGER PRIMARY KEY,
  code        TEXT    NOT NULL UNIQUE CHECK (length(code) BETWEEN 2 AND 10),
  name        TEXT    NOT NULL,
  city        TEXT    NOT NULL,
  created_at  TEXT    NOT NULL
) STRICT;

CREATE TABLE sectors (
  id         INTEGER PRIMARY KEY,
  agency_id  INTEGER NOT NULL REFERENCES agencies(id),
  name       TEXT    NOT NULL,
  UNIQUE (agency_id, name)
) STRICT;
CREATE INDEX ix_sectors_agency ON sectors(agency_id);

CREATE TABLE categories (
  code   TEXT PRIMARY KEY,
  label  TEXT NOT NULL
) STRICT;

CREATE TABLE users (
  id             INTEGER PRIMARY KEY,
  email          TEXT    NOT NULL UNIQUE COLLATE NOCASE,
  full_name      TEXT    NOT NULL,
  role           TEXT    NOT NULL CHECK (role IN ('ADMIN', 'MANAGER', 'DISPATCHER')),
  agency_id      INTEGER REFERENCES agencies(id),
  password_hash  TEXT    NOT NULL,
  is_active      INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  created_at     TEXT    NOT NULL,
  last_login_at  TEXT,
  -- An administrator sees the whole network; every other role belongs to one agency.
  CHECK ((role = 'ADMIN' AND agency_id IS NULL) OR (role <> 'ADMIN' AND agency_id IS NOT NULL))
) STRICT;

CREATE TABLE couriers (
  id            INTEGER PRIMARY KEY,
  agency_id     INTEGER NOT NULL REFERENCES agencies(id),
  display_name  TEXT    NOT NULL,
  vehicle       TEXT    NOT NULL CHECK (vehicle IN ('BIKE', 'SCOOTER', 'CAR', 'VAN')),
  is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  hired_on      TEXT    NOT NULL
) STRICT;
CREATE INDEX ix_couriers_agency ON couriers(agency_id);

-- Sector coverage. priority 1 = primary courier of the sector, 2 = backup.
CREATE TABLE courier_sectors (
  courier_id  INTEGER NOT NULL REFERENCES couriers(id) ON DELETE CASCADE,
  sector_id   INTEGER NOT NULL REFERENCES sectors(id),
  priority    INTEGER NOT NULL DEFAULT 1 CHECK (priority IN (1, 2)),
  PRIMARY KEY (courier_id, sector_id)
) WITHOUT ROWID, STRICT;
CREATE INDEX ix_courier_sectors_sector ON courier_sectors(sector_id);

CREATE TABLE sellers (
  id                  INTEGER PRIMARY KEY,
  name                TEXT    NOT NULL UNIQUE,
  city                TEXT    NOT NULL,
  main_category       TEXT    NOT NULL REFERENCES categories(code),
  delivery_fee_cents  INTEGER NOT NULL CHECK (delivery_fee_cents > 0),
  return_fee_cents    INTEGER NOT NULL CHECK (return_fee_cents >= 0),
  is_active           INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  created_at          TEXT    NOT NULL
) STRICT;

-- One delivery run (tournée) per courier and per day.
CREATE TABLE delivery_runs (
  id                   INTEGER PRIMARY KEY,
  agency_id            INTEGER NOT NULL REFERENCES agencies(id),
  courier_id           INTEGER NOT NULL REFERENCES couriers(id),
  run_date             TEXT    NOT NULL,
  status               TEXT    NOT NULL CHECK (status IN ('PLANNED', 'IN_PROGRESS', 'CLOSED')),
  created_by           INTEGER REFERENCES users(id),
  created_at           TEXT    NOT NULL,
  started_at           TEXT,
  closed_at            TEXT,
  closed_by            INTEGER REFERENCES users(id),
  expected_cash_cents  INTEGER CHECK (expected_cash_cents >= 0),
  declared_cash_cents  INTEGER CHECK (declared_cash_cents >= 0),
  cash_gap_cents       INTEGER,
  UNIQUE (courier_id, run_date),
  CHECK (status <> 'IN_PROGRESS' OR started_at IS NOT NULL),
  CHECK (status <> 'CLOSED' OR (closed_at IS NOT NULL
                                AND expected_cash_cents IS NOT NULL
                                AND declared_cash_cents IS NOT NULL
                                AND cash_gap_cents = declared_cash_cents - expected_cash_cents))
) STRICT;
CREATE INDEX ix_runs_agency_date ON delivery_runs(agency_id, run_date);

CREATE TABLE parcels (
  id                  INTEGER PRIMARY KEY,
  tracking_code       TEXT    NOT NULL UNIQUE,
  seller_id           INTEGER NOT NULL REFERENCES sellers(id),
  agency_id           INTEGER NOT NULL REFERENCES agencies(id),
  sector_id           INTEGER NOT NULL REFERENCES sectors(id),
  category_code       TEXT    NOT NULL REFERENCES categories(code),
  courier_id          INTEGER REFERENCES couriers(id),   -- last courier who handled the parcel
  current_run_id      INTEGER REFERENCES delivery_runs(id),
  recipient_name      TEXT    NOT NULL,
  recipient_phone     TEXT    NOT NULL,
  recipient_address   TEXT    NOT NULL,
  cod_amount_cents    INTEGER NOT NULL CHECK (cod_amount_cents >= 0),
  delivery_fee_cents  INTEGER NOT NULL CHECK (delivery_fee_cents >= 0),
  return_fee_cents    INTEGER NOT NULL CHECK (return_fee_cents >= 0),
  status              TEXT    NOT NULL CHECK (status IN ('CREATED', 'RECEIVED', 'ASSIGNED', 'OUT_FOR_DELIVERY',
                                                         'FAILED_ATTEMPT', 'DELIVERED', 'RETURNING', 'RETURNED',
                                                         'CANCELLED')),
  attempts            INTEGER NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
  return_reason       TEXT    CHECK (return_reason IN ('REFUSED', 'UNREACHABLE', 'WRONG_ADDRESS',
                                                       'SELLER_CANCELLED', 'DAMAGED', 'OTHER')),
  created_at          TEXT    NOT NULL,
  received_at         TEXT,
  delivered_at        TEXT,
  return_decided_at   TEXT,
  returned_at         TEXT,
  updated_at          TEXT    NOT NULL,
  anonymized_at       TEXT,
  CHECK (status = 'CREATED' OR status = 'CANCELLED' OR received_at IS NOT NULL),
  CHECK (status <> 'DELIVERED' OR delivered_at IS NOT NULL),
  CHECK (status NOT IN ('RETURNING', 'RETURNED') OR (return_reason IS NOT NULL AND return_decided_at IS NOT NULL)),
  CHECK (status <> 'RETURNED' OR returned_at IS NOT NULL)
) STRICT;
CREATE INDEX ix_parcels_status ON parcels(status);
CREATE INDEX ix_parcels_agency_received ON parcels(agency_id, received_at);
CREATE INDEX ix_parcels_courier_received ON parcels(courier_id, received_at);
CREATE INDEX ix_parcels_seller_received ON parcels(seller_id, received_at);
CREATE INDEX ix_parcels_sector ON parcels(sector_id);
CREATE INDEX ix_parcels_recipient_phone ON parcels(recipient_phone);

CREATE TABLE parcel_status_history (
  id           INTEGER PRIMARY KEY,
  parcel_id    INTEGER NOT NULL REFERENCES parcels(id) ON DELETE CASCADE,
  from_status  TEXT,
  to_status    TEXT    NOT NULL,
  reason       TEXT,
  note         TEXT,
  changed_by   INTEGER REFERENCES users(id),
  changed_at   TEXT    NOT NULL
) STRICT;
CREATE INDEX ix_history_parcel ON parcel_status_history(parcel_id, changed_at);

-- One row per delivery attempt: the parcel's place on a run and the end-of-day check (pointage).
CREATE TABLE run_stops (
  run_id          INTEGER NOT NULL REFERENCES delivery_runs(id) ON DELETE CASCADE,
  parcel_id       INTEGER NOT NULL REFERENCES parcels(id),
  attempt_no      INTEGER NOT NULL CHECK (attempt_no BETWEEN 1 AND 3),
  outcome         TEXT    CHECK (outcome IN ('DELIVERED', 'FAILED', 'REFUSED')),
  failure_reason  TEXT    CHECK (failure_reason IN ('UNREACHABLE', 'POSTPONED', 'ABSENT', 'WRONG_ADDRESS')),
  pointed_at      TEXT,
  PRIMARY KEY (run_id, parcel_id),
  CHECK (outcome IS NOT 'FAILED' OR failure_reason IS NOT NULL),
  CHECK ((outcome IS NULL) = (pointed_at IS NULL))
) WITHOUT ROWID, STRICT;
CREATE INDEX ix_stops_parcel ON run_stops(parcel_id);

CREATE TABLE claims (
  id                 INTEGER PRIMARY KEY,
  parcel_id          INTEGER NOT NULL REFERENCES parcels(id),
  type               TEXT    NOT NULL CHECK (type IN ('DAMAGED', 'LATE', 'COD_DISPUTE', 'COURIER_BEHAVIOR', 'LOST')),
  status             TEXT    NOT NULL CHECK (status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED', 'REJECTED')),
  description        TEXT    NOT NULL,
  resolution         TEXT,
  opened_at          TEXT    NOT NULL,
  response_due_at    TEXT    NOT NULL,
  first_response_at  TEXT,
  closed_at          TEXT,
  created_by         INTEGER REFERENCES users(id),
  CHECK (status = 'OPEN' OR first_response_at IS NOT NULL),
  CHECK (status NOT IN ('RESOLVED', 'REJECTED') OR (closed_at IS NOT NULL AND resolution IS NOT NULL))
) STRICT;
CREATE INDEX ix_claims_status_due ON claims(status, response_due_at);
CREATE INDEX ix_claims_parcel ON claims(parcel_id);

CREATE TABLE expenses (
  id            INTEGER PRIMARY KEY,
  agency_id     INTEGER NOT NULL REFERENCES agencies(id),
  category      TEXT    NOT NULL CHECK (category IN ('SALARIES', 'RENT', 'FUEL', 'MAINTENANCE', 'PACKAGING', 'OTHER')),
  amount_cents  INTEGER NOT NULL CHECK (amount_cents > 0),
  spent_on      TEXT    NOT NULL,
  description   TEXT    NOT NULL,
  created_by    INTEGER REFERENCES users(id),
  created_at    TEXT    NOT NULL
) STRICT;
CREATE INDEX ix_expenses_agency_date ON expenses(agency_id, spent_on);

CREATE TABLE audit_log (
  id         INTEGER PRIMARY KEY,
  user_id    INTEGER REFERENCES users(id),
  action     TEXT    NOT NULL,
  entity     TEXT    NOT NULL,
  entity_id  INTEGER,
  details    TEXT,
  at         TEXT    NOT NULL
) STRICT;
CREATE INDEX ix_audit_entity ON audit_log(entity, entity_id);
CREATE INDEX ix_audit_at ON audit_log(at);
