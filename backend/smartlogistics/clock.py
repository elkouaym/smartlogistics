"""Time helpers.

The business operates in a single timezone (Africa/Casablanca), so timestamps are
stored as naive local time strings ``YYYY-MM-DD HH:MM:SS`` (see ADR 0003).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Africa/Casablanca")
FMT = "%Y-%m-%d %H:%M:%S"

_frozen: datetime | None = None


def now_local() -> datetime:
    if _frozen is not None:
        return _frozen
    return datetime.now(TZ).replace(tzinfo=None, microsecond=0)


def now_str() -> str:
    return now_local().strftime(FMT)


def today() -> date:
    return now_local().date()


def fmt(value: datetime) -> str:
    return value.strftime(FMT)


def parse(value: str) -> datetime:
    return datetime.strptime(value, FMT)


@contextmanager
def frozen(at: datetime) -> Iterator[None]:
    """Freeze the clock (tests and deterministic seeding)."""
    global _frozen
    previous = _frozen
    _frozen = at
    try:
        yield
    finally:
        _frozen = previous
