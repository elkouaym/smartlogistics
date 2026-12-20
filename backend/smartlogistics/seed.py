"""Synthetic, reproducible demo dataset.

Everything here is fictional. Agencies use real district names (public geography), but every
courier, seller, recipient, address and amount is invented, and phone numbers use the
non-dialable prefix ``+212 000``. Same seed and anchor date → same database.

Return probabilities follow a logistic model:
    logit(p) = BASE + seller effect + district effect + category effect + courier effect + 0.12·ln(COD / 300 DH)

Two patterns are planted on purpose so that the return-attribution analysis has something to find:
* **Karim T.** (Casablanca Centre) has a genuine excess of returns (+0.8 on the logit scale) on every
  kind of parcel → expected verdict ``EXCESS_NOT_EXPLAINED``.
* **Hamza B.** (Casablanca Est) is the primary courier of the two districts with the most refusals
  and receives many parcels from *Nour Gadgets*, a seller with poor order confirmation, but has no
  courier effect of his own → expected verdict ``EXPLAINED_BY_MIX``.
* **Omar K.** (Rabat) hands in less cash than expected on a few days → cash-gap alerts.
"""

from __future__ import annotations

import math
import random
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

from .domain.statuses import FAILURE_REASON_LABELS, MAX_ATTEMPTS, FailureReason
from .security import hash_password

HISTORY_DAYS = 90
NOW_TIME = time(15, 0)
BASE_LOGIT = -2.0
WEEKDAY_VOLUME = 300  # parcels received per weekday across the network

CATEGORIES: list[tuple[str, str, tuple[int, int], float]] = [
    ("MODE", "Mode & accessoires", (150, 600), 0.10),
    ("BEAUTE", "Beauté & cosmétique", (90, 400), 0.15),
    ("HIGHTECH", "High-tech", (250, 2500), 0.20),
    ("MAISON", "Maison & déco", (120, 900), 0.0),
    ("ENFANT", "Enfants & puériculture", (100, 500), -0.05),
    ("SPORT", "Sport & loisirs", (150, 800), 0.0),
    ("LIVRES", "Livres & papeterie", (60, 250), -0.35),
    ("EPICERIE", "Épicerie fine", (80, 350), -0.25),
]

# code, name, city, districts, volume share, delivery fee (DH), monthly rent (DH)
AGENCIES: list[tuple[str, str, str, list[str], float, int, int]] = [
    ("CAS-C", "Casablanca Centre", "Casablanca",
     ["Maârif", "Gauthier", "Bourgogne", "Racine", "Derb Sultan", "Belvédère"], 0.27, 30, 14_000),
    ("CAS-E", "Casablanca Est", "Casablanca",
     ["Aïn Sebaâ", "Sidi Moumen", "Hay Mohammadi", "Bernoussi", "Moulay Rachid", "Ben M'Sick"], 0.25, 30, 11_000),
    ("RAB", "Rabat", "Rabat",
     ["Agdal", "Hassan", "Hay Riad", "Yacoub El Mansour", "Akkari", "Souissi"], 0.18, 35, 10_000),
    ("MAR", "Marrakech", "Marrakech",
     ["Guéliz", "Médina", "Daoudiate", "Massira", "Sidi Youssef Ben Ali", "Hivernage"], 0.15, 35, 9_000),
    ("TNG", "Tanger", "Tanger",
     ["Centre-ville", "Malabata", "Beni Makada", "Mesnana", "Boukhalef", "Iberia"], 0.15, 38, 8_500),
]

DISTRICT_EFFECT: dict[str, float] = {
    "Sidi Moumen": 0.60, "Ben M'Sick": 0.50, "Moulay Rachid": 0.25, "Beni Makada": 0.45,
    "Sidi Youssef Ben Ali": 0.40, "Derb Sultan": 0.10, "Gauthier": -0.35, "Hay Riad": -0.35,
    "Souissi": -0.40, "Guéliz": -0.25, "Agdal": -0.20, "Iberia": -0.15, "Hivernage": -0.30,
}

