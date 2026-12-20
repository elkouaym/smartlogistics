"""Parcels: search, registration, CSV import, check-in and manual status changes."""

from __future__ import annotations

import csv
import io
import math
import re
import sqlite3
from typing import Any

from .. import clock
from ..schemas import ParcelCreateIn, ParcelQuery, TransitionIn
from ..auth import CurrentUser, can_access_agency, effective_agency
from ..db import transaction
from ..domain.statuses import (
    FAILURE_REASON_LABELS,
    RETURN_REASON_LABELS,
    STATUS_LABELS,
    FailureReason,
    ParcelStatus,
    ReturnReason,
    TransitionError,
    allowed_manual_targets,
    check_transition,
)
from ..errors import ApiError, not_found
from ..repositories import audit
from ..repositories import claims as claims_repo
from ..repositories import parcels as repo
from ..repositories import reference as ref
from ..repositories.parcels import ParcelFilters

CSV_COLUMNS = (
    "seller_name",
    "agency_code",
    "sector_name",
    "category_code",
    "recipient_name",
    "recipient_phone",
    "recipient_address",
    "cod_amount_mad",
)
CSV_MAX_ROWS = 2000
_PHONE = re.compile(r"^\+?[0-9][0-9 .-]{7,19}$")
_AMOUNT = re.compile(r"^\d{1,7}([.,]\d{1,2})?$")


def _status_label(status: str) -> str:
    return STATUS_LABELS[ParcelStatus(status)]


def _reason_label(reason: str | None) -> str | None:
    return RETURN_REASON_LABELS[ReturnReason(reason)] if reason else None


def summary(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "tracking_code": row["tracking_code"],
        "status": row["status"],
        "status_label": _status_label(row["status"]),
        "seller": {"id": row["seller_id"], "name": row["seller_name"]},
        "agency": {"id": row["agency_id"], "name": row["agency_name"]},
        "sector": {"id": row["sector_id"], "name": row["sector_name"]},
        "courier": {"id": row["courier_id"], "name": row["courier_name"]} if row["courier_id"] else None,
        "category": {"code": row["category_code"], "label": row["category_label"]},
        "recipient_name": row["recipient_name"],
        "cod_amount_cents": row["cod_amount_cents"],
        "attempts": row["attempts"],
        "return_reason": row["return_reason"],
        "return_reason_label": _reason_label(row["return_reason"]),
        "created_at": row["created_at"],
        "received_at": row["received_at"],
        "updated_at": row["updated_at"],
    }


def _detail(row: dict[str, Any]) -> dict[str, Any]:
    return {
        **summary(row),
        "recipient_phone": row["recipient_phone"],
        "recipient_address": row["recipient_address"],
        "delivery_fee_cents": row["delivery_fee_cents"],
        "return_fee_cents": row["return_fee_cents"],
        "delivered_at": row["delivered_at"],
        "return_decided_at": row["return_decided_at"],
        "returned_at": row["returned_at"],
        "anonymized_at": row["anonymized_at"],
        "current_run_id": row["current_run_id"],
    }


def _visible(conn: sqlite3.Connection, user: CurrentUser, parcel_id: int) -> dict[str, Any]:
    row = repo.get(conn, parcel_id)
    if row is None or not can_access_agency(user, row["agency_id"]):
        raise not_found("Colis")
    return row


def search(conn: sqlite3.Connection, user: CurrentUser, q: ParcelQuery) -> dict[str, Any]:
    agency_id = effective_agency(user, q.agency_id)
    statuses = [s.strip().upper() for s in (q.status or "").split(",") if s.strip()]
    invalid = [s for s in statuses if s not in ParcelStatus.__members__]
    if invalid:
        raise ApiError(422, "INVALID_STATUS", f"Statut inconnu : {', '.join(invalid)}.")
    filters = ParcelFilters(
        agency_id=agency_id,
        statuses=statuses,
        sector_id=q.sector_id,
        seller_id=q.seller_id,
        courier_id=q.courier_id,
        category=q.category,
        date_from=q.date_from,
        date_to=q.date_to,
        q=q.q,
    )
    items, total = repo.search(conn, filters, q.sort, q.order, q.page, q.page_size)
    return {
        "items": [summary(r) for r in items],
        "page": q.page,
        "page_size": q.page_size,
        "total": total,
        "total_pages": max(1, math.ceil(total / q.page_size)),
    }


def detail(conn: sqlite3.Connection, user: CurrentUser, parcel_id: int) -> dict[str, Any]:
    row = _visible(conn, user, parcel_id)
    now = clock.now_str()
    status = ParcelStatus(row["status"])
    history = [
        {
            **h,
            "from_label": _status_label(h["from_status"]) if h["from_status"] else None,
            "to_label": _status_label(h["to_status"]),
        }
        for h in repo.history(conn, parcel_id)
    ]
    stops = [
        {**s, "failure_reason_label": FAILURE_REASON_LABELS[FailureReason(s["failure_reason"])] if s["failure_reason"] else None}
        for s in repo.stops(conn, parcel_id)
    ]
    claims = [
        {"id": c["id"], "type": c["type"], "status": c["status"], "opened_at": c["opened_at"], "overdue": bool(c["overdue"])}
        for c in claims_repo.for_parcel(conn, parcel_id, now)
    ]
    transitions = [
        {"to": t.value, "label": STATUS_LABELS[t], "requires_reason": t == ParcelStatus.RETURNING}
        for t in allowed_manual_targets(status, row["attempts"])
    ]
    return {"parcel": _detail(row), "history": history, "stops": stops, "claims": claims, "allowed_transitions": transitions}


