"""Schema integrity: migrations, constraints, persistence and deterministic seeding."""

import sqlite3
from datetime import date
from pathlib import Path

import pytest

from smartlogistics import db
from smartlogistics.config import Config
from smartlogistics.seed import seed_database

MIGRATIONS = Config().migrations_dir


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    connection = db.connect(str(tmp_path / "unit.db"))
    db.migrate(connection, MIGRATIONS)
    return connection


def test_migrations_are_idempotent(conn: sqlite3.Connection) -> None:
    assert db.migrate(conn, MIGRATIONS) == []
    versions = [r[0] for r in conn.execute("SELECT version FROM schema_migrations ORDER BY version")]
    assert versions == ["0001_initial_schema", "0002_analytics_views"]


def test_foreign_keys_are_enforced(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO sectors (agency_id, name) VALUES (999, 'Nowhere')")


def test_check_constraints_protect_the_lifecycle(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO agencies (id, code, name, city, created_at) VALUES (1, 'CAS', 'Casa', 'Casablanca', '2026-01-01 08:00:00')")
    conn.execute("INSERT INTO sectors (id, agency_id, name) VALUES (1, 1, 'Maârif')")
    conn.execute("INSERT INTO categories (code, label) VALUES ('MODE', 'Mode')")
    conn.execute("""INSERT INTO sellers (id, name, city, main_category, delivery_fee_cents, return_fee_cents, created_at)
                    VALUES (1, 'S', 'Casablanca', 'MODE', 3000, 1200, '2026-01-01 08:00:00')""")
    insert = """INSERT INTO parcels (tracking_code, seller_id, agency_id, sector_id, category_code, recipient_name,
                recipient_phone, recipient_address, cod_amount_cents, delivery_fee_cents, return_fee_cents, status, attempts,
                created_at, updated_at, received_at, delivered_at)
                VALUES (?, 1, 1, 1, 'MODE', 'A', '+212 000 1', 'Rue', 100, 3000, 1200, ?, ?, '2026-01-01 08:00:00',
                        '2026-01-01 08:00:00', ?, ?)"""
    conn.execute(insert, ("OK-1", "CREATED", 0, None, None))
    for code, status, attempts, received, delivered in [
        ("BAD-1", "DELIVERED", 1, "2026-01-01 09:00:00", None),  # delivered without delivered_at
        ("BAD-2", "RECEIVED", 0, None, None),  # received without received_at
        ("BAD-3", "OUT_FOR_DELIVERY", 4, "2026-01-01 09:00:00", None),  # more than 3 attempts
        ("BAD-4", "LOST", 0, None, None),  # unknown status
    ]:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(insert, (code, status, attempts, received, delivered))


def test_data_survives_a_restart(tmp_path: Path) -> None:
    path = str(tmp_path / "persist.db")
    first = db.connect(path)
    db.migrate(first, MIGRATIONS)
    with db.transaction(first):
        first.execute("INSERT INTO categories (code, label) VALUES ('X', 'Persisted')")
    first.close()
    second = db.connect(path)
    assert second.execute("SELECT label FROM categories WHERE code = 'X'").fetchone()[0] == "Persisted"


def test_transaction_rolls_back_on_error(conn: sqlite3.Connection) -> None:
    with pytest.raises(RuntimeError), db.transaction(conn):
        conn.execute("INSERT INTO categories (code, label) VALUES ('Y', 'Rolled back')")
        raise RuntimeError("boom")
    assert conn.execute("SELECT COUNT(*) FROM categories WHERE code = 'Y'").fetchone()[0] == 0


def test_seed_is_deterministic_and_consistent(tmp_path: Path) -> None:
    def build(name: str) -> sqlite3.Connection:
        connection = db.connect(str(tmp_path / name))
        db.migrate(connection, MIGRATIONS)
        seed_database(connection, anchor=date(2026, 12, 19), password="Seed-Password-1")
        return connection

    a, b = build("a.db"), build("b.db")
    query = "SELECT status, COUNT(*), SUM(cod_amount_cents) FROM parcels GROUP BY status ORDER BY status"
    assert a.execute(query).fetchall() == b.execute(query).fetchall()
    # every closed run reconciles: gap = declared − expected, expected = COD of delivered stops
    mismatches = a.execute("""
        SELECT COUNT(*) FROM delivery_runs r
        WHERE r.status = 'CLOSED' AND r.expected_cash_cents <> (
          SELECT COALESCE(SUM(p.cod_amount_cents), 0) FROM run_stops s JOIN parcels p ON p.id = s.parcel_id
          WHERE s.run_id = r.id AND s.outcome = 'DELIVERED')""").fetchone()[0]
    assert mismatches == 0
    open_on_run = a.execute("SELECT COUNT(*) FROM parcels WHERE status = 'OUT_FOR_DELIVERY' AND current_run_id IS NULL").fetchone()[0]
    assert open_on_run == 0
    with pytest.raises(RuntimeError):
        seed_database(a, anchor=date(2026, 12, 19), password="Seed-Password-1")


def _check_list(conn: sqlite3.Connection, table: str, column: str) -> set[str]:
    """Values allowed by `CHECK (column IN (...))` in the table's SQL."""
    import re

    sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = ?", (table,)).fetchone()[0]
    match = re.search(rf"CHECK \({column} IN \(([^)]*)\)\)", sql)
    assert match, f"no CHECK list for {table}.{column}"
    return set(re.findall(r"'([A-Z_]+)'", match.group(1)))


def test_schema_value_lists_match_the_python_enums(conn: sqlite3.Connection) -> None:
    from smartlogistics.domain.catalog import ClaimStatus, ClaimType, ExpenseCategory, RunStatus, Vehicle
    from smartlogistics.domain.statuses import FailureReason, ParcelStatus, ReturnReason, StopOutcome

    expected = {
        ("parcels", "status"): ParcelStatus,
        ("parcels", "return_reason"): ReturnReason,
        ("run_stops", "outcome"): StopOutcome,
        ("run_stops", "failure_reason"): FailureReason,
        ("delivery_runs", "status"): RunStatus,
        ("couriers", "vehicle"): Vehicle,
        ("claims", "type"): ClaimType,
        ("claims", "status"): ClaimStatus,
        ("expenses", "category"): ExpenseCategory,
    }
    for (table, column), enum in expected.items():
        assert _check_list(conn, table, column) == {member.value for member in enum}, f"{table}.{column}"