# agency code → couriers: name, vehicle, courier effect, primary districts, backup districts
COURIERS: dict[str, list[tuple[str, str, float, list[int], list[int]]]] = {
    "CAS-C": [("Karim T.", "SCOOTER", 0.80, [2, 3], [0]), ("Youssef A.", "SCOOTER", 0.0, [0, 1], [3]),
              ("Salma R.", "SCOOTER", -0.05, [4], [5, 2]), ("Anas E.", "CAR", 0.05, [5], [1, 4])],
    "CAS-E": [("Hamza B.", "SCOOTER", 0.0, [1, 5], [4]), ("Imane L.", "SCOOTER", 0.0, [0, 2], [1]),
              ("Mehdi S.", "CAR", 0.0, [3], [5, 0]), ("Ayoub H.", "SCOOTER", -0.05, [4], [2, 3])],
    "RAB": [("Omar K.", "CAR", 0.05, [0, 5], [2]), ("Reda F.", "SCOOTER", 0.0, [1], [3, 0]),
            ("Nabil O.", "SCOOTER", -0.10, [2, 3], [4]), ("Zakaria M.", "SCOOTER", 0.10, [4], [1, 5])],
    "MAR": [("Hicham D.", "SCOOTER", 0.0, [0, 5], [1]), ("Badr J.", "SCOOTER", 0.15, [1, 4], [3]),
            ("Ilyas R.", "BIKE", -0.05, [2], [0, 4]), ("Khalid N.", "CAR", 0.0, [3], [2, 5])],
    "TNG": [("Yassine G.", "SCOOTER", 0.0, [0, 5], [2]), ("Soufiane B.", "SCOOTER", 0.10, [2, 3], [4]),
            ("Amine T.", "CAR", -0.05, [1], [0, 3]), ("Walid E.", "VAN", 0.0, [4], [1, 5])],
}

# name, city, main category, seller effect, volume weight, return fee (DH)
SELLERS: list[tuple[str, str, str, float, float, int]] = [
    ("Nour Gadgets", "Casablanca", "HIGHTECH", 0.95, 3.0, 15),
    ("Maison Safran", "Fès", "MAISON", -0.20, 2.0, 12),
    ("Atelier Lina", "Casablanca", "MODE", 0.0, 4.0, 12),
    ("Glam Beauté Express", "Casablanca", "BEAUTE", 0.60, 3.0, 12),
    ("Zellige Déco", "Marrakech", "MAISON", -0.10, 2.0, 12),
    ("Sport Medina", "Rabat", "SPORT", 0.0, 2.0, 12),
    ("Bébé Bonheur", "Casablanca", "ENFANT", -0.20, 2.0, 12),
    ("Librairie Les Cèdres", "Rabat", "LIVRES", -0.30, 1.5, 10),
    ("Pixel Souk", "Casablanca", "HIGHTECH", 0.30, 2.0, 15),
    ("Argania Naturel", "Agadir", "BEAUTE", -0.10, 2.0, 12),
    ("Mode Kenza", "Tanger", "MODE", 0.20, 3.0, 12),
    ("Dar Couture", "Fès", "MODE", 0.0, 2.0, 12),
    ("Volt Market", "Casablanca", "HIGHTECH", 0.20, 2.0, 15),
    ("Les Délices d'Amina", "Casablanca", "EPICERIE", -0.30, 1.5, 10),
    ("Petit Explorateur", "Rabat", "ENFANT", -0.10, 1.5, 12),
    ("Urban Sneakers", "Casablanca", "MODE", 0.40, 3.0, 12),
    ("Cuisine & Co Atlas", "Marrakech", "MAISON", 0.0, 1.5, 12),
    ("Équipe Forme", "Tanger", "SPORT", 0.10, 1.5, 12),
    ("Parfums d'Orient", "Casablanca", "BEAUTE", 0.20, 2.0, 12),
    ("Bijoux Yasmine", "Rabat", "MODE", 0.10, 2.0, 12),
    ("Smart Home Lab", "Casablanca", "HIGHTECH", 0.10, 1.5, 15),
    ("Tapis Berbère en Ligne", "Marrakech", "MAISON", -0.20, 1.0, 12),
    ("Mini Mode Kids", "Casablanca", "ENFANT", 0.0, 1.5, 12),
    ("Cahiers & Stylos", "Fès", "LIVRES", -0.40, 1.0, 10),
    ("Terroir du Nord", "Tanger", "EPICERIE", -0.20, 1.0, 10),
    ("Accessoires Mobile 212", "Casablanca", "HIGHTECH", 0.50, 2.5, 15),
    ("Caftan Prestige", "Marrakech", "MODE", 0.0, 1.5, 12),
    ("Secrets de Hammam", "Marrakech", "BEAUTE", 0.0, 1.5, 12),
    ("Rando Atlas Équipement", "Marrakech", "SPORT", -0.10, 1.0, 12),
    ("Déco Lumière", "Rabat", "MAISON", 0.10, 1.5, 12),
    ("Promo Flash Market", "Casablanca", "HIGHTECH", 0.80, 2.0, 15),
    ("Jouets Arc-en-ciel", "Tanger", "ENFANT", 0.0, 1.0, 12),
    ("Sacs & Cuir de Fès", "Fès", "MODE", -0.10, 1.5, 12),
    ("BioVert Cosmétique", "Rabat", "BEAUTE", -0.20, 1.0, 12),
    ("Café Torréfié Kasbah", "Casablanca", "EPICERIE", -0.10, 1.0, 10),
    ("Gaming Corner", "Rabat", "HIGHTECH", 0.30, 1.5, 15),
]
# Nour Gadgets sells mostly in the east of Casablanca, especially in two districts.
SELLER_AGENCY_AFFINITY = {("Nour Gadgets", "CAS-E"): 4.0}
SELLER_DISTRICT_AFFINITY = {("Nour Gadgets", "Sidi Moumen"): 3.0, ("Nour Gadgets", "Ben M'Sick"): 3.0}
CASH_GAP_COURIER = "Omar K."

