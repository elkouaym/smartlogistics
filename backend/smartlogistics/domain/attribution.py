"""Return attribution: is a courier's return rate driven by him or by his parcel mix?

Method (docs/return-attribution.md):
1. raw gap with the rest of the fleet (two-proportion z-test);
2. indirect standardisation: for each of the courier's parcels, the return rate that other
   couriers obtain on comparable parcels (same district and seller → district → seller → fleet);
3. standardised return ratio SRR = observed / expected with a Poisson-binomial z-test;
4. per-dimension breakdown (seller, district, category) with Wilson intervals, excess returns
   and a chi-square test of independence.

The result describes associations, never a proven cause.
"""

from __future__ import annotations

import math
from typing import Any, Final

import numpy as np
import pandas as pd
from scipy import stats

from .kpi import wilson_interval

MIN_FINALIZED: Final = 30
MIN_BENCHMARK: Final = 30
MIN_SEGMENT_PARCELS: Final = 5
ALPHA: Final = 0.05
Z95: Final = 1.959963984540054

# (dimension, id column, label column, French title)
DIMENSIONS: Final = (
    ("seller", "seller_id", "seller_name", "Vendeurs"),
    ("sector", "sector_id", "sector_name", "Secteurs"),
    ("category", "category_code", "category_label", "Catégories"),
)
REQUIRED_COLUMNS: Final = frozenset(
    {"courier_id", "is_return"} | {column for _, key, label, _ in DIMENSIONS for column in (key, label)}
)
# Benchmark strata, from the most specific to the broadest (broader levels use the remaining parcels).
STRATA: Final = (("sector_id", "seller_id"), ("sector_id",), ("seller_id",))

CAVEAT: Final = (
    "Ces résultats décrivent des associations observées sur la période, pas des causes démontrées. "
    "Les secteurs ne sont pas attribués au hasard et des facteurs non mesurés (créneaux, qualité des "
    "adresses, confirmation des commandes par le vendeur) peuvent produire le même effet. Pour établir "
    "une cause, faire tourner les secteurs entre livreurs pendant 2 à 4 semaines et comparer."
)

VERDICT_TITLES: Final = {
    "INSUFFICIENT_DATA": ("Échantillon insuffisant", "neutral"),
    "NO_EXCESS": ("Pas d'excès de retours", "good"),
    "NOT_SIGNIFICANT": ("Écart non significatif", "neutral"),
    "EXPLAINED_BY_MIX": ("Écart expliqué par le portefeuille", "warning"),
    "EXCESS_NOT_EXPLAINED": ("Excès non expliqué par le portefeuille", "critical"),
    "TO_CONFIRM": ("Écart à confirmer", "warning"),
}
# Below this share of the raw gap explained by the parcel mix, the mix is not called the explanation.
MIN_EXPLAINED_SHARE: Final = 0.5


