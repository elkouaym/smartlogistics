"""Parcel lifecycle: statuses, reasons and the transition rules (state machine)."""

from __future__ import annotations

from enum import StrEnum
from typing import Final


class ParcelStatus(StrEnum):
    CREATED = "CREATED"
    RECEIVED = "RECEIVED"
    ASSIGNED = "ASSIGNED"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    FAILED_ATTEMPT = "FAILED_ATTEMPT"
    DELIVERED = "DELIVERED"
    RETURNING = "RETURNING"
    RETURNED = "RETURNED"
    CANCELLED = "CANCELLED"


class ReturnReason(StrEnum):
    REFUSED = "REFUSED"
    UNREACHABLE = "UNREACHABLE"
    WRONG_ADDRESS = "WRONG_ADDRESS"
    SELLER_CANCELLED = "SELLER_CANCELLED"
    DAMAGED = "DAMAGED"
    OTHER = "OTHER"


class FailureReason(StrEnum):
    UNREACHABLE = "UNREACHABLE"
    POSTPONED = "POSTPONED"
    ABSENT = "ABSENT"
    WRONG_ADDRESS = "WRONG_ADDRESS"


class StopOutcome(StrEnum):
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    REFUSED = "REFUSED"


S = ParcelStatus
MAX_ATTEMPTS: Final = 3

STATUS_LABELS: Final[dict[ParcelStatus, str]] = {
    S.CREATED: "Enregistré",
    S.RECEIVED: "Reçu en agence",
    S.ASSIGNED: "Affecté",
    S.OUT_FOR_DELIVERY: "En livraison",
    S.FAILED_ATTEMPT: "Tentative échouée",
    S.DELIVERED: "Livré",
    S.RETURNING: "Retour en cours",
    S.RETURNED: "Retourné au vendeur",
    S.CANCELLED: "Annulé",
}

RETURN_REASON_LABELS: Final[dict[ReturnReason, str]] = {
    ReturnReason.REFUSED: "Refusé par le client",
    ReturnReason.UNREACHABLE: "Client injoignable (3 tentatives)",
    ReturnReason.WRONG_ADDRESS: "Adresse erronée",
    ReturnReason.SELLER_CANCELLED: "Annulé par le vendeur",
    ReturnReason.DAMAGED: "Colis endommagé",
    ReturnReason.OTHER: "Autre motif",
}

FAILURE_REASON_LABELS: Final[dict[FailureReason, str]] = {
    FailureReason.UNREACHABLE: "Client injoignable",
    FailureReason.POSTPONED: "Reporté par le client",
    FailureReason.ABSENT: "Client absent",
    FailureReason.WRONG_ADDRESS: "Adresse erronée",
}

OUTCOME_LABELS: Final[dict[StopOutcome, str]] = {
    StopOutcome.DELIVERED: "Livré",
    StopOutcome.FAILED: "Échec",
    StopOutcome.REFUSED: "Refusé",
}

TERMINAL: Final = frozenset({S.DELIVERED, S.RETURNED, S.CANCELLED})

ALLOWED_TRANSITIONS: Final[dict[ParcelStatus, frozenset[ParcelStatus]]] = {
    S.CREATED: frozenset({S.RECEIVED, S.CANCELLED}),
    S.RECEIVED: frozenset({S.ASSIGNED, S.RETURNING}),
    S.ASSIGNED: frozenset({S.OUT_FOR_DELIVERY, S.RECEIVED, S.FAILED_ATTEMPT}),
    S.OUT_FOR_DELIVERY: frozenset({S.DELIVERED, S.FAILED_ATTEMPT, S.RETURNING}),
    S.FAILED_ATTEMPT: frozenset({S.ASSIGNED, S.RETURNING}),
    S.RETURNING: frozenset({S.RETURNED}),
    S.DELIVERED: frozenset(),
    S.RETURNED: frozenset(),
    S.CANCELLED: frozenset(),
}

# Steps a user triggers directly. Assignment, departure and outcomes go through delivery runs
# so that run membership and cash reconciliation stay consistent (business rule BR-02).
MANUAL_TRANSITIONS: Final = frozenset(
    {
        (S.CREATED, S.RECEIVED),
        (S.CREATED, S.CANCELLED),
        (S.RECEIVED, S.RETURNING),
        (S.FAILED_ATTEMPT, S.RETURNING),
        (S.RETURNING, S.RETURNED),
    }
)

# Reasons that only make sense after at least one delivery attempt (business rule BR-04).
REASONS_NEEDING_ATTEMPT: Final = frozenset({ReturnReason.REFUSED, ReturnReason.UNREACHABLE})


class TransitionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def label(status: ParcelStatus | str) -> str:
    return STATUS_LABELS[ParcelStatus(status)]


def check_transition(
    current: ParcelStatus,
    target: ParcelStatus,
    *,
    attempts: int,
    return_reason: ReturnReason | None = None,
    manual: bool = False,
) -> None:
    """Raise :class:`TransitionError` when ``current → target`` breaks a business rule."""
    if current in TERMINAL:
        raise TransitionError("TERMINAL_STATUS", f"Le colis est déjà dans un état final ({label(current)}).")
    if target not in ALLOWED_TRANSITIONS[current]:
        raise TransitionError("INVALID_TRANSITION", f"Transition impossible : {label(current)} → {label(target)}.")
    if manual and (current, target) not in MANUAL_TRANSITIONS:
        raise TransitionError(
            "WORKFLOW_ONLY", "Cette étape passe par une tournée (affectation, départ ou pointage de fin de journée)."
        )
    if current == S.FAILED_ATTEMPT and target == S.ASSIGNED and attempts >= MAX_ATTEMPTS:
        raise TransitionError(
            "MAX_ATTEMPTS_REACHED", f"{MAX_ATTEMPTS} tentatives déjà effectuées : le colis doit être retourné."
        )
    if target == S.RETURNING:
        if return_reason is None:
            raise TransitionError("RETURN_REASON_REQUIRED", "Un motif de retour est obligatoire.")
        if return_reason in REASONS_NEEDING_ATTEMPT and attempts == 0:
            raise TransitionError(
                "REASON_NOT_APPLICABLE",
                f"« {RETURN_REASON_LABELS[return_reason]} » suppose au moins une tentative de livraison.",
            )


def allowed_manual_targets(current: ParcelStatus, attempts: int) -> list[ParcelStatus]:
    targets = []
    for target in sorted(ALLOWED_TRANSITIONS[current], key=list(ParcelStatus).index):
        if (current, target) in MANUAL_TRANSITIONS:
            targets.append(target)
    return targets


def outcome_of(status: ParcelStatus | str) -> str:
    """Cohort outcome used by the KPIs (see docs/kpi.md)."""
    value = ParcelStatus(status)
    if value == S.DELIVERED:
        return "DELIVERED"
    if value in (S.RETURNING, S.RETURNED):
        return "RETURN"
    if value in (S.CREATED, S.CANCELLED):
        return "EXCLUDED"
    return "OPEN"


def return_reason_after_failure(failure: FailureReason) -> ReturnReason:
    """Return reason used when the third attempt fails (business rule BR-03)."""
    return ReturnReason.WRONG_ADDRESS if failure == FailureReason.WRONG_ADDRESS else ReturnReason.UNREACHABLE
