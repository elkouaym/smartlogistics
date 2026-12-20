"""Analytics: overview, time series, performance tables, return attribution, alerts."""

from __future__ import annotations

from flask import Response, jsonify

from ..auth import current_user, require_auth
from ..db import get_db
from ..schemas import AttributionQuery, PerformanceQuery, PeriodQuery, TimeseriesQuery
from ..services import analytics_service
from . import api_bp
from .helpers import query


@api_bp.get("/analytics/overview")
@require_auth()
def overview() -> Response:
    return jsonify(analytics_service.overview(get_db(), current_user(), query(PeriodQuery)))


@api_bp.get("/analytics/timeseries")
@require_auth()
def timeseries() -> Response:
    return jsonify(analytics_service.timeseries(get_db(), current_user(), query(TimeseriesQuery)))


@api_bp.get("/analytics/performance")
@require_auth()
def performance() -> Response:
    return jsonify(analytics_service.performance(get_db(), current_user(), query(PerformanceQuery)))


@api_bp.get("/analytics/return-attribution")
@require_auth()
def return_attribution() -> Response:
    return jsonify(analytics_service.return_attribution(get_db(), current_user(), query(AttributionQuery)))


@api_bp.get("/analytics/alerts")
@require_auth()
def alerts() -> Response:
    return jsonify(analytics_service.alerts(get_db(), current_user(), query(PeriodQuery)))