def _fr(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _pct(value: float) -> str:
    return f"{_fr(100 * value, 1)} %"


def _p(value: float) -> str:
    return "p < 0,001" if value < 0.001 else f"p = {_fr(value, 3)}"


def _clean(value: Any) -> Any:
    """Make the result JSON-safe: numpy scalars → Python, NaN/inf → None."""
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _verdict(code: str, text: str) -> dict[str, str]:
    title, severity = VERDICT_TITLES[code]
    return {"code": code, "title": title, "severity": severity, "text": text}


def _expected_probabilities(
    mine: pd.DataFrame, others: pd.DataFrame, fallback: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Benchmark return probability of each of the courier's parcels, with hierarchical fallback.

    Level 1 uses other couriers' parcels of the same district *and* seller. Broader levels
    (district, then seller, then fleet) are computed on the *remaining* parcels only — those not
    already used by a level-1 benchmark — so that a high-risk seller matched on its own does not
    inflate the district rate applied to the courier's other parcels.

    Returns the probabilities, the size of the benchmark each one comes from, and a stratum key
    (used to add the benchmark's own sampling uncertainty to the variance of the expectation).
    """
    size = len(mine)
    expected = np.full(size, np.nan)
    bench_n = np.zeros(size)
    strata = np.full(size, "fleet", dtype=object)

    def fill(source: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
        bench = source.groupby(columns, observed=True)["is_return"].agg(n="size", r="sum").reset_index()
        bench = bench[bench["n"] >= MIN_BENCHMARK]
        if bench.empty:
            return bench
        bench = bench.assign(p=bench["r"] / bench["n"])
        merged = mine[columns].merge(bench[columns + ["p", "n"]], on=columns, how="left")
        values = merged["p"].to_numpy(dtype=float)
        target = np.isnan(expected) & ~np.isnan(values)
        expected[target] = values[target]
        bench_n[target] = merged["n"].to_numpy(dtype=float)[target]
        labels = merged[columns].astype(str).agg("|".join, axis=1).to_numpy(dtype=object)
        strata[target] = ["/".join(columns) + ":" + label for label in labels[target]]
        return bench

    finest = list(STRATA[0])
    matched = fill(others, finest)
    if matched.empty:
        rest = others
    else:
        flag = others[finest].merge(matched[finest].assign(_used=1), on=finest, how="left")["_used"]
        rest = others[flag.isna().to_numpy()]
    for keys in STRATA[1:]:
        fill(rest, list(keys))
    missing = np.isnan(expected)
    if len(rest) >= MIN_BENCHMARK:
        expected[missing] = float(rest["is_return"].mean())
        bench_n[missing] = len(rest)
    else:
        expected[missing] = fallback
        bench_n[missing] = len(others)
    return expected, bench_n, strata


def _expectation_variance(probabilities: np.ndarray, bench_n: np.ndarray, strata: np.ndarray) -> float:
    """Var(observed − expected) ≈ Σ p(1 − p) + Σ_strata m² · p(1 − p) / n_benchmark (delta method)."""
    outcome_variance = float((probabilities * (1 - probabilities)).sum())
    table = pd.DataFrame({"stratum": strata, "p": probabilities, "n": bench_n})
    grouped = table.groupby("stratum").agg(m=("p", "size"), p=("p", "first"), n=("n", "first"))
    benchmark_variance = float((grouped["m"] ** 2 * grouped["p"] * (1 - grouped["p"]) / grouped["n"]).sum())
    return outcome_variance + benchmark_variance


def _chi_square(counts: pd.DataFrame, title: str) -> dict[str, Any]:
    """Chi-square test of independence between segment and outcome on the courier's own parcels."""
    total = int(counts["n"].sum())
    returns = int(counts["r"].sum())
    if total == 0 or returns == 0 or returns == total:
        return {"applicable": False, "note": "Test non applicable : aucun retour ou uniquement des retours."}
    p = returns / total
    small = counts["n"] * min(p, 1 - p) < 5
    groups = [(int(n), int(r)) for n, r in counts.loc[~small, ["n", "r"]].itertuples(index=False)]
    merged_groups = 0
    if bool(small.any()):
        small_n, small_r = int(counts.loc[small, "n"].sum()), int(counts.loc[small, "r"].sum())
        if small_n > 0:
            groups.append((small_n, small_r))
            merged_groups = int(small.sum())
    if len(groups) < 2:
        return {
            "applicable": False,
            "note": "Test non applicable : moins de deux groupes avec des effectifs suffisants.",
        }
    table = np.array([[r, n - r] for n, r in groups], dtype=float)
    chi2, p_value, dof, _ = stats.chi2_contingency(table, correction=False)
    cramers_v = math.sqrt(float(chi2) / total)
    varies = "varie" if p_value < ALPHA else "ne varie pas"
    note = (
        f"Chez ce livreur, le taux de retour {varies} significativement selon les {title.lower()} "
        f"(χ² = {_fr(float(chi2), 1)} ; ddl = {int(dof)} ; {_p(float(p_value))} ; V de Cramér = {_fr(cramers_v, 2)})."
    )
    if merged_groups:
        note += f" {merged_groups} petits groupes regroupés en « Autres »."
    return {
        "applicable": True,
        "chi2": float(chi2),
        "dof": int(dof),
        "p_value": float(p_value),
        "cramers_v": cramers_v,
        "groups": len(groups),
        "merged_small_groups": merged_groups,
        "note": note,
    }


def _explained_share(rate: float, expected_rate: float, fleet_rate: float) -> float | None:
    """Share of the raw gap explained by the parcel mix, bounded to [0, 1]."""
    gap = rate - fleet_rate
    if gap <= 1e-9:
        return None
    return min(1.0, max(0.0, (expected_rate - fleet_rate) / gap))


def _dimension(
    mine: pd.DataFrame, others: pd.DataFrame, spec: tuple[str, str, str, str], fleet_rate: float
) -> dict[str, Any]:
    name, key, label_col, title = spec
    n = len(mine)
    r = int(mine["is_return"].sum())
    seg = mine.groupby([key, label_col], observed=True)["is_return"].agg(n="size", r="sum").reset_index()
    bench = others.groupby(key, observed=True)["is_return"].agg(bn="size", br="sum").reset_index()
    seg = seg.merge(bench, on=key, how="left")
    seg["bn"] = seg["bn"].fillna(0).astype(int)
    seg["br"] = seg["br"].fillna(0).astype(int)
    reliable = seg["bn"] >= MIN_BENCHMARK
    bench_rate = (seg["br"] / seg["bn"].where(seg["bn"] > 0)).where(reliable, fleet_rate)
    seg["benchmark_rate"] = bench_rate.astype(float)
    seg["benchmark_reliable"] = reliable
    seg["expected"] = seg["n"] * seg["benchmark_rate"]
    seg["excess"] = seg["r"] - seg["expected"]

    expected_total = float(seg["expected"].sum())
    expected_rate = expected_total / n
    rate = r / n
    segments = []
    for row in seg.sort_values(["excess", "n"], ascending=[False, False]).itertuples(index=False):
        interval = wilson_interval(int(row.r), int(row.n))
        segments.append(
            {
                "key": getattr(row, key),
                "label": str(getattr(row, label_col)),
                "parcels": int(row.n),
                "returns": int(row.r),
                "return_rate": row.r / row.n,
                "ci_low": interval[0] if interval else None,
                "ci_high": interval[1] if interval else None,
                "benchmark_parcels": int(row.bn),
                "benchmark_rate": float(row.benchmark_rate),
                "benchmark_reliable": bool(row.benchmark_reliable),
                "expected_returns": float(row.expected),
                "excess_returns": float(row.excess),
            }
        )
    return {
        "dimension": name,
        "title": title,
        "expected_rate": expected_rate,
        "srr": r / expected_total if expected_total > 0 else None,
        "explained_share": _explained_share(rate, expected_rate, fleet_rate),
        "test": _chi_square(seg[["n", "r"]], title),
        "segments": segments,
    }


def _contributors(dimensions: list[dict[str, Any]], limit: int = 5) -> list[dict[str, Any]]:
    items = []
    for dim in dimensions:
        for seg in dim["segments"]:
            if seg["parcels"] >= MIN_SEGMENT_PARCELS and seg["excess_returns"] >= 1:
                items.append({"dimension": dim["dimension"], "dimension_title": dim["title"], **seg})
    items.sort(key=lambda s: s["excess_returns"], reverse=True)
    return items[:limit]


def analyze_courier(frame: pd.DataFrame, courier_id: int, courier_name: str | None = None) -> dict[str, Any]:
    """Analyse one courier against the rest of the fleet present in ``frame``.

    ``frame`` holds one row per finalised parcel (delivered or returned) with the columns in
    :data:`REQUIRED_COLUMNS`; ``is_return`` is 1 for a return, 0 for a delivery.
    """
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    data = frame.assign(is_return=frame["is_return"].astype(int))
    mine = data[data["courier_id"] == courier_id].reset_index(drop=True)
    others = data[data["courier_id"] != courier_id].reset_index(drop=True)
    n, r = len(mine), int(mine["is_return"].sum())
    n_o, r_o = len(others), int(others["is_return"].sum())
    rate = r / n if n else None
    fleet_rate = r_o / n_o if n_o else None
    interval = wilson_interval(r, n)

    result: dict[str, Any] = {
        "courier_id": courier_id,
        "courier_name": courier_name,
        "finalized": n,
        "returns": r,
        "return_rate": rate,
        "return_rate_ci": list(interval) if interval else None,
        "fleet": {"finalized": n_o, "returns": r_o, "return_rate": fleet_rate},
        "raw_test": None,
        "adjusted": None,
        "dimensions": [],
        "contributors": [],
        "verdict": None,
        "caveat": CAVEAT,
        "method": {"min_finalized": MIN_FINALIZED, "min_benchmark": MIN_BENCHMARK, "alpha": ALPHA},
    }
    if n < MIN_FINALIZED or n_o < MIN_FINALIZED or rate is None or fleet_rate is None:
        result["verdict"] = _verdict(
            "INSUFFICIENT_DATA",
            f"Il faut au moins {MIN_FINALIZED} colis finalisés pour le livreur et pour le reste de la flotte "
            f"(actuellement {n} et {n_o}). Élargissez la période.",
        )
        return _clean(result)

    pooled = (r + r_o) / (n + n_o)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n + 1 / n_o))
    z_raw = (rate - fleet_rate) / se if se > 0 else 0.0
    p_raw = float(2 * stats.norm.sf(abs(z_raw)))
    result["raw_test"] = {"difference": rate - fleet_rate, "z": z_raw, "p_value": p_raw}

    probabilities, bench_n, strata = _expected_probabilities(mine, others, fleet_rate)
    expected = float(probabilities.sum())
    sd = math.sqrt(_expectation_variance(probabilities, bench_n, strata))
    z_adj = (r - expected) / sd if sd > 0 else 0.0
    p_adj = float(2 * stats.norm.sf(abs(z_adj)))
    srr = r / expected if expected > 0 else None
    expected_rate = expected / n
    result["adjusted"] = {
        "expected_returns": expected,
        "expected_rate": expected_rate,
        "excess_returns": r - expected,
        "srr": srr,
        "srr_ci": [max(0.0, (r - Z95 * sd) / expected), (r + Z95 * sd) / expected] if expected > 0 else None,
        "z": z_adj,
        "p_value": p_adj,
        "explained_share": _explained_share(rate, expected_rate, fleet_rate),
    }
    dimensions = [_dimension(mine, others, spec, fleet_rate) for spec in DIMENSIONS]
    result["dimensions"] = dimensions
    contributors = _contributors(dimensions)
    result["contributors"] = contributors

    explained = result["adjusted"]["explained_share"]
    if srr is not None and srr > 1 and p_adj < ALPHA:
        # Checked first: an easy portfolio can hide an excess behind a normal-looking raw rate.
        context = (
            f"Son taux brut ({_pct(rate)}) paraît normal face aux autres livreurs ({_pct(fleet_rate)}), "
            "mais ses vendeurs et secteurs devraient donner moins de retours. "
            if rate <= fleet_rate
            else ""
        )
        verdict = _verdict(
            "EXCESS_NOT_EXPLAINED",
            f"{context}À vendeurs et secteurs comparables, on attendait {_fr(expected, 1)} retours ; {r} ont été "
            f"observés (ratio {_fr(srr, 2)}, {_p(p_adj)}). L'écart persiste quel que soit le portefeuille : un "
            "facteur propre à la tournée ou au livreur est probable, à vérifier sur le terrain.",
        )
    elif rate <= fleet_rate:
        verdict = _verdict(
            "NO_EXCESS",
            f"Taux de retour de {_pct(rate)}, inférieur ou égal à celui des autres livreurs ({_pct(fleet_rate)}), "
            f"et rien d'anormal à portefeuille comparable (ratio {_fr(srr, 2) if srr is not None else '—'}).",
        )
    elif p_raw >= ALPHA:
        verdict = _verdict(
            "NOT_SIGNIFICANT",
            f"{_pct(rate)} contre {_pct(fleet_rate)} pour les autres livreurs, mais l'écart reste compatible "
            f"avec le hasard ({_p(p_raw)}).",
        )
    elif explained is not None and explained >= MIN_EXPLAINED_SHARE:
        top = ""
        if contributors:
            first = contributors[0]
            top = (
                f" Premier contributeur : {first['label']} ({first['returns']} retours pour "
                f"{_fr(first['expected_returns'], 1)} attendus chez les autres livreurs)."
            )
        ratio_text = _fr(srr, 2) if srr is not None else "—"
        verdict = _verdict(
            "EXPLAINED_BY_MIX",
            f"Le taux brut ({_pct(rate)}) dépasse celui des autres livreurs ({_pct(fleet_rate)}), mais à vendeurs "
            f"et secteurs comparables on attendait {_pct(expected_rate)} (ratio ajusté {ratio_text}, {_p(p_adj)}). "
            f"Le portefeuille explique {_pct(explained)} de l'écart.{top}",
        )
    else:
        ratio_text = _fr(srr, 2) if srr is not None else "—"
        verdict = _verdict(
            "TO_CONFIRM",
            f"Le taux brut ({_pct(rate)}) dépasse nettement celui des autres livreurs ({_pct(fleet_rate)}) et le "
            f"portefeuille n'explique pas l'écart (attendu {_pct(expected_rate)}, ratio {ratio_text}), mais après "
            f"ajustement l'excès n'est pas statistiquement établi ({_p(p_adj)}). Élargissez la période avant de "
            "conclure.",
        )
    result["verdict"] = verdict
    return _clean(result)