def create(conn: sqlite3.Connection, user: CurrentUser, data: ParcelCreateIn) -> dict[str, Any]:
    sector = ref.sector(conn, data.sector_id)
    if sector is None:
        raise ApiError(422, "UNKNOWN_SECTOR", "Secteur inconnu.")
    if not can_access_agency(user, sector["agency_id"]):
        raise ApiError(403, "FORBIDDEN_SCOPE", "Ce secteur dépend d'une autre agence.")
    seller = ref.seller(conn, data.seller_id)
    if seller is None or not seller["is_active"]:
        raise ApiError(422, "UNKNOWN_SELLER", "Vendeur inconnu ou inactif.")
    if ref.category(conn, data.category_code) is None:
        raise ApiError(422, "UNKNOWN_CATEGORY", "Catégorie inconnue.")
    now_dt = clock.now_local()
    now = clock.fmt(now_dt)
    with transaction(conn):
        code = repo.next_tracking_code(conn, now_dt)
        parcel_id = repo.insert(
            conn,
            {
                "tracking_code": code,
                "seller_id": seller["id"],
                "agency_id": sector["agency_id"],
                "sector_id": sector["id"],
                "category_code": data.category_code,
                "recipient_name": data.recipient_name,
                "recipient_phone": data.recipient_phone,
                "recipient_address": data.recipient_address,
                "cod_amount_cents": data.cod_amount_cents,
                "delivery_fee_cents": seller["delivery_fee_cents"],
                "return_fee_cents": seller["return_fee_cents"],
                "status": ParcelStatus.CREATED.value,
                "created_at": now,
                "updated_at": now,
            },
        )
        repo.add_history(conn, parcel_id, None, ParcelStatus.CREATED, None, "Colis enregistré", user.id, now)
        audit.log(conn, user.id, "parcel.create", "parcel", parcel_id, {"tracking_code": code}, now)
    return detail(conn, user, parcel_id)


def transition(conn: sqlite3.Connection, user: CurrentUser, parcel_id: int, data: TransitionIn) -> dict[str, Any]:
    with transaction(conn):
        row = _visible(conn, user, parcel_id)
        current = ParcelStatus(row["status"])
        target = data.to_status
        try:
            check_transition(current, target, attempts=row["attempts"], return_reason=data.return_reason, manual=True)
        except TransitionError as err:
            raise ApiError(409, err.code, err.message) from err
        now = clock.now_str()
        fields: dict[str, Any] = {"status": target.value, "updated_at": now}
        if target == ParcelStatus.RECEIVED:
            fields["received_at"] = now
        elif target == ParcelStatus.RETURNING:
            fields.update(return_reason=data.return_reason, return_decided_at=now, current_run_id=None)
        elif target == ParcelStatus.RETURNED:
            fields["returned_at"] = now
        repo.update(conn, parcel_id, fields)
        reason = data.return_reason.value if data.return_reason else None
        repo.add_history(conn, parcel_id, current, target, reason, data.note, user.id, now)
        audit.log(conn, user.id, "parcel.transition", "parcel", parcel_id, {"from": current, "to": target}, now)
    return detail(conn, user, parcel_id)


def receive_batch(conn: sqlite3.Connection, user: CurrentUser, codes: list[str]) -> dict[str, Any]:
    """Check-in at the agency (pointage d'arrivée) from scanned or pasted tracking codes."""
    received: list[str] = []
    errors: list[dict[str, str]] = []
    seen: set[str] = set()
    now = clock.now_str()
    with transaction(conn):
        for raw in codes:
            code = raw.strip().upper()
            if not code:
                continue
            if code in seen:
                errors.append({"tracking_code": code, "message": "Code en double dans la liste."})
                continue
            seen.add(code)
            row = repo.get_by_tracking(conn, code)
            if row is None or not can_access_agency(user, row["agency_id"]):
                errors.append({"tracking_code": code, "message": "Colis introuvable dans votre agence."})
                continue
            if row["status"] != ParcelStatus.CREATED:
                errors.append({"tracking_code": code, "message": f"Déjà traité (statut : {_status_label(row['status'])})."})
                continue
            repo.update(conn, row["id"], {"status": ParcelStatus.RECEIVED.value, "received_at": now, "updated_at": now})
            repo.add_history(conn, row["id"], ParcelStatus.CREATED, ParcelStatus.RECEIVED, None, "Pointage d'arrivée", user.id, now)
            received.append(code)
        if received:
            audit.log(conn, user.id, "parcel.receive_batch", "parcel", None, {"count": len(received)}, now)
    return {"received": received, "errors": errors}


