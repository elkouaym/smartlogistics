"""Delivery runs: planning with suggestions, start, end-of-day check (pointage) and cash reconciliation."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date
from typing import Any

from .. import clock
from ..schemas import PlanningQuery, RunCloseIn, RunCreateIn, RunQuery
from ..auth import CurrentUser, can_access_agency, effective_agency
from ..db import transaction
from ..domain.catalog import RUN_STATUS_LABELS, VEHICLE_CAPACITY, VEHICLE_LABELS, RunStatus, Vehicle
from ..domain.statuses import (
    FAILURE_REASON_LABELS,
    MAX_ATTEMPTS,
    OUTCOME_LABELS,
    STATUS_LABELS,
    FailureReason,
    ParcelStatus,
    ReturnReason,
    StopOutcome,
    TransitionError,
    check_transition,
    return_reason_after_failure,
)
from ..errors import ApiError, not_found
from ..repositories import audit
from ..repositories import parcels as parcels_repo
from ..repositories import reference as ref
from ..repositories import runs as repo
from .common import mad


def _run_dto(run: dict[str, Any]) -> dict[str, Any]:
    vehicle = Vehicle(run["vehicle"])
    return {
        "id": run["id"],
        "run_date": run["run_date"],
        "status": run["status"],
        "status_label": RUN_STATUS_LABELS[RunStatus(run["status"])],
        "agency": {"id": run["agency_id"], "name": run["agency_name"]},
        "courier": {
            "id": run["courier_id"],
            "name": run["courier_name"],
            "vehicle": vehicle.value,
            "vehicle_label": VEHICLE_LABELS[vehicle],
            "capacity": VEHICLE_CAPACITY[vehicle],
        },
        "parcel_count": run["parcel_count"],
        "delivered": run["delivered"],
        "failed": run["failed"],
        "refused": run["refused"],
        "cod_total_cents": run["cod_total_cents"],
        "expected_cash_cents": run["expected_cash_cents"],
        "declared_cash_cents": run["declared_cash_cents"],
        "cash_gap_cents": run["cash_gap_cents"],
        "created_at": run["created_at"],
        "started_at": run["started_at"],
        "closed_at": run["closed_at"],
    }


def _visible_run(conn: sqlite3.Connection, user: CurrentUser, run_id: int) -> dict[str, Any]:
    run = repo.get(conn, run_id)
    if run is None or not can_access_agency(user, run["agency_id"]):
        raise not_found("Tournée")
    return run


def search(conn: sqlite3.Connection, user: CurrentUser, q: RunQuery) -> dict[str, Any]:
    agency_id = effective_agency(user, q.agency_id)
    items = repo.search(
        conn,
        agency_id=agency_id,
        run_date=q.run_date,
        courier_id=q.courier_id,
        status=q.status.value if q.status else None,
    )
    return {"items": [_run_dto(r) for r in items]}


def detail(conn: sqlite3.Connection, user: CurrentUser, run_id: int) -> dict[str, Any]:
    run = _visible_run(conn, user, run_id)
    stops = [
        {
            **s,
            "status_label": STATUS_LABELS[ParcelStatus(s["status"])],
            "outcome_label": OUTCOME_LABELS[StopOutcome(s["outcome"])] if s["outcome"] else None,
            "failure_reason_label": FAILURE_REASON_LABELS[FailureReason(s["failure_reason"])]
            if s["failure_reason"]
            else None,
        }
        for s in repo.stops(conn, run_id)
    ]
    return {"run": _run_dto(run), "stops": stops}


def planning(conn: sqlite3.Connection, user: CurrentUser, q: PlanningQuery) -> dict[str, Any]:
    """Parcels ready to plan, grouped by district, with a suggested courier for each district."""
    agency_id = effective_agency(user, q.agency_id)
    if agency_id is None:
        raise ApiError(422, "AGENCY_REQUIRED", "Choisissez une agence pour planifier les tournées.")
    if ref.agency(conn, agency_id) is None:
        raise not_found("Agence")
    run_date = q.run_date or clock.today()
    load = repo.planned_load(conn, agency_id, run_date)
    day_runs = repo.runs_for_date(conn, agency_id, run_date)
    # A courier whose run of the day has started can take no more parcels that day.
    busy = {int(r["courier_id"]) for r in day_runs if r["status"] != RunStatus.PLANNED}
    coverage: dict[int, list[tuple[int, int]]] = defaultdict(list)  # sector → [(priority, courier)]
    courier_sectors: dict[int, list[int]] = defaultdict(list)
    for item in ref.coverage(conn, agency_id):
        coverage[item["sector_id"]].append((item["priority"], item["courier_id"]))
        courier_sectors[item["courier_id"]].append(item["sector_id"])
    couriers = []
    capacity: dict[int, int] = {}
    for c in ref.couriers(conn, agency_id, active_only=True):
        vehicle = Vehicle(c["vehicle"])
        capacity[c["id"]] = VEHICLE_CAPACITY[vehicle]
        couriers.append(
            {
                "id": c["id"],
                "name": c["display_name"],
                "vehicle": vehicle.value,
                "vehicle_label": VEHICLE_LABELS[vehicle],
                "capacity": VEHICLE_CAPACITY[vehicle],
                "planned": load.get(c["id"], 0),
                "sector_ids": courier_sectors.get(c["id"], []),
                "available": c["id"] not in busy,
            }
        )
    groups: dict[int, dict[str, Any]] = {}
    for p in repo.candidates(conn, agency_id, MAX_ATTEMPTS):
        group = groups.setdefault(
            p["sector_id"], {"sector": {"id": p["sector_id"], "name": p["sector_name"]}, "parcels": []}
        )
        group["parcels"].append(
            {
                "id": p["id"],
                "tracking_code": p["tracking_code"],
                "status": p["status"],
                "status_label": STATUS_LABELS[ParcelStatus(p["status"])],
                "attempts": p["attempts"],
                "cod_amount_cents": p["cod_amount_cents"],
                "seller_name": p["seller_name"],
                "received_at": p["received_at"],
            }
        )
    projected = dict(load)
    for sector_id, group in sorted(groups.items(), key=lambda item: -len(item[1]["parcels"])):
        candidates = [
            (priority, projected.get(cid, 0) / capacity[cid], cid)
            for priority, cid in coverage.get(sector_id, [])
            if cid in capacity and cid not in busy
        ]
        suggestion = min(candidates)[2] if candidates else None
        group["suggested_courier_id"] = suggestion
        if suggestion is not None:
            projected[suggestion] = projected.get(suggestion, 0) + len(group["parcels"])
    return {
        "date": run_date.isoformat(),
        "agency_id": agency_id,
        "couriers": couriers,
        "groups": list(groups.values()),
        "runs": [_run_dto(r) for r in day_runs],
    }


def create(conn: sqlite3.Connection, user: CurrentUser, data: RunCreateIn) -> dict[str, Any]:
    if data.run_date < clock.today():
        raise ApiError(422, "PAST_DATE", "Une tournée ne peut pas être planifiée dans le passé.")
    if len(set(data.parcel_ids)) != len(data.parcel_ids):
        raise ApiError(422, "DUPLICATE_PARCELS", "La liste contient des colis en double.")
    with transaction(conn):
        courier = ref.courier(conn, data.courier_id)
        if courier is None or not can_access_agency(user, courier["agency_id"]):
            raise not_found("Livreur")
        if not courier["is_active"]:
            raise ApiError(422, "COURIER_INACTIVE", "Ce livreur est inactif.")
        run = repo.find(conn, courier["id"], data.run_date)
        if run is not None and run["status"] != RunStatus.PLANNED:
            raise ApiError(409, "RUN_ALREADY_STARTED", "La tournée de ce livreur pour cette date a déjà démarré.")
        existing = run["parcel_count"] if run else 0
        capacity = VEHICLE_CAPACITY[Vehicle(courier["vehicle"])]
        if existing + len(data.parcel_ids) > capacity:
            raise ApiError(
                422,
                "CAPACITY_EXCEEDED",
                f"Capacité dépassée : {existing + len(data.parcel_ids)} colis pour {capacity} maximum "
                f"({VEHICLE_LABELS[Vehicle(courier['vehicle'])].lower()}).",
            )
        parcels = []
        problems = []
        for parcel_id in data.parcel_ids:
            parcel = parcels_repo.get(conn, parcel_id)
            if parcel is None or parcel["agency_id"] != courier["agency_id"]:
                problems.append({"parcel_id": parcel_id, "message": "Colis introuvable dans l'agence du livreur."})
                continue
            try:
                check_transition(ParcelStatus(parcel["status"]), ParcelStatus.ASSIGNED, attempts=parcel["attempts"])
            except TransitionError as err:
                problems.append({"parcel_id": parcel_id, "tracking_code": parcel["tracking_code"], "message": err.message})
                continue
            parcels.append(parcel)
        if problems:
            raise ApiError(409, "PARCELS_NOT_ASSIGNABLE", "Certains colis ne peuvent pas être affectés.", problems)
        now = clock.now_str()
        run_id = run["id"] if run else repo.insert(
            conn, agency_id=courier["agency_id"], courier_id=courier["id"], run_date=data.run_date, user_id=user.id, at=now
        )
        for parcel in parcels:
            repo.add_stop(conn, run_id, parcel["id"], parcel["attempts"] + 1)
            parcels_repo.update(
                conn,
                parcel["id"],
                {"status": ParcelStatus.ASSIGNED.value, "courier_id": courier["id"], "current_run_id": run_id, "updated_at": now},
            )
            parcels_repo.add_history(
                conn, parcel["id"], parcel["status"], ParcelStatus.ASSIGNED, None,
                f"Tournée du {data.run_date.isoformat()} — {courier['display_name']}", user.id, now,
            )
        audit.log(conn, user.id, "run.plan", "run", run_id, {"parcels": len(parcels)}, now)
    return detail(conn, user, run_id)


def remove_parcel(conn: sqlite3.Connection, user: CurrentUser, run_id: int, parcel_id: int) -> dict[str, Any]:
    with transaction(conn):
        run = _visible_run(conn, user, run_id)
        if run["status"] != RunStatus.PLANNED:
            raise ApiError(409, "RUN_NOT_PLANNED", "Seule une tournée planifiée peut être modifiée.")
        parcel = parcels_repo.get(conn, parcel_id)
        if parcel is None or parcel["current_run_id"] != run_id:
            raise not_found("Colis de la tournée")
        target = ParcelStatus.RECEIVED if parcel["attempts"] == 0 else ParcelStatus.FAILED_ATTEMPT
        now = clock.now_str()
        repo.delete_stop(conn, run_id, parcel_id)
        previous = repo.previous_courier(conn, parcel_id, run_id) if parcel["attempts"] > 0 else None
        parcels_repo.update(
            conn, parcel_id, {"status": target.value, "current_run_id": None, "courier_id": previous, "updated_at": now}
        )
        parcels_repo.add_history(conn, parcel_id, ParcelStatus.ASSIGNED, target, None, "Retiré de la tournée", user.id, now)
        audit.log(conn, user.id, "run.remove_parcel", "run", run_id, {"parcel_id": parcel_id}, now)
    return detail(conn, user, run_id)


def start(conn: sqlite3.Connection, user: CurrentUser, run_id: int) -> dict[str, Any]:
    with transaction(conn):
        run = _visible_run(conn, user, run_id)
        if run["status"] != RunStatus.PLANNED:
            raise ApiError(409, "RUN_NOT_PLANNED", "Cette tournée a déjà démarré.")
        if run["run_date"] != clock.today().isoformat():
            raise ApiError(422, "NOT_TODAY", "Une tournée ne peut démarrer que le jour prévu.")
        stops = repo.stops(conn, run_id)
        if not stops:
            raise ApiError(422, "EMPTY_RUN", "La tournée ne contient aucun colis.")
        now = clock.now_str()
        for stop in stops:
            try:
                check_transition(ParcelStatus(stop["status"]), ParcelStatus.OUT_FOR_DELIVERY, attempts=stop["attempts"])
            except TransitionError as err:
                raise ApiError(409, err.code, f"{stop['tracking_code']} : {err.message}") from err
            parcels_repo.update(
                conn,
                stop["parcel_id"],
                {"status": ParcelStatus.OUT_FOR_DELIVERY.value, "attempts": stop["attempts"] + 1, "updated_at": now},
            )
            parcels_repo.add_history(
                conn, stop["parcel_id"], ParcelStatus.ASSIGNED, ParcelStatus.OUT_FOR_DELIVERY, None,
                f"Tentative {stop['attempts'] + 1} sur {MAX_ATTEMPTS}", user.id, now,
            )
        repo.update(conn, run_id, {"status": RunStatus.IN_PROGRESS.value, "started_at": now})
        audit.log(conn, user.id, "run.start", "run", run_id, {"parcels": len(stops)}, now)
    return detail(conn, user, run_id)


def close(conn: sqlite3.Connection, user: CurrentUser, run_id: int, data: RunCloseIn) -> dict[str, Any]:
    """End-of-day check of every parcel (business rule BR-07) and cash reconciliation (BR-08)."""
    with transaction(conn):
        run = _visible_run(conn, user, run_id)
        if run["status"] != RunStatus.IN_PROGRESS:
            raise ApiError(409, "RUN_NOT_IN_PROGRESS", "Seule une tournée en cours peut être clôturée.")
        stops = {s["parcel_id"]: s for s in repo.stops(conn, run_id)}
        outcomes = {o.parcel_id: o for o in data.stops}
        if len(outcomes) != len(data.stops):
            raise ApiError(422, "DUPLICATE_PARCELS", "Un colis est pointé deux fois.")
        unknown = sorted(set(outcomes) - set(stops))
        if unknown:
            raise ApiError(422, "UNKNOWN_PARCEL", "Des colis pointés n'appartiennent pas à cette tournée.", unknown)
        missing = [stops[pid]["tracking_code"] for pid in stops if pid not in outcomes]
        if missing:
            raise ApiError(
                422, "MISSING_POINTAGE", f"{len(missing)} colis non pointé(s) : chaque colis doit avoir un résultat.", missing
            )
        now = clock.now_str()
        expected = 0
        counts = {"delivered": 0, "failed": 0, "refused": 0, "auto_returned": 0}
        for parcel_id, outcome in outcomes.items():
            stop = stops[parcel_id]
            current = ParcelStatus(stop["status"])
            attempts = int(stop["attempts"])
            failure = outcome.failure_reason
            if outcome.outcome == StopOutcome.DELIVERED:
                target, reason = ParcelStatus.DELIVERED, None
            elif outcome.outcome == StopOutcome.REFUSED:
                target, reason = ParcelStatus.RETURNING, ReturnReason.REFUSED
            else:
                target, reason = ParcelStatus.FAILED_ATTEMPT, None
            try:
                check_transition(current, target, attempts=attempts, return_reason=reason)
            except TransitionError as err:
                raise ApiError(409, err.code, f"{stop['tracking_code']} : {err.message}") from err
            fields: dict[str, Any] = {"status": target.value, "current_run_id": None, "updated_at": now}
            note = None
            if target == ParcelStatus.DELIVERED:
                fields["delivered_at"] = now
                expected += int(stop["cod_amount_cents"])
                counts["delivered"] += 1
            elif target == ParcelStatus.RETURNING:
                fields.update(return_reason=ReturnReason.REFUSED.value, return_decided_at=now)
                counts["refused"] += 1
            else:
                counts["failed"] += 1
                note = FAILURE_REASON_LABELS[failure] if failure else None
            parcels_repo.update(conn, parcel_id, fields)
            parcels_repo.add_history(conn, parcel_id, current, target, reason.value if reason else None, note, user.id, now)
            repo.point_stop(conn, run_id, parcel_id, outcome.outcome.value, failure.value if failure else None, now)
            if target == ParcelStatus.FAILED_ATTEMPT and attempts >= MAX_ATTEMPTS and failure is not None:
                auto_reason = return_reason_after_failure(failure)
                parcels_repo.update(
                    conn,
                    parcel_id,
                    {"status": ParcelStatus.RETURNING.value, "return_reason": auto_reason.value, "return_decided_at": now},
                )
                parcels_repo.add_history(
                    conn, parcel_id, ParcelStatus.FAILED_ATTEMPT, ParcelStatus.RETURNING, auto_reason.value,
                    f"Retour automatique après {MAX_ATTEMPTS} tentatives", user.id, now,
                )
                counts["auto_returned"] += 1
        gap = data.declared_cash_cents - expected
        repo.update(
            conn,
            run_id,
            {
                "status": RunStatus.CLOSED.value,
                "closed_at": now,
                "closed_by": user.id,
                "expected_cash_cents": expected,
                "declared_cash_cents": data.declared_cash_cents,
                "cash_gap_cents": gap,
            },
        )
        audit.log(conn, user.id, "run.close", "run", run_id, {**counts, "cash_gap_cents": gap}, now)
    result = detail(conn, user, run_id)
    result["summary"] = {
        **counts,
        "expected_cash_cents": expected,
        "declared_cash_cents": data.declared_cash_cents,
        "cash_gap_cents": gap,
        "message": "Caisse conforme." if gap == 0 else f"Écart de caisse de {mad(gap)} à justifier.",
    }
    return result
