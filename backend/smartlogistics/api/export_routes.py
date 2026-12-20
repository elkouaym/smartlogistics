"""Exports: Excel performance table and PDF performance report."""

from __future__ import annotations

from flask import Response, current_app

from .. import clock
from ..auth import current_user, effective_agency, require_auth
from ..db import get_db
from ..exports.excel import performance_workbook
from ..exports.pdf import performance_report
from ..repositories import reference as ref
from ..schemas import PerformanceQuery, PeriodQuery
from ..services import analytics_service
from . import api_bp
from .helpers import query

_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _scope_label(agency_id: int | None) -> str:
    if agency_id is None:
        return "Réseau complet"
    agency = ref.agency(get_db(), agency_id)
    return agency["name"] if agency else "Agence"


@api_bp.get("/exports/performance.xlsx")
@require_auth()
def export_performance() -> Response:
    q = query(PerformanceQuery)
    user = current_user()
    data = analytics_service.performance(get_db(), user, q)
    scope = _scope_label(effective_agency(user, q.agency_id))
    content = performance_workbook(data, scope, current_app.config["SL"].demo_mode)
    filename = f"smartlogistics-performance-{q.dimension}-{data['period']['from']}-{data['period']['to']}.xlsx"
    return Response(content, mimetype=_XLSX, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@api_bp.get("/exports/report.pdf")
@require_auth()
def export_report() -> Response:
    q = query(PeriodQuery)
    user = current_user()
    conn = get_db()
    overview = analytics_service.overview(conn, user, q)
    couriers = analytics_service.performance(
        conn, user, PerformanceQuery.model_validate({**q.model_dump(by_alias=True), "dimension": "courier"})
    )
    alerts = analytics_service.alerts(conn, user, q)
    scope = _scope_label(effective_agency(user, q.agency_id))
    content = performance_report(overview, couriers, alerts, scope, current_app.config["SL"].demo_mode, clock.now_str())
    period = overview["period"]
    filename = f"smartlogistics-rapport-{period['from']}-{period['to']}.pdf"
    return Response(content, mimetype="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})
