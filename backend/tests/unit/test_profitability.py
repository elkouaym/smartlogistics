from datetime import date

import pytest

from smartlogistics.domain.profitability import (
    allocate_cost,
    margin,
    month_overlap,
    prorate_monthly,
    unit_handling_cost,
)


def test_month_overlap_handles_february_and_partial_months() -> None:
    assert month_overlap("2026-02", date(2026, 2, 10), date(2026, 3, 5)) == (19, 28)
    assert month_overlap("2026-03", date(2026, 2, 10), date(2026, 3, 5)) == (5, 31)
    assert month_overlap("2026-04", date(2026, 2, 10), date(2026, 3, 5)) == (0, 30)


def test_prorate_monthly_expenses_to_the_period() -> None:
    amounts = [(1, "2026-11", 30_000), (1, "2026-12", 31_000), (2, "2026-12", 6_200)]
    result = prorate_monthly(amounts, date(2026, 11, 16), date(2026, 12, 15))
    assert result[1] == pytest.approx(15_000 + 15_000)
    assert result[2] == pytest.approx(3_000)


def test_unit_cost_and_allocation() -> None:
    unit = unit_handling_cost({1: 1_000.0, 2: 500.0}, {1: 10, 2: 0})
    assert unit == {1: 100.0, 2: None}
    assert allocate_cost({1: 3, 2: 5}, unit) == pytest.approx(300.0)


def test_margin() -> None:
    assert margin(1_000, 1_200) == pytest.approx(-0.2)
    assert margin(0, 10) is None
