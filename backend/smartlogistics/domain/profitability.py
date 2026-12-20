"""Revenue, cost allocation and margin (docs/kpi.md, section "Money")."""

from __future__ import annotations

from calendar import monthrange
from collections import defaultdict
from collections.abc import Iterable
from datetime import date


def month_overlap(month: str, start: date, end: date) -> tuple[int, int]:
    """Days of ``[start, end]`` inside ``month`` ('YYYY-MM') and the month's length."""
    year, mon = (int(part) for part in month.split("-"))
    length = monthrange(year, mon)[1]
    low = max(date(year, mon, 1), start)
    high = min(date(year, mon, length), end)
    overlap = (high - low).days + 1 if high >= low else 0
    return overlap, length


def prorate_monthly(amounts: Iterable[tuple[int, str, int]], start: date, end: date) -> dict[int, float]:
    """Pro-rate monthly expense totals ``(agency_id, 'YYYY-MM', cents)`` to the period, per agency.

    Fixed costs are usually booked once a month (rent, salaries); pro-rating keeps a 7-day
    period from carrying a whole month of rent.
    """
    result: dict[int, float] = defaultdict(float)
    for agency_id, month, cents in amounts:
        overlap, length = month_overlap(month, start, end)
        if overlap:
            result[agency_id] += cents * overlap / length
    return dict(result)


def unit_handling_cost(expenses: dict[int, float], handled: dict[int, int]) -> dict[int, float | None]:
    """Cost of handling one finalised parcel (delivered or returned) in each agency."""
    agencies = set(expenses) | set(handled)
    return {a: (expenses.get(a, 0.0) / handled[a]) if handled.get(a) else None for a in agencies}


def allocate_cost(handled_by_agency: dict[int, int], unit_cost: dict[int, float | None]) -> float:
    """Cost of a seller (or any group) = Σ handled parcels in each agency × that agency's unit cost."""
    total = 0.0
    for agency_id, count in handled_by_agency.items():
        cost = unit_cost.get(agency_id)
        if cost is not None:
            total += count * cost
    return total


def margin(revenue_cents: float, cost_cents: float) -> float | None:
    if revenue_cents <= 0:
        return None
    return (revenue_cents - cost_cents) / revenue_cents
