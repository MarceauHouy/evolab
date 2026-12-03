"""Statistical estimators against reference values."""
import math

import numpy as np
import pytest
from scipy import stats

from evolab.analysis import stats as st


def test_describe_t_interval():
    x = np.array([2.1, 3.4, 1.9, 5.0, 4.2, np.nan])
    d = st.describe(x)
    a = x[:5]
    assert d["n"] == 5 and d["missing"] == 1
    lo, hi = stats.t.interval(0.95, 4, loc=a.mean(), scale=stats.sem(a))
    assert d["ci_low"] == pytest.approx(lo) and d["ci_high"] == pytest.approx(hi)
    assert st.describe([1.0])["sd"] is None


def test_wilson_reference_values():
    w = st.wilson(0, 10)
    assert w["ci_low"] == 0 and w["ci_high"] == pytest.approx(0.2775, abs=1e-4)
    w = st.wilson(5, 10)
    assert w["ci_low"] == pytest.approx(0.2366, abs=1e-4) and w["ci_high"] == pytest.approx(0.7634, abs=1e-4)


def test_compare_two_welch():
    rng = np.random.default_rng(0)
    x, y = rng.normal(1, 1, 20), rng.normal(0, 2, 30)
    c = st.compare_two(x, y)
    t = stats.ttest_ind(x, y, equal_var=False)
    assert c["welch_p"] == pytest.approx(t.pvalue) and c["welch_t"] == pytest.approx(t.statistic)
    assert c["ci_low"] < c["difference"] < c["ci_high"]
    se = math.sqrt(x.var(ddof=1) / 20 + y.var(ddof=1) / 30)
    assert (c["ci_high"] - c["ci_low"]) / 2 == pytest.approx(stats.t.ppf(0.975, c["welch_df"]) * se)


def test_hedges_g():
    x = np.array([5.0, 6, 7, 8, 9])
    y = np.array([3.0, 4, 5, 6, 7])
    g = st.hedges_g(x, y)["g"]
    d = 2 / math.sqrt(2.5)
    assert g == pytest.approx(d * (1 - 3 / (4 * 10 - 9)))


def test_regression_slope_ci():
    x = np.arange(10.0)
    y = 2 * x + 1 + np.array([0.1, -0.2, 0.05, 0.0, 0.1, -0.1, 0.2, -0.05, 0.0, 0.1])
    r = st.regression(x, y)
    res = stats.linregress(x, y)
    assert r["slope"] == pytest.approx(res.slope)
    assert r["slope_ci_low"] < 2 < r["slope_ci_high"]


def test_compare_many():
    c = st.compare_many([[1, 2, 3], [2, 3, 4], [5, 6, 7.0]])
    f = stats.f_oneway([1, 2, 3], [2, 3, 4], [5, 6, 7.0])
    assert c["anova_p"] == pytest.approx(f.pvalue) and 0 < c["eta2"] < 1


def test_band_handles_nan():
    b = st.band([[1, 2, np.nan], [3, 4, np.nan]])
    assert b["mean"][:2] == [2, 3] and math.isnan(b["mean"][2]) and b["n"] == [2, 2, 0]
