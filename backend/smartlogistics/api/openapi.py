"""OpenAPI 3.1 description generated from the Pydantic request models."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel

from ..schemas import (
    AnonymizeIn,
    DemoLoginIn,
    AttributionQuery,
    ClaimCreateIn,
    ClaimQuery,
    ClaimTransitionIn,
    ExpenseCreateIn,
    ExpenseQuery,
    LoginIn,
    ParcelCreateIn,
    ParcelQuery,
    PerformanceQuery,
    PeriodQuery,
    PlanningQuery,
    ReceiveBatchIn,
    RunCloseIn,
    RunCreateIn,
    RunQuery,
    TimeseriesQuery,
    TransitionIn,
)

Body = type[BaseModel] | str | None

# (method, path, summary, tag, body model, query model, authenticated)
ENDPOINTS: list[tuple[str, str, str, str, Body, type[BaseModel] | None, bool]] = [
    ("post", "/auth/login", "Sign in (sets the session and CSRF cookies)", "Auth", LoginIn, None, False),
    ("post", "/auth/demo", "One-click sign-in on a demo account (demo mode only)", "Auth", DemoLoginIn, None, False),
    ("get", "/meta", "Public facts for the sign-in page (demo mode, demo accounts)", "Auth", None, None, False),
    ("post", "/auth/logout", "Sign out", "Auth", None, None, True),
    ("get", "/auth/me", "Current user", "Auth", None, None, True),
    ("get", "/auth/session", "Current session (user or null, never 401)", "Auth", None, None, False),
    ("get", "/reference", "Lists for forms and filters (scoped to the user's agency)", "Reference", None, None, True),
    ("get", "/parcels", "Search parcels (filters, sort, pagination)", "Parcels", None, ParcelQuery, True),
    ("post", "/parcels", "Register a parcel", "Parcels", ParcelCreateIn, None, True),
    ("get", "/parcels/{parcel_id}", "Parcel detail, history, attempts and claims", "Parcels", None, None, True),
    ("post", "/parcels/{parcel_id}/transitions", "Manual status change", "Parcels", TransitionIn, None, True),
    ("post", "/parcels/receive", "Batch check-in at the agency", "Parcels", ReceiveBatchIn, None, True),
    ("post", "/parcels/import", "Import parcels from a CSV file (all or nothing)", "Parcels", "multipart", None, True),
    ("get", "/parcels/import/template", "CSV template", "Parcels", None, None, True),
    ("get", "/runs", "List delivery runs", "Runs", None, RunQuery, True),
    ("get", "/runs/planning", "Planning board with suggested couriers", "Runs", None, PlanningQuery, True),
    ("post", "/runs", "Plan a run (or add parcels to a planned run)", "Runs", RunCreateIn, None, True),
    ("get", "/runs/{run_id}", "Run detail", "Runs", None, None, True),
    ("post", "/runs/{run_id}/start", "Start a run", "Runs", None, None, True),
    ("post", "/runs/{run_id}/close", "Close a run: pointage of every parcel and cash", "Runs", RunCloseIn, None, True),
    ("delete", "/runs/{run_id}/parcels/{parcel_id}", "Remove a parcel from a planned run", "Runs", None, None, True),
    ("get", "/claims", "List claims with SLA flags", "Claims", None, ClaimQuery, True),
    ("post", "/claims", "Open a claim", "Claims", ClaimCreateIn, None, True),
    ("post", "/claims/{claim_id}/transitions", "Change a claim's status", "Claims", ClaimTransitionIn, None, True),
    ("get", "/expenses", "List expenses (finance roles)", "Expenses", None, ExpenseQuery, True),
    ("post", "/expenses", "Record an expense (finance roles)", "Expenses", ExpenseCreateIn, None, True),
    ("delete", "/expenses/{expense_id}", "Delete an expense (finance roles)", "Expenses", None, None, True),
    ("get", "/analytics/overview", "Dashboard KPIs with previous period", "Analytics", None, PeriodQuery, True),
    ("get", "/analytics/timeseries", "Daily or monthly outcomes", "Analytics", None, TimeseriesQuery, True),
    ("get", "/analytics/performance", "Performance per courier, seller, agency, district or category", "Analytics", None, PerformanceQuery, True),
    ("get", "/analytics/return-attribution", "Return attribution for one courier", "Analytics", None, AttributionQuery, True),
    ("get", "/analytics/alerts", "Operational alerts", "Analytics", None, PeriodQuery, True),
    ("get", "/exports/performance.xlsx", "Excel performance table", "Exports", None, PerformanceQuery, True),
    ("get", "/exports/report.pdf", "PDF performance report", "Exports", None, PeriodQuery, True),
    ("post", "/privacy/anonymize", "Anonymise a recipient (administrators)", "Privacy", AnonymizeIn, None, True),
    ("get", "/health", "Liveness and database check", "System", None, None, False),
    ("get", "/openapi.json", "This document", "System", None, None, False),
]

_CREATED = frozenset({"/parcels", "/parcels/import", "/runs", "/claims", "/expenses"})

_ERROR = {
    "type": "object",
    "properties": {
        "error": {
            "type": "object",
            "properties": {
                "code": {"type": "string"},
                "message": {"type": "string"},
                "details": {},
            },
            "required": ["code", "message"],
        }
    },
}


def build_spec(version: str) -> dict[str, Any]:
    schemas: dict[str, Any] = {"Error": _ERROR}
    paths: dict[str, Any] = {}
    for method, path, summary, tag, body_model, query_model, authenticated in ENDPOINTS:
        if method == "post" and path in _CREATED:
            success = "201"
        elif method == "delete" and path.startswith("/expenses"):
            success = "204"
        else:
            success = "200"
        operation: dict[str, Any] = {
            "summary": summary,
            "tags": [tag],
            "responses": {
                success: {"description": "Success"},
                "4XX": {
                    "description": "Client error",
                    "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}}},
                },
            },
        }
        parameters: list[dict[str, Any]] = [
            {"name": name, "in": "path", "required": True, "schema": {"type": "integer"}}
            for name in re.findall(r"{(\w+)}", path)
        ]
        if query_model is not None:
            properties = query_model.model_json_schema(by_alias=True).get("properties", {})
            for name, field in query_model.model_fields.items():
                alias = field.alias or name
                parameters.append(
                    {"name": alias, "in": "query", "required": field.is_required(), "schema": properties.get(alias, {})}
                )
        if parameters:
            operation["parameters"] = parameters
        if isinstance(body_model, type):
            schema = body_model.model_json_schema(ref_template="#/components/schemas/{model}")
            schemas.update(schema.pop("$defs", {}))
            schemas[body_model.__name__] = schema
            operation["requestBody"] = {
                "required": True,
                "content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{body_model.__name__}"}}},
            }
        elif body_model == "multipart":
            operation["requestBody"] = {
                "required": True,
                "content": {
                    "multipart/form-data": {
                        "schema": {"type": "object", "properties": {"file": {"type": "string", "format": "binary"}}}
                    }
                },
            }
        if authenticated:
            operation["security"] = [{"cookieAuth": [], "csrfHeader": []}] if method != "get" else [{"cookieAuth": []}]
        paths.setdefault(f"/api/v1{path}", {})[method] = operation
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "SmartLogistics API",
            "version": version,
            "description": "Delivery operations API. Session cookie `sl_session`; every write also sends the "
            "`X-CSRF-Token` header with the value of the `sl_csrf` cookie.",
        },
        "servers": [{"url": "/"}],
        "paths": paths,
        "components": {
            "schemas": schemas,
            "securitySchemes": {
                "cookieAuth": {"type": "apiKey", "in": "cookie", "name": "sl_session"},
                "csrfHeader": {"type": "apiKey", "in": "header", "name": "X-CSRF-Token"},
            },
        },
    }
