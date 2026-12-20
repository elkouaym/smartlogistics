"""Reference data for forms and filters, scoped to the user's agency."""

from __future__ import annotations

import sqlite3
from typing import Any

from .. import clock
from ..auth import CurrentUser
from ..domain.catalog import (
    CLAIM_STATUS_LABELS,
    CLAIM_TYPE_LABELS,
    EXPENSE_CATEGORY_LABELS,
    RUN_STATUS_LABELS,
    VEHICLE_CAPACITY,
    VEHICLE_LABELS,
    Vehicle,
    options,
)
from ..domain.kpi import THRESHOLDS
from ..domain.statuses import (
    FAILURE_REASON_LABELS,
    OUTCOME_LABELS,
    RETURN_REASON_LABELS,
    STATUS_LABELS,
)
from ..repositories import reference as ref


def reference(conn: sqlite3.Connection, user: CurrentUser, demo_mode: bool) -> dict[str, Any]:
    scope = None if user.is_admin else user.agency_id
    couriers = [
        {
            **c,
            "is_active": bool(c["is_active"]),
            "vehicle_label": VEHICLE_LABELS[Vehicle(c["vehicle"])],
            "capacity": VEHICLE_CAPACITY[Vehicle(c["vehicle"])],
        }
        for c in ref.couriers(conn, scope)
    ]
    return {
        "agencies": ref.agencies(conn, scope),
        "sectors": ref.sectors(conn, scope),
        "couriers": couriers,
        "sellers": [{k: s[k] for k in ("id", "name", "city", "main_category")} for s in ref.sellers(conn)],
        "categories": ref.categories(conn),
        "statuses": options(STATUS_LABELS),  # type: ignore[arg-type]
        "return_reasons": options(RETURN_REASON_LABELS),  # type: ignore[arg-type]
        "failure_reasons": options(FAILURE_REASON_LABELS),  # type: ignore[arg-type]
        "stop_outcomes": options(OUTCOME_LABELS),  # type: ignore[arg-type]
        "run_statuses": options(RUN_STATUS_LABELS),  # type: ignore[arg-type]
        "claim_types": options(CLAIM_TYPE_LABELS),  # type: ignore[arg-type]
        "claim_statuses": options(CLAIM_STATUS_LABELS),  # type: ignore[arg-type]
        "expense_categories": options(EXPENSE_CATEGORY_LABELS),  # type: ignore[arg-type]
        "vehicles": [
            {"code": v.value, "label": VEHICLE_LABELS[v], "capacity": VEHICLE_CAPACITY[v]} for v in Vehicle
        ],
        "thresholds": THRESHOLDS,
        "data_range": ref.data_range(conn, scope),
        "today": clock.today().isoformat(),
        "demo_mode": demo_mode,
    }
