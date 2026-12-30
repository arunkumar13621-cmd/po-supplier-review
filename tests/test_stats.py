import math

from posr.stats import median_p90, two_by_two, wilson


def test_wilson_matches_a_known_value():
    lo, hi = wilson(81, 263)
    assert math.isclose(lo, 0.2553, abs_tol=1e-4) and math.isclose(hi, 0.3662, abs_tol=1e-4)


def test_wilson_handles_zero_and_full():
    assert wilson(0, 10)[0] == 0 or wilson(0, 10)[0] < 1e-12
    assert wilson(10, 10)[1] > 0.99


def test_two_by_two_risk_ratio():
    t = two_by_two(20, 80, 10, 90)
    assert math.isclose(t["risk_ratio"], 2.0)


def test_median_p90_ignores_missing():
    assert median_p90([1, 2, 3, None]) == (2.0, 2.8)