FIRST_NAMES = [
    "Amina", "Fatima Zahra", "Khadija", "Salma", "Hiba", "Nadia", "Yasmine", "Sara", "Meryem", "Imane",
    "Houda", "Laila", "Rania", "Asmae", "Ikram", "Mohamed", "Ahmed", "Youssef", "Hamza", "Omar",
    "Mehdi", "Anas", "Bilal", "Karim", "Rachid", "Hassan", "Adil", "Yassine", "Ismail", "Othmane",
]
STREETS = ["des Orangers", "des Écoles", "Al Amal", "des Palmiers", "du Marché", "des Jasmins", "Al Wahda", "des Figuiers"]

# Cosmetic address styles (Moroccan formats). Generated from a separate generator so that the main
# random stream, and therefore every figure of the dataset, stays identical.
ROAD_NAMES = ["Mohammed V", "Hassan II", "Al Massira", "Ibn Batouta", "Al Qods", "Allal Ben Abdellah", "Moulay Youssef",
              "Oum Rabii", "Ibn Sina", "Al Inbiaât", "Annakhil", "Al Yassamine", "Abou Bakr Seddik", "Al Fida"]
RESIDENCES = ["Al Andalous", "Les Jardins", "Yasmine", "Al Manar", "Anfa Park", "Les Palmiers", "Nakhil", "Al Wifaq", "Riad Salam"]
LOTISSEMENTS = ["Al Massira", "Al Amal", "Al Houda", "Attaqadoum", "Al Wifaq", "Oulfa", "Al Fath"]
OLD_TOWN = {"Médina", "Derb Sultan", "Hassan", "Centre-ville"}


def cosmetic_address(parcel_id: int, district: str) -> str:
    r = random.Random(f"address-{parcel_id}")
    road = r.choice(ROAD_NAMES)
    number = r.randint(2, 96)
    if district in OLD_TOWN:
        return f"Derb {road}, n° {number}, rue {r.randint(1, 40)}, {district}"
    style = r.random()
    if style < 0.40:
        return f"Résidence {r.choice(RESIDENCES)}, imm. {r.randint(1, 12)}, appt {r.randint(1, 24)}, bd {road}, {district}"
    if style < 0.70:
        return f"{number}, rue {road}, {district}"
    if style < 0.90:
        return f"Lot. {r.choice(LOTISSEMENTS)}, n° {r.randint(1, 320)}, {district}"
    return f"{number}, avenue {road}, étage {r.randint(1, 5)}, {district}"


def cosmetic_phone(raw: int) -> str:
    digits = f"{raw:06d}"
    return f"+212 000 {digits[:3]} {digits[3:]}"
FAILURE_WEIGHTS = [(FailureReason.UNREACHABLE, 0.45), (FailureReason.POSTPONED, 0.30), (FailureReason.ABSENT, 0.25)]
CLAIM_TEXTS = {
    "LATE": ("Le client signale un retard de plusieurs jours.", "Client recontacté, livraison replanifiée en priorité."),
    "DAMAGED": ("Emballage abîmé à la réception, produit rayé.", "Constat transmis au vendeur, prise en charge du remplacement."),
    "COD_DISPUTE": ("Le client conteste le montant encaissé.", "Vérification du bon de livraison : montant conforme, client informé."),
    "COURIER_BEHAVIOR": ("Le client se plaint de l'attitude du livreur au téléphone.", "Échange avec le livreur, rappel des consignes d'accueil."),
    "LOST": ("Colis introuvable selon le vendeur.", "Colis retrouvé en zone de retour, remis au vendeur."),
}
VEHICLE_FUEL_DH = {"BIKE": 0.0, "SCOOTER": 2.5, "CAR": 5.0, "VAN": 7.0}


