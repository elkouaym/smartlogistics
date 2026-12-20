"""Analytics queries on the cohort view ``v_parcel_outcomes`` (docs/kpi.md).

These queries show the SQL features used by the project: CTEs, conditional aggregation,
GROUP BY / HAVING, window functions (RANK, rolling RANGE windows) and correlated filters.
"""

from __future__ import annotations

import sqlite3
from calendar import monthrange
from datetime import date
from typing import Any, Literal

from ..db import one, rows, scalar

Dimension = Literal["courier", "seller", "agency", "sector", "category"]

_BASE = """
WITH base AS (
  SELECT * FROM v_parcel_outcomes
  WHERE intake_date BETWEEN :start AND :end
    AND (:agency_id IS NULL OR agency_id = :agency_id)
)
"""

def _revenue(alias: str = "") -> str:
    """Revenue = delivery fee of delivered parcels + return fee of returns (fees snapshotted per parcel)."""
    return (
        f"SUM(CASE WHEN {alias}outcome = 'DELIVERED' THEN {alias}delivery_fee_cents "
        f"WHEN {alias}outcome = 'RETURN' THEN {alias}return_fee_cents ELSE 0 END)"
    )

_DIMENSIONS: dict[str, tuple[str, str, str, str]] = {
    # key expression, label expression, joins, agency name expression
    "courier": ("o.courier_id", "c.display_name", "JOIN couriers c ON c.id = o.courier_id "
                "JOIN agencies ag ON ag.id = c.agency_id", "ag.name"),
    "seller": ("o.seller_id", "s.name", "JOIN sellers s ON s.id = o.seller_id", "NULL"),
    "agency": ("o.agency_id", "ag.name", "JOIN agencies ag ON ag.id = o.agency_id", "ag.name"),
    "sector": ("o.sector_id", "se.name", "JOIN sectors se ON se.id = o.sector_id "
               "JOIN agencies ag ON ag.id = se.agency_id", "ag.name"),
    "category": ("o.category_code", "cat.label", "JOIN categories cat ON cat.code = o.category_code", "NULL"),
}


def _params(start: date, end: date, agency_id: int | None, **extra: Any) -> dict[str, Any]:
    return {"start": start.isoformat(), "end": end.isoformat(), "agency_id": agency_id, **extra}


def counts(conn: sqlite3.Connection, start: date, end: date, agency_id: int | None) -> dict[str, Any]:
    row = one(
        conn,
        f"""{_BASE}
        SELECT COUNT(*)                                          AS volume,
               COALESCE(SUM(outcome = 'DELIVERED'), 0)            AS delivered,
               COALESCE(SUM(outcome = 'RETURN'), 0)               AS returns,
               AVG(delivery_hours)                               AS avg_delivery_hours,
               COALESCE(SUM(outcome = 'DELIVERED' AND attempts = 1), 0) AS first_attempt_delivered,
               COALESCE({_revenue()}, 0)                         AS revenue_cents
        FROM base""",
        _params(start, end, agency_id),
    )
    assert row is not None
    return row


def claims_opened(conn: sqlite3.Connection, start: date, end: date, agency_id: int | None) -> int:
    return int(
        scalar(
            conn,
            """SELECT COUNT(*) FROM claims cl JOIN parcels p ON p.id = cl.parcel_id
               WHERE date(cl.opened_at) BETWEEN :start AND :end
                 AND (:agency_id IS NULL OR p.agency_id = :agency_id)""",
            _params(start, end, agency_id),
        )
    )


def timeseries(
    conn: sqlite3.Connection, start: date, end: date, agency_id: int | None, granularity: str
) -> list[dict[str, Any]]:
    bucket = "intake_date" if granularity == "day" else "substr(intake_date, 1, 7)"
    return rows(
        conn,
        f"""{_BASE}
        SELECT {bucket} AS bucket, COUNT(*) AS volume,
               SUM(outcome = 'DELIVERED') AS delivered, SUM(outcome = 'RETURN') AS returns
        FROM base GROUP BY bucket ORDER BY bucket""",
        _params(start, end, agency_id),
    )


def by_dimension(
    conn: sqlite3.Connection, dimension: str, start: date, end: date, agency_id: int | None, min_volume: int = 0
) -> list[dict[str, Any]]:
    key, label, joins, agency_name = _DIMENSIONS[dimension]
    return rows(
        conn,
        f"""{_BASE}
        SELECT {key} AS id, {label} AS label, {agency_name} AS agency_name,
               COUNT(*)                                       AS volume,
               SUM(o.outcome = 'DELIVERED')                   AS delivered,
               SUM(o.outcome = 'RETURN')                      AS returns,
               AVG(o.delivery_hours)                          AS avg_delivery_hours,
               SUM(o.outcome = 'DELIVERED' AND o.attempts = 1) AS first_attempt_delivered,
               {_revenue("o.")}                               AS revenue_cents,
               RANK() OVER (ORDER BY 1.0 * SUM(o.outcome = 'RETURN') / COUNT(*) DESC) AS return_rank
        FROM base o {joins}
        GROUP BY {key}
        HAVING COUNT(*) >= :min_volume
        ORDER BY volume DESC""",
        _params(start, end, agency_id, min_volume=min_volume),
    )


