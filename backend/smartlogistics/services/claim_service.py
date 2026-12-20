"""Claims with a 48-hour first-response target."""

from __future__ import annotations

import sqlite3
from datetime import timedelta
from typing import Any

from .. import clock
from ..schemas import ClaimCreateIn, ClaimQuery, ClaimTransitionIn
from ..auth import CurrentUser, can_access_agency, effective_agency
from ..db import transaction
from ..domain.catalog import (
    CLAIM_RESPONSE_HOURS,
    CLAIM_STATUS_LABELS,
    CLAIM_TRANSITIONS,
    CLAIM_TYPE_LABELS,
    ClaimStatus,
    ClaimType,
)
from ..domain.statuses import ParcelStatus
from ..errors import ApiError, not_found
from ..repositories import audit
from ..repositories import claims as repo
from ..repositories import parcels as parcels_repo
from .common import page_payload


def _dto(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "parcel": {"id": row["parcel_id"], "tracking_code": row["tracking_code"], "status": row["parcel_status"]},
        "agency": {"id": row["agency_id"], "name": row["agency_name"]},
        "courier_name": row["courier_name"],
        "type": row["type"],
        "type_label": CLAIM_TYPE_LABELS[ClaimType(row["type"])],
        "status": row["status"],
        "status_label": CLAIM_STATUS_LABELS[ClaimStatus(row["status"])],
        "description": row["description"],
        "resolution": row["resolution"],
        "opened_at": row["opened_at"],
        "response_due_at": row["response_due_at"],
        "first_response_at": row["first_response_at"],
        "closed_at": row["closed_at"],
        "created_by_name": row["created_by_name"],
        "overdue": bool(row["overdue"]),
        "allowed_transitions": [
            {"to": s.value, "label": CLAIM_STATUS_LABELS[s], "requires_resolution": s != ClaimStatus.IN_PROGRESS}
            for s in sorted(CLAIM_TRANSITIONS[ClaimStatus(row["status"])], key=list(ClaimStatus).index)
        ],
    }


def search(conn: sqlite3.Connection, user: CurrentUser, q: ClaimQuery) -> dict[str, Any]:
    agency_id = effective_agency(user, q.agency_id)
    now = clock.now_str()
    items, total = repo.search(
        conn,
        now=now,
        agency_id=agency_id,
        status=q.status,
        type_=q.type.value if q.type else None,
        overdue=q.overdue,
        page=q.page,
        page_size=q.page_size,
    )
    payload = page_payload([_dto(r) for r in items], total, q.page, q.page_size)
    payload["summary"] = repo.summary(conn, now=now, agency_id=agency_id)
    return payload


def create(conn: sqlite3.Connection, user: CurrentUser, data: ClaimCreateIn) -> dict[str, Any]:
    with transaction(conn):
        parcel = parcels_repo.get_by_tracking(conn, data.tracking_code)
        if parcel is None or not can_access_agency(user, parcel["agency_id"]):
            raise not_found("Colis")
        status = ParcelStatus(parcel["status"])
        if status in (ParcelStatus.CREATED, ParcelStatus.CANCELLED):
            raise ApiError(422, "PARCEL_NOT_HANDLED", "Ce colis n'a pas encore été pris en charge par l'agence.")
        if data.type == ClaimType.COD_DISPUTE and status != ParcelStatus.DELIVERED:
            raise ApiError(422, "COD_DISPUTE_NEEDS_DELIVERY", "Un litige d'encaissement ne concerne qu'un colis livré.")
        if repo.has_open(conn, parcel["id"], data.type.value):
            raise ApiError(409, "DUPLICATE_CLAIM", "Une réclamation de ce type est déjà ouverte pour ce colis.")
        opened = clock.now_local()
        claim_id = repo.insert(
            conn,
            parcel_id=parcel["id"],
            type_=data.type.value,
            description=data.description,
            opened_at=clock.fmt(opened),
            response_due_at=clock.fmt(opened + timedelta(hours=CLAIM_RESPONSE_HOURS)),
            user_id=user.id,
        )
        audit.log(conn, user.id, "claim.create", "claim", claim_id, {"type": data.type.value}, clock.fmt(opened))
    row = repo.get(conn, claim_id, clock.now_str())
    assert row is not None
    return _dto(row)


def transition(conn: sqlite3.Connection, user: CurrentUser, claim_id: int, data: ClaimTransitionIn) -> dict[str, Any]:
    with transaction(conn):
        now = clock.now_str()
        row = repo.get(conn, claim_id, now)
        if row is None or not can_access_agency(user, row["agency_id"]):
            raise not_found("Réclamation")
        current = ClaimStatus(row["status"])
        target = ClaimStatus(data.to_status)
        if target not in CLAIM_TRANSITIONS[current]:
            raise ApiError(
                409, "INVALID_TRANSITION",
                f"Transition impossible : {CLAIM_STATUS_LABELS[current]} → {CLAIM_STATUS_LABELS[target]}.",
            )
        fields: dict[str, Any] = {"status": target.value}
        if row["first_response_at"] is None:
            fields["first_response_at"] = now
        if target in (ClaimStatus.RESOLVED, ClaimStatus.REJECTED):
            if not data.resolution or len(data.resolution.strip()) < 5:
                raise ApiError(422, "RESOLUTION_REQUIRED", "Expliquez la résolution (5 caractères minimum).")
            fields.update(resolution=data.resolution.strip(), closed_at=now)
        repo.update(conn, claim_id, fields)
        audit.log(conn, user.id, "claim.transition", "claim", claim_id, {"from": current, "to": target}, now)
    updated = repo.get(conn, claim_id, clock.now_str())
    assert updated is not None
    return _dto(updated)