@dataclass
class Courier:
    id: int
    agency_id: int
    name: str
    vehicle: str
    effect: float
    primary: list[int] = field(default_factory=list)
    backup: list[int] = field(default_factory=list)


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def _fmt(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _next_working_day(day: date) -> date:
    day += timedelta(days=1)
    return day + timedelta(days=1) if day.weekday() == 6 else day


def _at(day: date, rng: random.Random, start: tuple[int, int], end: tuple[int, int]) -> datetime:
    low = start[0] * 60 + start[1]
    high = end[0] * 60 + end[1]
    minutes = rng.randint(low, high)
    return datetime.combine(day, time(minutes // 60, minutes % 60, rng.randint(0, 59)))


def _weighted(rng: random.Random, items: list[Any], weights: list[float]) -> Any:
    return rng.choices(items, weights=weights, k=1)[0]


def seed_database(conn: sqlite3.Connection, *, anchor: date, password: str, seed: int = 42) -> dict[str, int]:
    """Fill an empty, migrated database. Returns row counts per table."""
    if conn.execute("SELECT COUNT(*) FROM parcels").fetchone()[0]:
        raise RuntimeError("Database already contains parcels; reset it before seeding.")
    rng = random.Random(seed)
    now = datetime.combine(anchor, NOW_TIME)
    start_day = anchor - timedelta(days=HISTORY_DAYS - 1)
    created = _fmt(datetime.combine(start_day - timedelta(days=200), time(9, 0)))

    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.executemany("INSERT INTO categories (code, label) VALUES (?, ?)", [(c[0], c[1]) for c in CATEGORIES])
        category_info = {c[0]: c for c in CATEGORIES}

        agency_ids: dict[str, int] = {}
        districts: dict[int, list[tuple[int, str]]] = {}
        sector_id = 0
        for index, (code, name, city, sector_names, _share, _fee, _rent) in enumerate(AGENCIES, start=1):
            conn.execute("INSERT INTO agencies (id, code, name, city, created_at) VALUES (?, ?, ?, ?, ?)",
                         (index, code, name, city, created))
            agency_ids[code] = index
            districts[index] = []
            for sector_name in sector_names:
                sector_id += 1
                conn.execute("INSERT INTO sectors (id, agency_id, name) VALUES (?, ?, ?)", (sector_id, index, sector_name))
                districts[index].append((sector_id, sector_name))

        couriers: dict[str, list[Courier]] = {}
        courier_by_id: dict[int, Courier] = {}
        courier_id = 0
        for code, specs in COURIERS.items():
            agency_id = agency_ids[code]
            couriers[code] = []
            for name, vehicle, effect, primary, backup in specs:
                courier_id += 1
                hired = (start_day - timedelta(days=rng.randint(120, 900))).isoformat()
                conn.execute(
                    "INSERT INTO couriers (id, agency_id, display_name, vehicle, is_active, hired_on) VALUES (?, ?, ?, ?, 1, ?)",
                    (courier_id, agency_id, name, vehicle, hired),
                )
                courier = Courier(courier_id, agency_id, name, vehicle, effect,
                                  [districts[agency_id][i][0] for i in primary], [districts[agency_id][i][0] for i in backup])
                for sid in courier.primary:
                    conn.execute("INSERT INTO courier_sectors (courier_id, sector_id, priority) VALUES (?, ?, 1)", (courier_id, sid))
                for sid in courier.backup:
                    conn.execute("INSERT INTO courier_sectors (courier_id, sector_id, priority) VALUES (?, ?, 2)", (courier_id, sid))
                couriers[code].append(courier)
                courier_by_id[courier_id] = courier

        sellers: list[dict[str, Any]] = []
        for index, (name, city, category, effect, weight, return_fee) in enumerate(SELLERS, start=1):
            delivery_fee = 30 if city == "Casablanca" else 35
            conn.execute(
                """INSERT INTO sellers (id, name, city, main_category, delivery_fee_cents, return_fee_cents, is_active, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, 1, ?)""",
                (index, name, city, category, delivery_fee * 100, return_fee * 100, created),
            )
            sellers.append({"id": index, "name": name, "category": category, "effect": effect, "weight": weight,
                            "delivery_fee": delivery_fee * 100, "return_fee": return_fee * 100})

        users: list[tuple[str, str, str, int | None]] = [
            ("admin@smartlogistics.example", "Direction réseau (démo)", "ADMIN", None),
            ("manager.casa@smartlogistics.example", "Chef d'agence Casablanca Centre (démo)", "MANAGER", agency_ids["CAS-C"]),
            ("dispatch.casa@smartlogistics.example", "Dispatcher Casablanca Centre (démo)", "DISPATCHER", agency_ids["CAS-C"]),
            ("manager.rabat@smartlogistics.example", "Chef d'agence Rabat (démo)", "MANAGER", agency_ids["RAB"]),
        ]
        for email, full_name, role, user_agency in users:
            conn.execute(
                "INSERT INTO users (email, full_name, role, agency_id, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (email, full_name, role, user_agency, hash_password(password), created),
            )

        district_weights = {sid: rng.uniform(0.7, 1.3) for agency in districts.values() for sid, _ in agency}
        parcels: list[tuple[Any, ...]] = []
        history: list[tuple[Any, ...]] = []
        stops: list[dict[str, Any]] = []
        runs: dict[tuple[int, date], dict[str, Any]] = {}
        claim_candidates: list[dict[str, Any]] = []
        sequence: dict[str, int] = defaultdict(int)
        parcel_id = 0

        def run_for(courier: Courier, day: date) -> dict[str, Any]:
            key = (courier.id, day)
            if key not in runs:
                runs[key] = {"id": len(runs) + 1, "courier": courier, "day": day, "cash": 0}
            return runs[key]

        for offset in range(HISTORY_DAYS):
            day = start_day + timedelta(days=offset)
            factor = {5: 0.8, 6: 0.25}.get(day.weekday(), 1.0)
            if 21 <= (anchor - day).days <= 24:
                factor *= 1.4  # promotion week
            for code, _name, _city, _sectors, share, _fee, _rent in AGENCIES:
                agency_id = agency_ids[code]
                lam = WEEKDAY_VOLUME * share * factor
                count = max(0, round(rng.gauss(lam, math.sqrt(lam))))
                seller_weights = [s["weight"] * SELLER_AGENCY_AFFINITY.get((s["name"], code), 0.85) for s in sellers]
                for _ in range(count):
                    created_at = _at(day, rng, (8, 0), (17, 30))
                    if created_at > now:
                        continue
                    parcel_id += 1
                    seller = _weighted(rng, sellers, seller_weights)
                    agency_districts = districts[agency_id]
                    weights = [district_weights[sid] * SELLER_DISTRICT_AFFINITY.get((seller["name"], dname), 1.0)
                               for sid, dname in agency_districts]
                    sid, dname = _weighted(rng, agency_districts, weights)
                    category = seller["category"] if rng.random() < 0.85 else rng.choice(CATEGORIES)[0]
                    low, high = category_info[category][2]
                    cod = round(rng.uniform(low, high)) * 100 - (10 if rng.random() < 0.4 else 0)
                    roll = rng.random()
                    primary_couriers = [c for c in couriers[code] if sid in c.primary]
                    backup_couriers = [c for c in couriers[code] if sid in c.backup]
                    if roll < 0.70 and primary_couriers:
                        courier = rng.choice(primary_couriers)
                    elif roll < 0.95 and backup_couriers:
                        courier = rng.choice(backup_couriers)
                    else:
                        courier = rng.choice(couriers[code])
                    logit = (BASE_LOGIT + seller["effect"] + DISTRICT_EFFECT.get(dname, 0.0)
                             + category_info[category][3] + courier.effect + 0.12 * math.log(max(cod, 1000) / 30_000))
                    p_return = _sigmoid(logit)

                    sequence[f"{created_at:%y%m}"] += 1
                    tracking = f"SL{created_at:%y%m}-{sequence[f'{created_at:%y%m}']:05d}"
                    recipient = f"{rng.choice(FIRST_NAMES)} {chr(rng.randint(65, 90))}."
                    phone = cosmetic_phone(rng.randint(100000, 999999))
                    rng.randint(1, 180), rng.choice(STREETS)  # keep the main random stream unchanged
                    address = cosmetic_address(parcel_id, dname)
                    state: dict[str, Any] = {
                        "status": "CREATED", "attempts": 0, "courier_id": None, "run_id": None, "return_reason": None,
                        "received_at": None, "delivered_at": None, "return_decided_at": None, "returned_at": None,
                        "updated_at": created_at, "__parcel_id__": parcel_id,
                    }
                    events: list[tuple[datetime, str | None, str, str | None, str | None]] = [
                        (created_at, None, "CREATED", None, "Colis enregistré")
                    ]

                    def event(at: datetime, src: str, dst: str, reason: str | None = None, note: str | None = None) -> None:
                        events.append((at, src, dst, reason, note))
                        state["status"] = dst
                        state["updated_at"] = at

                    if rng.random() < 0.005:  # cancelled by the seller before pickup
                        cancel_at = created_at + timedelta(minutes=rng.randint(20, 90))
                        if cancel_at <= now:
                            event(cancel_at, "CREATED", "CANCELLED", None, "Annulé avant enlèvement")
                    else:
                        received = created_at + timedelta(minutes=rng.randint(90, 300))
                        if received <= now:
                            state["received_at"] = received
                            event(received, "CREATED", "RECEIVED", None, "Pointage d'arrivée")
                            _simulate_delivery(rng, now, state, event, courier, run_for, stops, received, p_return, cod)

                    parcels.append((
                        parcel_id, tracking, seller["id"], agency_id, sid, category, state["courier_id"], state["run_id"],
                        recipient, phone, address, cod, seller["delivery_fee"], seller["return_fee"], state["status"],
                        state["attempts"], state["return_reason"], _fmt(created_at),
                        _fmt(state["received_at"]) if state["received_at"] else None,
                        _fmt(state["delivered_at"]) if state["delivered_at"] else None,
                        _fmt(state["return_decided_at"]) if state["return_decided_at"] else None,
                        _fmt(state["returned_at"]) if state["returned_at"] else None,
                        _fmt(state["updated_at"]),
                    ))
                    for at, src, dst, reason, note in events:
                        history.append((parcel_id, src, dst, reason, note, _fmt(at)))
                    if state["status"] in ("DELIVERED", "RETURNING", "RETURNED"):
                        claim_candidates.append({
                            "parcel_id": parcel_id, "status": state["status"], "courier": courier.name,
                            "event_at": state["delivered_at"] or state["return_decided_at"],
                        })

        run_rows: list[tuple[Any, ...]] = []
        for run in sorted(runs.values(), key=lambda r: r["id"]):
            courier = run["courier"]
            day = run["day"]
            created_run = datetime.combine(day, time(7, 30))
            started = datetime.combine(day, time(9, 0))
            if day < anchor:
                expected = run["cash"]
                gap = 0
                if courier.name == CASH_GAP_COURIER and rng.random() < 0.10:
                    gap = -rng.randint(5, 40) * 1000
                elif rng.random() < 0.004:
                    gap = rng.choice([-2000, 1000, -500])
                declared = max(0, expected + gap)
                run_rows.append((run["id"], courier.agency_id, courier.id, day.isoformat(), "CLOSED", _fmt(created_run),
                                 _fmt(started), _fmt(datetime.combine(day, time(19, 30))), expected, declared, declared - expected))
            else:
                run_rows.append((run["id"], courier.agency_id, courier.id, day.isoformat(), "IN_PROGRESS", _fmt(created_run),
                                 _fmt(started), None, None, None, None))
        conn.executemany(
            """INSERT INTO delivery_runs (id, agency_id, courier_id, run_date, status, created_at, started_at, closed_at,
                                          expected_cash_cents, declared_cash_cents, cash_gap_cents)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            run_rows,
        )
        conn.executemany(
            """INSERT INTO parcels (id, tracking_code, seller_id, agency_id, sector_id, category_code, courier_id, current_run_id,
                                    recipient_name, recipient_phone, recipient_address, cod_amount_cents, delivery_fee_cents,
                                    return_fee_cents, status, attempts, return_reason, created_at, received_at, delivered_at,
                                    return_decided_at, returned_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            parcels,
        )
        conn.executemany(
            """INSERT INTO parcel_status_history (parcel_id, from_status, to_status, reason, note, changed_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            history,
        )
        conn.executemany(
            """INSERT INTO run_stops (run_id, parcel_id, attempt_no, outcome, failure_reason, pointed_at)
               VALUES (:run_id, :parcel_id, :attempt_no, :outcome, :failure_reason, :pointed_at)""",
            stops,
        )

        claims = _claims(rng, now, claim_candidates)
        conn.executemany(
            """INSERT INTO claims (parcel_id, type, status, description, resolution, opened_at, response_due_at,
                                   first_response_at, closed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            claims,
        )
        conn.executemany(
            """INSERT INTO expenses (agency_id, category, amount_cents, spent_on, description, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            _expenses(rng, anchor, start_day, agency_ids, couriers, runs),
        )
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    tables = ["agencies", "sectors", "couriers", "sellers", "users", "parcels", "parcel_status_history",
              "delivery_runs", "run_stops", "claims", "expenses"]
    return {t: int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in tables}


def _simulate_delivery(
    rng: random.Random,
    now: datetime,
    state: dict[str, Any],
    event: Any,
    courier: Courier,
    run_for: Any,
    stops: list[dict[str, Any]],
    received: datetime,
    p_return: float,
    cod: int,
) -> None:
    """Play the parcel's attempts until ``now``; outcomes after ``now`` have not happened yet."""
    if rng.random() < 0.015:  # seller cancels after pickup
        decided = received + timedelta(minutes=rng.randint(120, 600))
        if decided <= now:
            state.update(return_reason="SELLER_CANCELLED", return_decided_at=decided)
            event(decided, "RECEIVED", "RETURNING", "SELLER_CANCELLED", "Annulation du vendeur")
            _hand_back(rng, now, state, event, decided)
        return

    if rng.random() < p_return:
        kind = _weighted(rng, ["REFUSED", "UNREACHABLE", "WRONG_ADDRESS"], [0.65, 0.28, 0.07])
        if kind == "REFUSED":
            plan = [None] * (0 if rng.random() < 0.75 else 1) + ["REFUSED"]
        elif kind == "UNREACHABLE":
            plan = [None, None, None]
        else:
            plan = ["WRONG_ADDRESS"]
    else:
        k = _weighted(rng, [1, 2, 3], [0.80, 0.15, 0.05])
        kind = "DELIVERED"
        plan = [None] * (k - 1) + ["DELIVERED"]

    day = received.date()
    for attempt_no, step in enumerate(plan, start=1):
        day = _next_working_day(day)
        assigned = datetime.combine(day, time(7, 30))
        if assigned > now:
            return
        run = run_for(courier, day)
        previous = state["status"]
        state.update(courier_id=courier.id, run_id=run["id"])
        event(assigned, previous, "ASSIGNED", None, f"Tournée du {day.isoformat()} — {courier.name}")
        started = datetime.combine(day, time(9, 0))
        state["attempts"] = attempt_no
        event(started, "ASSIGNED", "OUT_FOR_DELIVERY", None, f"Tentative {attempt_no} sur {MAX_ATTEMPTS}")
        stop = {"run_id": run["id"], "parcel_id": None, "attempt_no": attempt_no, "outcome": None,
                "failure_reason": None, "pointed_at": None}
        outcome_at = datetime.combine(day, time(rng.randint(10, 18), rng.randint(0, 59)))
        closed_at = datetime.combine(day, time(19, 30))
        if closed_at > now:
            stops.append(_stop_for(stop, state))
            return  # today's run is still in progress
        state["run_id"] = None
        if step == "DELIVERED":
            state["delivered_at"] = outcome_at
            event(outcome_at, "OUT_FOR_DELIVERY", "DELIVERED")
            run["cash"] += cod
            stop.update(outcome="DELIVERED", pointed_at=_fmt(closed_at))
            stops.append(_stop_for(stop, state))
            return
        if step == "REFUSED":
            state.update(return_reason="REFUSED", return_decided_at=outcome_at)
            event(outcome_at, "OUT_FOR_DELIVERY", "RETURNING", "REFUSED")
            stop.update(outcome="REFUSED", pointed_at=_fmt(closed_at))
            stops.append(_stop_for(stop, state))
            _hand_back(rng, now, state, event, outcome_at)
            return
        failure = FailureReason.WRONG_ADDRESS if step == "WRONG_ADDRESS" else _weighted(
            rng, [f for f, _ in FAILURE_WEIGHTS], [w for _, w in FAILURE_WEIGHTS])
        event(outcome_at, "OUT_FOR_DELIVERY", "FAILED_ATTEMPT", None, FAILURE_REASON_LABELS[failure])
        stop.update(outcome="FAILED", failure_reason=failure.value, pointed_at=_fmt(closed_at))
        stops.append(_stop_for(stop, state))
        if step == "WRONG_ADDRESS":
            decided = datetime.combine(_next_working_day(day), time(10, 0))
            if decided <= now:
                state.update(return_reason="WRONG_ADDRESS", return_decided_at=decided)
                event(decided, "FAILED_ATTEMPT", "RETURNING", "WRONG_ADDRESS", "Adresse introuvable")
                _hand_back(rng, now, state, event, decided)
            return
        if attempt_no == MAX_ATTEMPTS:
            state.update(return_reason="UNREACHABLE", return_decided_at=closed_at)
            event(closed_at, "FAILED_ATTEMPT", "RETURNING", "UNREACHABLE", f"Retour automatique après {MAX_ATTEMPTS} tentatives")
            _hand_back(rng, now, state, event, closed_at)
            return


def _stop_for(stop: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    stop["parcel_id"] = state["__parcel_id__"]
    return stop


def _hand_back(rng: random.Random, now: datetime, state: dict[str, Any], event: Any, decided: datetime) -> None:
    day = decided.date()
    for _ in range(rng.randint(1, 4)):
        day = _next_working_day(day)
    returned = datetime.combine(day, time(rng.randint(11, 16), rng.randint(0, 59)))
    if returned <= now:
        state["returned_at"] = returned
        event(returned, "RETURNING", "RETURNED", None, "Remis au vendeur")


def _claims(rng: random.Random, now: datetime, candidates: list[dict[str, Any]]) -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    for item in candidates:
        delivered = item["status"] == "DELIVERED"
        probability = 0.008 if delivered else 0.015
        if item["courier"] == "Karim T.":
            probability *= 2.5
        if rng.random() >= probability:
            continue
        types = ["LATE", "DAMAGED", "COURIER_BEHAVIOR", "LOST"] + (["COD_DISPUTE"] if delivered else [])
        weights = [0.35, 0.2, 0.25 if item["courier"] != "Karim T." else 0.6, 0.05] + ([0.15] if delivered else [])
        type_ = _weighted(rng, types, weights)
        opened = item["event_at"] + timedelta(hours=rng.randint(2, 48))
        if opened > now:
            continue
        due = opened + timedelta(hours=48)
        description, resolution = CLAIM_TEXTS[type_]
        age_days = (now - opened).days
        if age_days >= 7 or rng.random() < 0.3:
            first = opened + timedelta(hours=rng.randint(2, 60))
            closed = first + timedelta(hours=rng.randint(12, 96))
            if closed > now:
                rows.append((item["parcel_id"], type_, "IN_PROGRESS", description, None, _fmt(opened), _fmt(due),
                             _fmt(min(first, now)), None))
                continue
            status = "RESOLVED" if rng.random() < 0.8 else "REJECTED"
            text = resolution if status == "RESOLVED" else "Réclamation non fondée après vérification."
            rows.append((item["parcel_id"], type_, status, description, text, _fmt(opened), _fmt(due), _fmt(first), _fmt(closed)))
        elif rng.random() < 0.5:
            first = opened + timedelta(hours=rng.randint(1, 30))
            if first > now:
                first = now
            rows.append((item["parcel_id"], type_, "IN_PROGRESS", description, None, _fmt(opened), _fmt(due), _fmt(first), None))
        else:
            rows.append((item["parcel_id"], type_, "OPEN", description, None, _fmt(opened), _fmt(due), None, None))
    return rows


def _expenses(
    rng: random.Random,
    anchor: date,
    start_day: date,
    agency_ids: dict[str, int],
    couriers: dict[str, list[Courier]],
    runs: dict[tuple[int, date], dict[str, Any]],
) -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    created = _fmt(datetime.combine(anchor, time(8, 0)))
    attempts_per_week: dict[tuple[int, date], float] = defaultdict(float)
    for (courier_id, day), run in runs.items():
        courier = run["courier"]
        monday = day - timedelta(days=day.weekday())
        attempts_per_week[(courier.agency_id, monday)] += VEHICLE_FUEL_DH[courier.vehicle] * 14  # ≈14 stops per run
    month = date(start_day.year, start_day.month, 1)
    while month <= anchor:
        for code, _name, _city, _sectors, _share, _fee, rent in AGENCIES:
            agency_id = agency_ids[code]
            salaries = len(couriers[code]) * 3_500 + 6_000 + 4_500
            rows.append((agency_id, "SALARIES", salaries * 100, month.isoformat(), "Salaires du mois (livreurs et agence)", created))
            rows.append((agency_id, "RENT", rent * 100, month.isoformat(), "Loyer de l'agence", created))
            for day_of_month, category, low, high, text in (
                (15, "MAINTENANCE", 800, 2_500, "Entretien et réparations des véhicules"),
                (20, "OTHER", 400, 1_200, "Téléphonie et fournitures"),
            ):
                spent = month.replace(day=day_of_month)
                if spent <= anchor:
                    rows.append((agency_id, category, rng.randint(low, high) * 100, spent.isoformat(), text, created))
        month = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
    monday = start_day - timedelta(days=start_day.weekday())
    while monday <= anchor:
        for code, *_rest in AGENCIES:
            agency_id = agency_ids[code]
            fuel = attempts_per_week.get((agency_id, monday), 0.0)
            if fuel:
                rows.append((agency_id, "FUEL", round(fuel * 100), monday.isoformat(), "Carburant de la semaine", created))
            rows.append((agency_id, "PACKAGING", rng.randint(250, 600) * 100, monday.isoformat(), "Emballages et étiquettes", created))
        monday += timedelta(days=7)
    return rows
