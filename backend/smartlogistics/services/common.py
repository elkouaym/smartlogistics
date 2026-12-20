"""Small helpers shared by services: periods and French formatting for generated texts."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from .. import clock
from ..errors import ApiError
from ..repositories import reference as ref

MAX_PERIOD_DAYS = 366
DEFAULT_PERIOD_DAYS = 30


@dataclass(frozen=True)
class Period:
    start: date
    end: date

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def previous(self) -> Period:
        return Period(self.start - timedelta(days=self.days), self.start - timedelta(days=1))

    def to_dict(self) -> dict[str, Any]:
        return {"from": self.start.isoformat(), "to": self.end.isoformat(), "days": self.days}


def resolve_period(
    conn: sqlite3.Connection, date_from: date | None, date_to: date | None, agency_id: int | None = None
) -> Period:
    """Default period: the 30 days ending today, or ending at the last intake date when data stops earlier."""
    if date_to is None:
        last = ref.data_range(conn, agency_id).get("last_date")
        today = clock.today()
        end = min(today, date.fromisoformat(last)) if last else today
    else:
        end = date_to
    start = date_from or end - timedelta(days=DEFAULT_PERIOD_DAYS - 1)
    if start > end:
        raise ApiError(422, "INVALID_PERIOD", "La date de début doit précéder la date de fin.")
    if (end - start).days + 1 > MAX_PERIOD_DAYS:
        raise ApiError(422, "PERIOD_TOO_LONG", f"La période est limitée à {MAX_PERIOD_DAYS} jours.")
    return Period(start, end)


def mad(cents: float) -> str:
    """Format centimes as dirhams, French style: 1 234,50 DH."""
    text = f"{cents / 100:,.2f}".replace(",", " ").replace(".", ",")
    return f"{text} DH"


def pct(value: float | None) -> str:
    return "—" if value is None else f"{100 * value:.1f} %".replace(".", ",")


def page_payload(items: list[dict[str, Any]], total: int, page: int, page_size: int) -> dict[str, Any]:
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": max(1, -(-total // page_size)),
    }
