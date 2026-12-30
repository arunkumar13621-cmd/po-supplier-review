"""Small, tested statistics helpers. scipy and statsmodels do the heavy lifting; these keep the outputs consistent."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats as st

Z95 = 1.959963984540054


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """95% Wilson score interval for a proportion."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (centre - half, centre + half)


def two_by_two(a: int, b: int, c: int, d: int) -> dict:
    """Exposed: a events, b non-events. Unexposed: c events, d non-events.
    Pearson chi-squared test of independence (no continuity correction), risk ratio with a log-scale 95% CI,
    odds ratio and Cramer's V."""
    table = np.array([[a, b], [c, d]], dtype=float)
    chi2, p, _, expected = st.chi2_contingency(table, correction=False)
    r1, r0 = a / (a + b), c / (c + d)
    rr = r1 / r0
    se = math.sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))
    odds = (a * d) / (b * c)
    v = math.sqrt(chi2 / table.sum())
    return {"rate_exposed": r1, "rate_unexposed": r0, "n_exposed": a + b, "n_unexposed": c + d,
            "risk_ratio": rr, "rr_low": rr * math.exp(-Z95 * se), "rr_high": rr * math.exp(Z95 * se),
            "odds_ratio": odds, "chi2": float(chi2), "p": float(p), "cramers_v": v,
            "min_expected": float(expected.min())}


def median_p90(values) -> tuple[float, float]:
    """Median and 90th percentile of a numeric series, ignoring missing values."""
    s = pd.Series(values, dtype="float64").dropna()
    if s.empty:
        return (float("nan"), float("nan"))
    return (float(s.median()), float(s.quantile(0.9)))