def _parse_amount(text: str) -> int | None:
    value = text.strip().replace(" ", "")
    if not _AMOUNT.match(value):
        return None
    return round(float(value.replace(",", ".")) * 100)


def import_csv(conn: sqlite3.Connection, user: CurrentUser, raw: bytes) -> dict[str, Any]:
    """Validate the whole file first; write nothing if any line is invalid (all-or-nothing)."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as err:
        raise ApiError(422, "INVALID_ENCODING", "Le fichier doit être encodé en UTF-8.") from err
    first_line = text.split("\n", 1)[0]
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    header = [h.strip() for h in (reader.fieldnames or [])]
    missing = [c for c in CSV_COLUMNS if c not in header]
    if missing:
        raise ApiError(422, "MISSING_COLUMNS", f"Colonnes manquantes : {', '.join(missing)}.", {"expected": list(CSV_COLUMNS)})
    lines = [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in reader]
    if not lines:
        raise ApiError(422, "EMPTY_FILE", "Le fichier ne contient aucune ligne de colis.")
    if len(lines) > CSV_MAX_ROWS:
        raise ApiError(422, "TOO_MANY_ROWS", f"{CSV_MAX_ROWS} lignes maximum par fichier.")

    sellers = {s["name"].lower(): s for s in ref.sellers(conn)}
    agencies = {a["code"].upper(): a for a in ref.agencies(conn)}
    sectors = {(s["agency_id"], s["name"].lower()): s for s in ref.sectors(conn)}
    categories = {c["code"] for c in ref.categories(conn)}
    errors: list[dict[str, Any]] = []
    valid: list[dict[str, Any]] = []
    for number, line in enumerate(lines, start=2):  # line 1 is the header
        def fail(field: str, message: str, number: int = number) -> None:
            errors.append({"line": number, "field": field, "message": message})

        before = len(errors)
        seller = sellers.get(line["seller_name"].lower())
        if seller is None or not seller["is_active"]:
            fail("seller_name", "Vendeur inconnu ou inactif.")
        agency = agencies.get(line["agency_code"].upper())
        sector = None
        if agency is None:
            fail("agency_code", "Code agence inconnu.")
        elif not can_access_agency(user, agency["id"]):
            fail("agency_code", "Agence hors de votre périmètre.")
        else:
            sector = sectors.get((agency["id"], line["sector_name"].lower()))
            if sector is None:
                fail("sector_name", "Secteur inconnu pour cette agence.")
        if line["category_code"].upper() not in categories:
            fail("category_code", "Catégorie inconnue.")
        if not 2 <= len(line["recipient_name"]) <= 80:
            fail("recipient_name", "Nom du destinataire : 2 à 80 caractères.")
        if not _PHONE.match(line["recipient_phone"]):
            fail("recipient_phone", "Téléphone invalide.")
        if not 5 <= len(line["recipient_address"]) <= 200:
            fail("recipient_address", "Adresse : 5 à 200 caractères.")
        amount = _parse_amount(line["cod_amount_mad"])
        if amount is None:
            fail("cod_amount_mad", "Montant invalide (exemple : 249,90).")
        if len(errors) == before and seller and sector and amount is not None:
            valid.append({"seller": seller, "sector": sector, "line": line, "amount": amount})

    if errors:
        raise ApiError(
            422,
            "IMPORT_REJECTED",
            f"{len(errors)} erreur(s) détectée(s) : aucun colis n'a été importé.",
            errors[:200],
        )
    now_dt = clock.now_local()
    now = clock.fmt(now_dt)
    codes: list[str] = []
    with transaction(conn):
        for item in valid:
            code = repo.next_tracking_code(conn, now_dt)
            parcel_id = repo.insert(
                conn,
                {
                    "tracking_code": code,
                    "seller_id": item["seller"]["id"],
                    "agency_id": item["sector"]["agency_id"],
                    "sector_id": item["sector"]["id"],
                    "category_code": item["line"]["category_code"].upper(),
                    "recipient_name": item["line"]["recipient_name"],
                    "recipient_phone": item["line"]["recipient_phone"],
                    "recipient_address": item["line"]["recipient_address"],
                    "cod_amount_cents": item["amount"],
                    "delivery_fee_cents": item["seller"]["delivery_fee_cents"],
                    "return_fee_cents": item["seller"]["return_fee_cents"],
                    "status": ParcelStatus.CREATED.value,
                    "created_at": now,
                    "updated_at": now,
                },
            )
            repo.add_history(conn, parcel_id, None, ParcelStatus.CREATED, None, "Import CSV", user.id, now)
            codes.append(code)
        audit.log(conn, user.id, "parcel.import_csv", "parcel", None, {"count": len(codes)}, now)
    return {"created": len(codes), "tracking_codes": codes}


CSV_TEMPLATE = (
    ";".join(CSV_COLUMNS)
    + "\nAtelier Lina;CAS-C;Maârif;MODE;Client Exemple;+212 000 000 001;Rue 12, Maârif, Casablanca;249,90\n"
)
