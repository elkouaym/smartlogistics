"""Dashboard KPIs, performance tables, profitability, return attribution and alerts."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from typing import Any

import pandas as pd

from .. import clock
from ..schemas import AttributionQuery, PerformanceQuery, PeriodQuery, TimeseriesQuery
from ..auth import CurrentUser, can_access_agency, effective_agency
from ..domain.attribution import REQUIRED_COLUMNS, analyze_courier
from ..domain.kpi import (
    RETURN_RED_ABOVE,
    THRESHOLDS,
    OutcomeCounts,
    Rag,
    classify_return_rate,
    kpi_block,
    ratio,
    wilson_interval,
)
from ..domain.profitability import allocate_cost, margin, prorate_monthly, unit_handling_cost
from ..errors import not_found
from ..repositories import analytics as repo
from ..repositories import claims as claims_repo
from ..repositories import reference as ref
from .common import Period, mad, pct, resolve_period

_FRAME_COLUMNS = sorted(REQUIRED_COLUMNS)


def _kpis(raw: dict[str, Any], claims: int) -> dict[str, Any]:
    counts = OutcomeCounts(int(raw["volume"]), int(raw["delivered"]), int(raw["returns"]))
    block = kpi_block(counts)
    block["avg_delivery_hours"] = raw["avg_delivery_hours"]
    block["first_attempt_rate"] = ratio(int(raw["first_attempt_delivered"]), counts.delivered)
    block["claims"] = claims
    block["claims_per_100"] = None if counts.volume == 0 else 100 * claims / counts.volume
    return block


def _finance(conn: sqlite3.Connection, period: Period, agency_id: int | None, raw: dict[str, Any]) -> dict[str, Any]:
    expenses = sum(prorate_monthly(repo.monthly_expenses(conn, period.start, period.end, agency_id), period.start, period.end).values())
    revenue = int(raw["revenue_cents"])
    delivered = int(raw["delivered"])
    return {
        "revenue_cents": revenue,
        "expenses_cents": round(expenses),
        "profit_cents": round(revenue - expenses),
        "margin": margin(revenue, expenses),
        "cost_per_delivery_cents": round(expenses / delivered) if delivered else None,
    }


def overview(conn: sqlite3.Connection, user: CurrentUser, q: PeriodQuery) -> dict[str, Any]:
    agency_id = effective_agency(user, q.agency_id)
    period = resolve_period(conn, q.date_from, q.date_to, agency_id)
    previous = period.previous()
    current_raw = repo.counts(conn, period.start, period.end, agency_id)
    previous_raw = repo.counts(conn, previous.start, previous.end, agency_id)
    result: dict[str, Any] = {
        "period": period.to_dict(),
        "previous_period": previous.to_dict(),
        "agency_id": agency_id,
        "kpis": _kpis(current_raw, repo.claims_opened(conn, period.start, period.end, agency_id)),
        "previous_kpis": _kpis(previous_raw, repo.claims_opened(conn, previous.start, previous.end, agency_id)),
        "finance": None,
        "previous_finance": None,
    }
    if user.can_see_finance:
        result["finance"] = _finance(conn, period, agency_id, current_raw)
        result["previous_finance"] = _finance(conn, previous, agency_id, previous_raw)
    return result


def _buckets(period: Period, granularity: str) -> list[str]:
    if granularity == "day":
        return [(period.start + timedelta(days=i)).isoformat() for i in range(period.days)]
    keys = []
    year, month = period.start.year, period.start.month
    while (year, month) <= (period.end.year, period.end.month):
        keys.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return keys


def timeseries(conn: sqlite3.Connection, user: CurrentUser, q: TimeseriesQuery) -> dict[str, Any]:
    agency_id = effective_agency(user, q.agency_id)
    period = resolve_period(conn, q.date_from, q.date_to, agency_id)
    data = {r["bucket"]: r for r in repo.timeseries(conn, period.start, period.end, agency_id, q.granularity)}
    points = []
    for key in _buckets(period, q.granularity):
        row = data.get(key)
        volume = int(row["volume"]) if row else 0
        delivered = int(row["delivered"]) if row else 0
        returns = int(row["returns"]) if row else 0
        points.append(
            {
                "date": key,
                "volume": volume,
                "delivered": delivered,
                "returns": returns,
                "open": volume - delivered - returns,
                "delivery_rate": ratio(delivered, volume),
                "return_rate": ratio(returns, volume),
            }
        )
    return {"period": period.to_dict(), "granularity": q.granularity, "points": points}


def performance(conn: sqlite3.Connection, user: CurrentUser, q: PerformanceQuery) -> dict[str, Any]:
    agency_id = effective_agency(user, q.agency_id)
    period = resolve_period(conn, q.date_from, q.date_to, agency_id)
    raw_rows = repo.by_dimension(conn, q.dimension, period.start, period.end, agency_id, q.min_volume)
    with_finance = user.can_see_finance and q.dimension in ("seller", "agency")
    unit: dict[int, float | None] = {}
    handled: dict[Any, dict[int, int]] = {}
    if with_finance:
        expenses = prorate_monthly(repo.monthly_expenses(conn, period.start, period.end, agency_id), period.start, period.end)
        handled_by_agency: dict[int, int] = {}
        for entry in repo.handled_by_group_and_agency(conn, q.dimension, period.start, period.end, agency_id):
            count = int(entry["handled"] or 0)
            agency = int(entry["agency_id"])
            handled.setdefault(entry["group_id"], {})[agency] = count
            handled_by_agency[agency] = handled_by_agency.get(agency, 0) + count
        unit = unit_handling_cost(expenses, handled_by_agency)
    rows = []
    for r in raw_rows:
        counts = OutcomeCounts(int(r["volume"]), int(r["delivered"]), int(r["returns"]))
        item: dict[str, Any] = {
            "id": r["id"],
            "label": r["label"],
            "agency_name": r["agency_name"],
            **kpi_block(counts),
            "avg_delivery_hours": r["avg_delivery_hours"],
            "first_attempt_rate": ratio(int(r["first_attempt_delivered"]), counts.delivered),
            "return_rank": r["return_rank"],
        }
        if with_finance:
            revenue = int(r["revenue_cents"] or 0)
            cost = allocate_cost(handled.get(r["id"], {}), unit)
            item.update(
                revenue_cents=revenue,
                cost_cents=round(cost),
                profit_cents=round(revenue - cost),
                margin=margin(revenue, cost),
            )
        rows.append(item)
    return {
        "period": period.to_dict(),
        "dimension": q.dimension,
        "finance": with_finance,
        "rows": rows,
        "thresholds": THRESHOLDS,
    }


def return_attribution(conn: sqlite3.Connection, user: CurrentUser, q: AttributionQuery) -> dict[str, Any]:
    """Benchmark = the other couriers of the same agency (same city, comparable districts)."""
    courier = ref.courier(conn, q.courier_id)
    if courier is None or not can_access_agency(user, courier["agency_id"]):
        raise not_found("Livreur")
    period = resolve_period(conn, q.date_from, q.date_to, courier["agency_id"])
    frame = pd.DataFrame(
        repo.finalized_frame_rows(conn, period.start, period.end, courier["agency_id"]), columns=_FRAME_COLUMNS
    )
    result = analyze_courier(frame, int(courier["id"]), courier["display_name"])
    result["period"] = period.to_dict()
    result["agency"] = {"id": courier["agency_id"], "name": courier["agency_name"]}
    return result


_SEVERITY_ORDER = {"critical": 0, "warning": 1}


def alerts(conn: sqlite3.Connection, user: CurrentUser, q: PeriodQuery) -> dict[str, Any]:
    agency_id = effective_agency(user, q.agency_id)
    period = resolve_period(conn, q.date_from, q.date_to, agency_id)
    now = clock.now_str()
    items: list[dict[str, Any]] = []

    # A courier is flagged only when the red threshold is exceeded beyond sampling noise:
    # the lower bound of the 95 % Wilson interval of the 7-day finalised return rate is above 20 %.
    for c in repo.courier_rolling_7d(conn, period.end, agency_id):
        returns_7d = int(c["returns_7d"])
        finalized = int(c["delivered_7d"]) + returns_7d
        interval = wilson_interval(returns_7d, finalized)
        if classify_return_rate(returns_7d, finalized) is Rag.RED and interval and 100 * interval[0] > RETURN_RED_ABOVE:
            items.append(
                {
                    "type": "COURIER_RETURNS",
                    "severity": "critical",
                    "title": f"{c['display_name']} : {pct(returns_7d / finalized)} de retours sur 7 jours",
                    "detail": f"{returns_7d} retours sur {finalized} colis finalisés — {c['agency_name']}. "
                    "Au-dessus du seuil rouge même en tenant compte de l'incertitude.",
                    "link": f"/analyse-retours?courier={c['courier_id']}",
                }
            )
    for gap in repo.recent_cash_gaps(conn, period.end, agency_id):
        cents = int(gap["cash_gap_cents"])
        items.append(
            {
                "type": "CASH_GAP",
                "severity": "critical" if abs(cents) >= 10_000 else "warning",
                "title": f"Écart de caisse de {mad(cents)}",
                "detail": f"Tournée du {date.fromisoformat(gap['run_date']).strftime('%d/%m/%Y')}, livreur {gap['courier_name']}",
                "link": f"/tournees/{gap['id']}",
            }
        )
    summary = claims_repo.summary(conn, now=now, agency_id=agency_id)
    if summary["overdue"]:
        items.append(
            {
                "type": "CLAIMS_OVERDUE",
                "severity": "warning",
                "title": f"{summary['overdue']} réclamation(s) sans réponse depuis plus de 48 h",
                "detail": "Le délai de première réponse est dépassé.",
                "link": "/reclamations?overdue=true",
            }
        )
    stuck = repo.stuck_parcels(conn, now, agency_id)
    if stuck:
        items.append(
            {
                "type": "STUCK_PARCELS",
                "severity": "warning",
                "title": f"{stuck} colis bloqué(s) depuis plus de 5 jours",
                "detail": "Reçus en agence mais ni livrés ni retournés.",
                "link": "/colis?status=RECEIVED,ASSIGNED,OUT_FOR_DELIVERY,FAILED_ATTEMPT&sort=received_at&order=asc",
            }
        )
    sellers = [
        r
        for r in repo.by_dimension(conn, "seller", period.start, period.end, agency_id, 30)
        if classify_return_rate(int(r["returns"]), int(r["volume"])) is Rag.RED
    ]
    sellers.sort(key=lambda r: int(r["returns"]) / int(r["volume"]), reverse=True)
    for r in sellers[:3]:
        items.append(
            {
                "type": "SELLER_RETURNS",
                "severity": "warning",
                "title": f"{r['label']} : {pct(int(r['returns']) / int(r['volume']))} de retours",
                "detail": f"{r['returns']} retours sur {r['volume']} colis pris en charge sur la période.",
                "link": f"/vendeurs?seller={r['id']}",
            }
        )
    items.sort(key=lambda a: _SEVERITY_ORDER[a["severity"]])
    return {"generated_at": now, "period": period.to_dict(), "alerts": items}
