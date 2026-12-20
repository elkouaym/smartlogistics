"""Data-subject requests: anonymise a recipient's personal data (name, phone, address)."""

from __future__ import annotations

import sqlite3

from .. import clock
from ..auth import CurrentUser
from ..db import transaction
from ..repositories import audit
from ..repositories import parcels as repo


def anonymize_recipient(conn: sqlite3.Connection, user: CurrentUser, phone: str) -> dict[str, int]:
    now = clock.now_str()
    with transaction(conn):
        count = repo.anonymize_by_phone(conn, phone, now)
        # Only the count is logged: storing the phone number here would defeat the request.
        audit.log(conn, user.id, "privacy.anonymize", "parcel", None, {"parcels": count}, now)
    return {"anonymized": count}
