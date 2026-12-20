"""KPI arithmetic and traffic-light thresholds (business rule BR-13, docs/kpi.md)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Final

MIN_SAMPLE: Final = 20

# Thresholds in percent. Delivery: > 75 green, [65, 75] yellow, < 65 red.
# Return: < 10 green, [10, 20] yellow, > 20 red.
DELIVERY_GREEN_ABOVE: Final = 75
DELIVERY_RED_BELOW: Final = 65
RETURN_GREEN_BELOW: Final = 10
RETURN_RED_ABOVE: Final = 20


class Rag(StrEnum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"
    INSUFFICIENT = "INSUFFICIENT"  # fewer than MIN_SAMPLE parcels: no colour
    NA = "NA"  # nothing to measure


def ratio(numerator: float, denominator: float) -> float | None:
    return None if denominator == 0 else numerator / denominator


def classify_delivery_rate(delivered: int, volume: int, min_sample: int = MIN_SAMPLE) -> Rag:
    """Exact integer comparisons: 100·delivered > 75·volume ⇔ rate > 75 %."""
    if volume <= 0:
        return Rag.NA
    if volume < min_sample:
        return Rag.INSUFFICIENT
    if 100 * delivered > DELIVERY_GREEN_ABOVE * volume:
        return Rag.GREEN
    if 100 * delivered >= DELIVERY_RED_BELOW * volume:
        return Rag.YELLOW
    return Rag.RED


def classify_return_rate(returns: int, volume: int, min_sample: int = MIN_SAMPLE) -> Rag:
    if volume <= 0:
        return Rag.NA
    if volume < min_sample:
        return Rag.INSUFFICIENT
    if 100 * returns < RETURN_GREEN_BELOW * volume:
        return Rag.GREEN
    if 100 * returns <= RETURN_RED_ABOVE * volume:
        return Rag.YELLOW
    return Rag.RED


def wilson_interval(successes: int, trials: int, z: float = 1.959963984540054) -> tuple[float, float] | None:
    """95 % Wilson score interval for a proportion (well-behaved for small samples and 0 / 1 rates)."""
    if trials <= 0:
        return None
    p = successes / trials
    denominator = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denominator
    half = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)


@dataclass(frozen=True)
class OutcomeCounts:
    volume: int
    delivered: int
    returns: int

    def __post_init__(self) -> None:
        if min(self.volume, self.delivered, self.returns) < 0 or self.delivered + self.returns > self.volume:
            raise ValueError("Inconsistent outcome counts")

    @property
    def open(self) -> int:
        return self.volume - self.delivered - self.returns


def kpi_block(counts: OutcomeCounts, min_sample: int = MIN_SAMPLE) -> dict[str, Any]:
    return {
        "volume": counts.volume,
        "delivered": counts.delivered,
        "returns": counts.returns,
        "open": counts.open,
        "delivery_rate": ratio(counts.delivered, counts.volume),
        "return_rate": ratio(counts.returns, counts.volume),
        "open_rate": ratio(counts.open, counts.volume),
        "delivery_rag": classify_delivery_rate(counts.delivered, counts.volume, min_sample).value,
        "return_rag": classify_return_rate(counts.returns, counts.volume, min_sample).value,
    }


THRESHOLDS: Final = {
    "min_sample": MIN_SAMPLE,
    "delivery": {"green_above": DELIVERY_GREEN_ABOVE, "red_below": DELIVERY_RED_BELOW},
    "return": {"green_below": RETURN_GREEN_BELOW, "red_above": RETURN_RED_ABOVE},
}
