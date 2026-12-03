"""Kirkpatrick (1982) model: equilibria lie on the predicted line."""
import numpy as np
import pytest

from evolab.core.registry import get_model
from evolab.models.sexual_selection import _line
from conftest import run

SS = get_model("sexual_selection")


@pytest.mark.parametrize("t0,p0", [(0.2, 0.2), (0.5, 0.25), (0.8, 0.15), (0.3, 0.28)])
def test_deterministic_equilibria_on_kirkpatrick_line(t0, p0):
    s, a = 0.2, 3.0
    th = SS.theory(SS.validate_params({"t0": t0, "p0": p0, "s": s, "a": a, "r": 0.5}), 3000)
    t = next(x.data for x in th.series if x.observable == "t")[-1]
    p = next(x.data for x in th.series if x.observable == "p")[-1]
    lo, hi = _line(s, a)
    if lo < p < hi:
        assert t == pytest.approx((p - lo) / (hi - lo), abs=2e-3)
    elif p <= lo:
        assert t < 1e-3
    else:
        assert t > 1 - 1e-3


def test_line_formula_matches_secondary_source():
    """Kuijper et al. (2012) eq. A4: p = s(1 + (a(1−s) − 1)t)/((1−s)(a−1))."""
    s, a = 0.15, 4.0
    lo, hi = _line(s, a)
    for t in (0.0, 0.3, 1.0):
        assert lo + t * (hi - lo) == pytest.approx(s * (1 + (a * (1 - s) - 1) * t) / ((1 - s) * (a - 1)))


def test_choice_builds_positive_linkage_disequilibrium():
    rs = run("sexual_selection", {"N": 20000, "t0": 0.5, "p0": 0.5, "s": 0.1, "a": 4.0}, replicates=3, generations=5)
    assert np.all(rs.series("g", "D")[:, 1:] > 0)


def test_ornament_lost_without_preference():
    rs = run("sexual_selection", {"N": 2000, "t0": 0.5, "p0": 0.0, "s": 0.3, "a": 3.0}, replicates=3, generations=80)
    assert np.all(rs.series("g", "t")[:, -1] < 0.02)


def test_stochastic_mean_tracks_deterministic():
    q = {"N": 50000, "t0": 0.3, "p0": 0.4, "s": 0.2, "a": 3.0}
    rs = run("sexual_selection", q, replicates=3, generations=10, seed=2)
    th = SS.theory(SS.validate_params(q), 10)
    t_det = next(x.data for x in th.series if x.observable == "t")
    assert np.max(np.abs(rs.series("g", "t").mean(0) - t_det)) < 0.01
