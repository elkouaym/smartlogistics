import pytest

from smartlogistics.domain.kpi import (
    OutcomeCounts,
    Rag,
    classify_delivery_rate,
    classify_return_rate,
    kpi_block,
    ratio,
    wilson_interval,
)


@pytest.mark.parametrize(
    ("delivered", "volume", "expected"),
    [
        (751, 1000, Rag.GREEN),  # 75.1 %
        (750, 1000, Rag.YELLOW),  # exactly 75 % is yellow (inclusive)
        (45, 60, Rag.YELLOW),  # 75 % with an awkward denominator
        (195, 300, Rag.YELLOW),  # exactly 65 % is yellow (inclusive)
        (649, 1000, Rag.RED),  # 64.9 %
        (20, 20, Rag.GREEN),
        (19, 19, Rag.INSUFFICIENT),  # below the 20-parcel minimum: no colour
        (0, 0, Rag.NA),
    ],
)
def test_delivery_rate_thresholds(delivered: int, volume: int, expected: Rag) -> None:
    assert classify_delivery_rate(delivered, volume) is expected


@pytest.mark.parametrize(
    ("returns", "volume", "expected"),
    [
        (99, 1000, Rag.GREEN),  # 9.9 %
        (7, 70, Rag.YELLOW),  # exactly 10 % is yellow (inclusive)
        (6, 30, Rag.YELLOW),  # exactly 20 % is yellow (inclusive)
        (201, 1000, Rag.RED),  # 20.1 %
        (5, 20, Rag.RED),
        (3, 10, Rag.INSUFFICIENT),
        (0, 0, Rag.NA),
    ],
)
def test_return_rate_thresholds(returns: int, volume: int, expected: Rag) -> None:
    assert classify_return_rate(returns, volume) is expected


def test_min_sample_can_be_lowered() -> None:
    assert classify_return_rate(1, 5, min_sample=5) is Rag.YELLOW


def test_ratio_never_divides_by_zero() -> None:
    assert ratio(3, 0) is None
    assert ratio(1, 4) == 0.25


def test_wilson_interval_known_values() -> None:
    low, high = wilson_interval(5, 10) or (0.0, 0.0)
    assert low == pytest.approx(0.2366, abs=1e-3)
    assert high == pytest.approx(0.7634, abs=1e-3)
    zero_low, zero_high = wilson_interval(0, 10) or (1.0, 1.0)
    assert zero_low == 0.0
    assert zero_high == pytest.approx(0.2775, abs=1e-3)
    assert wilson_interval(0, 0) is None


def test_kpi_block_sums_to_volume() -> None:
    block = kpi_block(OutcomeCounts(volume=200, delivered=150, returns=30))
    assert block["open"] == 20
    assert block["delivery_rate"] + block["return_rate"] + block["open_rate"] == pytest.approx(1.0)
    assert block["delivery_rag"] == "YELLOW"
    assert block["return_rag"] == "YELLOW"


def test_inconsistent_counts_are_rejected() -> None:
    with pytest.raises(ValueError):
        OutcomeCounts(volume=10, delivered=8, returns=5)
