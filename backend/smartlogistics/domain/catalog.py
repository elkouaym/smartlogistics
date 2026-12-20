"""Reference enumerations and their labels (claims, expenses, vehicles, roles of runs)."""

from __future__ import annotations

from enum import StrEnum
from typing import Final


class Vehicle(StrEnum):
    BIKE = "BIKE"
    SCOOTER = "SCOOTER"
    CAR = "CAR"
    VAN = "VAN"


VEHICLE_LABELS: Final = {Vehicle.BIKE: "Vélo", Vehicle.SCOOTER: "Scooter", Vehicle.CAR: "Voiture", Vehicle.VAN: "Fourgon"}
# Maximum parcels on one run (business rule BR-06).
VEHICLE_CAPACITY: Final = {Vehicle.BIKE: 25, Vehicle.SCOOTER: 40, Vehicle.CAR: 70, Vehicle.VAN: 120}


class RunStatus(StrEnum):
    PLANNED = "PLANNED"
    IN_PROGRESS = "IN_PROGRESS"
    CLOSED = "CLOSED"


RUN_STATUS_LABELS: Final = {RunStatus.PLANNED: "Planifiée", RunStatus.IN_PROGRESS: "En cours", RunStatus.CLOSED: "Clôturée"}


class ClaimType(StrEnum):
    DAMAGED = "DAMAGED"
    LATE = "LATE"
    COD_DISPUTE = "COD_DISPUTE"
    COURIER_BEHAVIOR = "COURIER_BEHAVIOR"
    LOST = "LOST"


CLAIM_TYPE_LABELS: Final = {
    ClaimType.DAMAGED: "Colis endommagé",
    ClaimType.LATE: "Retard de livraison",
    ClaimType.COD_DISPUTE: "Montant encaissé contesté",
    ClaimType.COURIER_BEHAVIOR: "Comportement du livreur",
    ClaimType.LOST: "Colis perdu",
}


class ClaimStatus(StrEnum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"


CLAIM_STATUS_LABELS: Final = {
    ClaimStatus.OPEN: "Ouverte",
    ClaimStatus.IN_PROGRESS: "En traitement",
    ClaimStatus.RESOLVED: "Résolue",
    ClaimStatus.REJECTED: "Rejetée",
}

CLAIM_TRANSITIONS: Final = {
    ClaimStatus.OPEN: frozenset({ClaimStatus.IN_PROGRESS, ClaimStatus.REJECTED}),
    ClaimStatus.IN_PROGRESS: frozenset({ClaimStatus.RESOLVED, ClaimStatus.REJECTED}),
    ClaimStatus.RESOLVED: frozenset(),
    ClaimStatus.REJECTED: frozenset(),
}

# First response expected within 48 hours (business rule BR-09).
CLAIM_RESPONSE_HOURS: Final = 48


class ExpenseCategory(StrEnum):
    SALARIES = "SALARIES"
    RENT = "RENT"
    FUEL = "FUEL"
    MAINTENANCE = "MAINTENANCE"
    PACKAGING = "PACKAGING"
    OTHER = "OTHER"


EXPENSE_CATEGORY_LABELS: Final = {
    ExpenseCategory.SALARIES: "Salaires",
    ExpenseCategory.RENT: "Loyer",
    ExpenseCategory.FUEL: "Carburant",
    ExpenseCategory.MAINTENANCE: "Entretien véhicules",
    ExpenseCategory.PACKAGING: "Emballage",
    ExpenseCategory.OTHER: "Autres frais",
}


def options(labels: dict[StrEnum, str]) -> list[dict[str, str]]:
    return [{"code": key.value, "label": value} for key, value in labels.items()]
