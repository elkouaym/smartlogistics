"""Return attribution on hand-built datasets whose answer is known in advance."""

import json
from typing import Any

import pandas as pd
import pytest

from smartlogistics.domain.attribution import analyze_courier


def _rows(courier: int, sector: int, n: int, returns: int, seller: int = 1, category: str = "MODE") -> list[dict[str, Any]]:
    return [
        {
            "courier_id": courier,
            "sector_id": sector,
            "sector_name": f"Secteur {sector}",
            "seller_id": seller,
            "seller_name": f"Vendeur {seller}",
            "category_code": category,
            "category_label": category.title(),
            "is_return": 1 if i < returns else 0,
        }
        for i in range(n)
    ]


def _frame(*groups: list[dict[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame([row for group in groups for row in group])


def test_high_raw_rate_explained_by_mix() -> None:
    # Sector 1 returns 30 % for everybody, sector 2 returns 8 %. Courier 1 mostly works in sector 1.
    frame = _frame(
        _rows(1, 1, 320, 96), _rows(1, 2, 80, 6),
        _rows(2, 1, 80, 24), _rows(2, 2, 320, 26),
        _rows(3, 1, 80, 24), _rows(3, 2, 320, 26),
    )
    result = analyze_courier(frame, 1, "Courier 1")
    assert result["raw_test"]["p_value"] < 0.001
    assert result["adjusted"]["srr"] == pytest.approx(1.0, abs=0.05)
    assert result["verdict"]["code"] == "EXPLAINED_BY_MIX"
    assert result["adjusted"]["explained_share"] > 0.9


def test_excess_that_persists_within_each_sector() -> None:
    # Same mix for everybody; courier 1 has 1.6x the returns of colleagues in every sector.
    frame = _frame(
        _rows(1, 1, 200, 96), _rows(1, 2, 200, 26),
        _rows(2, 1, 200, 60), _rows(2, 2, 200, 16),
        _rows(3, 1, 200, 60), _rows(3, 2, 200, 16),
    )
    result = analyze_courier(frame, 1)
    assert result["adjusted"]["srr"] > 1.4
    assert result["adjusted"]["p_value"] < 0.001
    assert result["verdict"]["code"] == "EXCESS_NOT_EXPLAINED"
    sectors = next(d for d in result["dimensions"] if d["dimension"] == "sector")
    assert sectors["segments"][0]["label"] == "Secteur 1"
    assert sectors["segments"][0]["excess_returns"] == pytest.approx(36.0)  # 96 observed, 200 x 30 % expected
    assert result["contributors"], "the excess must be attributed to at least one segment"


def test_small_sample_gives_no_verdict() -> None:
    frame = _frame(_rows(1, 1, 10, 5), _rows(2, 1, 200, 20))
    result = analyze_courier(frame, 1)
    assert result["verdict"]["code"] == "INSUFFICIENT_DATA"
    assert result["dimensions"] == []


def test_courier_better_than_fleet() -> None:
    frame = _frame(_rows(1, 1, 200, 10), _rows(2, 1, 200, 40), _rows(3, 1, 200, 40))
    assert analyze_courier(frame, 1)["verdict"]["code"] == "NO_EXCESS"


def test_zero_returns_does_not_break_the_chi_square() -> None:
    frame = _frame(_rows(1, 1, 60, 0), _rows(1, 2, 60, 0), _rows(2, 1, 200, 30), _rows(2, 2, 200, 30))
    result = analyze_courier(frame, 1)
    assert result["verdict"]["code"] == "NO_EXCESS"
    assert all(not dim["test"]["applicable"] for dim in result["dimensions"])


def test_chi_square_detects_concentration_on_one_seller() -> None:
    frame = _frame(
        _rows(1, 1, 150, 60, seller=1), _rows(1, 1, 150, 10, seller=2),
        _rows(2, 1, 150, 60, seller=1), _rows(2, 1, 150, 10, seller=2),
    )
    sellers = next(d for d in analyze_courier(frame, 1)["dimensions"] if d["dimension"] == "seller")
    assert sellers["test"]["applicable"] is True
    assert sellers["test"]["p_value"] < 0.001
    assert sellers["segments"][0]["label"] == "Vendeur 1"


def test_result_is_json_serialisable() -> None:
    frame = _frame(_rows(1, 1, 100, 30), _rows(2, 1, 100, 10), _rows(2, 2, 100, 10))
    json.dumps(analyze_courier(frame, 1), allow_nan=False)


def test_missing_columns_are_reported() -> None:
    with pytest.raises(ValueError, match="Missing columns"):
        analyze_courier(pd.DataFrame({"courier_id": [1], "is_return": [0]}), 1)


def test_easy_portfolio_does_not_hide_an_excess() -> None:
    # Sector 1 returns 30 % for everybody, sector 2 only 5 %. Courier 1 mostly serves the easy sector 2,
    # so his raw rate looks better than the fleet, yet he returns 12 % of sector 2 parcels.
    frame = _frame(
        _rows(1, 1, 40, 12), _rows(1, 2, 400, 48),
        _rows(2, 1, 300, 90), _rows(2, 2, 100, 5),
        _rows(3, 1, 300, 90), _rows(3, 2, 100, 5),
    )
    result = analyze_courier(frame, 1)
    assert result["return_rate"] < result["fleet"]["return_rate"]
    assert result["adjusted"]["srr"] > 1.5 and result["adjusted"]["p_value"] < 0.01
    assert result["verdict"]["code"] == "EXCESS_NOT_EXPLAINED"
    assert "paraît normal" in result["verdict"]["text"]


def test_unexplained_gap_without_enough_evidence_is_to_confirm() -> None:
    # Courier 1 works a district that other couriers barely serve (30 reference parcels): the raw gap
    # is clear, the parcel mix does not explain it, but the adjusted excess is too uncertain to conclude.
    frame = _frame(
        _rows(1, 3, 300, 75),
        _rows(2, 1, 400, 48),
        _rows(3, 2, 400, 48), _rows(3, 3, 30, 4),
    )
    result = analyze_courier(frame, 1)
    assert result["raw_test"]["p_value"] < 0.001
    assert result["adjusted"]["p_value"] >= 0.05
    assert result["adjusted"]["explained_share"] < 0.5
    assert result["verdict"]["code"] == "TO_CONFIRM"