def handled_by_group_and_agency(
    conn: sqlite3.Connection, group: str, start: date, end: date, agency_id: int | None
) -> list[dict[str, Any]]:
    """Finalised parcels (delivered + returns) per (group, agency), for cost allocation."""
    group_column = {"seller": "seller_id", "agency": "agency_id"}[group]
    return rows(
        conn,
        f"""{_BASE}
        SELECT {group_column} AS group_id, agency_id, SUM(outcome IN ('DELIVERED', 'RETURN')) AS handled
        FROM base GROUP BY {group_column}, agency_id""",
        _params(start, end, agency_id),
    )


def monthly_expenses(conn: sqlite3.Connection, start: date, end: date, agency_id: int | None) -> list[tuple[int, str, int]]:
    month_start = date(start.year, start.month, 1)
    month_end = date(end.year, end.month, monthrange(end.year, end.month)[1])
    result = rows(
        conn,
        """SELECT agency_id, substr(spent_on, 1, 7) AS month, SUM(amount_cents) AS cents
           FROM expenses
           WHERE spent_on BETWEEN :start AND :end AND (:agency_id IS NULL OR agency_id = :agency_id)
           GROUP BY agency_id, month""",
        _params(month_start, month_end, agency_id),
    )
    return [(int(r["agency_id"]), str(r["month"]), int(r["cents"])) for r in result]


def finalized_frame_rows(conn: sqlite3.Connection, start: date, end: date, agency_id: int | None) -> list[dict[str, Any]]:
    """One row per finalised parcel with a courier, for the return attribution analysis."""
    return rows(
        conn,
        """SELECT o.courier_id, o.seller_id, s.name AS seller_name, o.sector_id, se.name AS sector_name,
                  o.category_code, cat.label AS category_label, (o.outcome = 'RETURN') AS is_return
           FROM v_parcel_outcomes o
           JOIN sellers s ON s.id = o.seller_id
           JOIN sectors se ON se.id = o.sector_id
           JOIN categories cat ON cat.code = o.category_code
           WHERE o.outcome IN ('DELIVERED', 'RETURN') AND o.courier_id IS NOT NULL
             AND o.intake_date BETWEEN :start AND :end
             AND (:agency_id IS NULL OR o.agency_id = :agency_id)""",
        _params(start, end, agency_id),
    )


def courier_rolling_7d(conn: sqlite3.Connection, end: date, agency_id: int | None) -> list[dict[str, Any]]:
    """Each courier's last 7 intake days, from the rolling-window view ``v_courier_daily``."""
    return rows(
        conn,
        """WITH recent AS (
             SELECT * FROM v_courier_daily WHERE day BETWEEN date(:end, '-6 days') AND :end
           ),
           last_day AS (SELECT courier_id, MAX(day) AS day FROM recent GROUP BY courier_id)
           SELECT r.courier_id, c.display_name, c.agency_id, a.name AS agency_name,
                  r.volume_7d, r.delivered_7d, r.returns_7d
           FROM recent r
           JOIN last_day l ON l.courier_id = r.courier_id AND l.day = r.day
           JOIN couriers c ON c.id = r.courier_id
           JOIN agencies a ON a.id = c.agency_id
           WHERE (:agency_id IS NULL OR c.agency_id = :agency_id)""",
        {"end": end.isoformat(), "agency_id": agency_id},
    )


def recent_cash_gaps(conn: sqlite3.Connection, end: date, agency_id: int | None) -> list[dict[str, Any]]:
    return rows(
        conn,
        """SELECT r.id, r.run_date, r.cash_gap_cents, c.display_name AS courier_name, a.name AS agency_name
           FROM delivery_runs r JOIN couriers c ON c.id = r.courier_id JOIN agencies a ON a.id = r.agency_id
           WHERE r.status = 'CLOSED' AND r.cash_gap_cents <> 0
             AND r.run_date BETWEEN date(:end, '-6 days') AND :end
             AND (:agency_id IS NULL OR r.agency_id = :agency_id)
           ORDER BY ABS(r.cash_gap_cents) DESC""",
        {"end": end.isoformat(), "agency_id": agency_id},
    )


def stuck_parcels(conn: sqlite3.Connection, now: str, agency_id: int | None, days: int = 5) -> int:
    return int(
        scalar(
            conn,
            """SELECT COUNT(*) FROM parcels
               WHERE status IN ('RECEIVED', 'ASSIGNED', 'OUT_FOR_DELIVERY', 'FAILED_ATTEMPT')
                 AND received_at < datetime(:now, :offset)
                 AND (:agency_id IS NULL OR agency_id = :agency_id)""",
            {"now": now, "offset": f"-{days} days", "agency_id": agency_id},
        )
    )
