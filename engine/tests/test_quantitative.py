"""Quantitative genetics: variance components, breeder's equation, Robertson–Price, drift."""
import math

import numpy as np
import pytest
from scipy import stats

from evolab.core.registry import get_model
from conftest import run, within

QT = get_model("quantitative")


def test_initial_variance_components():
    rs = run("quantitative", {"N": 2000, "loci": 100, "VG0": 2.0, "VE": 3.0, "mean0": 5.0}, replicates=10, generations=0 or 1)
    VA = rs.series("g", "V_A")[:, 0]
    VE = rs.series("g", "V_E")[:, 0]
    z = rs.series("g", "z_mean")[:, 0]
    assert VA.mean() == pytest.approx(2.0, rel=0.05)
    assert VE.mean() == pytest.approx(3.0, rel=0.05)
    assert z.mean() == pytest.approx(5.0, abs=0.1)


def test_response_equals_robertson_price_in_expectation():
    """E[z̄(t+1) − z̄(t)] = cov(w, A)/w̄ for additive Mendelian inheritance (no mutation)."""
    rs = run("quantitative", {"N": 1000, "loci": 50, "selection": "truncation", "truncation_fraction": 0.3},
             replicates=60, generations=3, seed=2)
    z = rs.series("g", "z_mean")
    pr = rs.series("g", "R_price")
    dev = (z[:, 1:] - z[:, :-1] - pr[:, :-1]).ravel()
    within(dev.mean(), 0.0, dev.std(ddof=1) / math.sqrt(len(dev)))


def test_truncation_selection_differential():
    P_ = 0.2
    rs = run("quantitative", {"N": 5000, "loci": 100, "VG0": 1.0, "VE": 1.0, "selection": "truncation",
                              "truncation_fraction": P_}, replicates=4, generations=1)
    S = rs.series("g", "S")[:, 0]
    i = stats.norm.pdf(stats.norm.ppf(1 - P_)) / P_
    assert S.mean() == pytest.approx(i * math.sqrt(2.0), rel=0.03)


def test_directional_selection_gradient_and_response():
    beta = 0.2
    rs = run("quantitative", {"N": 4000, "loci": 200, "selection": "directional", "beta": beta},
             replicates=10, generations=1, seed=3)
    b = rs.series("g", "beta")[:, 0]
    assert b.mean() == pytest.approx(beta, rel=0.05)  # S = βV_P for W = exp(βz), normal z
    R = (rs.series("g", "z_mean")[:, 1] - rs.series("g", "z_mean")[:, 0])
    within(R.mean(), 1.0 * beta, R.std(ddof=1) / math.sqrt(10) + 0.01)


def test_stabilizing_gradient_negative_disruptive_positive():
    st = run("quantitative", {"N": 3000, "selection": "stabilizing", "omega": 1.0}, replicates=3, generations=1)
    di = run("quantitative", {"N": 3000, "selection": "disruptive", "omega": 1.0}, replicates=3, generations=1)
    assert np.all(st.series("g", "gamma")[:, 0] < 0)
    assert np.all(di.series("g", "gamma")[:, 0] > 0)


def test_neutral_additive_variance_decays_with_drift():
    N, G, R = 50, 40, 80
    rs = run("quantitative", {"N": N, "loci": 200, "VG0": 1.0, "VE": 1.0}, replicates=R, generations=G, seed=9)
    VA = rs.series("g", "V_A")
    # E[V_A] ∝ genic variance (1 − 1/(2N))^t, minus the sampling bias of the variance of N individuals
    ratio = VA[:, G].mean() / VA[:, 0].mean()
    assert ratio == pytest.approx((1 - 1 / (2 * N)) ** G, rel=0.1)


def test_offspring_midparent_regression_estimates_h2():
    rs = run("quantitative", {"N": 5000, "loci": 100, "VG0": 1.0, "VE": 3.0}, replicates=4, generations=1, seed=6)
    assert rs.series("g", "h2_po")[:, 1].mean() == pytest.approx(0.25, abs=0.04)


def test_moving_optimum_extinction_and_persistence():
    base = {"N": 300, "demography": "regulated", "R0": 1.5, "K": 300, "loci": 100, "VG0": 0.4, "VE": 0.6,
            "selection": "stabilizing", "omega": 3.0}
    fast = run("quantitative", {**base, "theta_rate": 0.5}, replicates=3, generations=60, seed=1)
    still = run("quantitative", base, replicates=3, generations=60, seed=1)
    assert np.all(fast.series("g", "N")[:, -1] == 0)
    assert any(e["type"] == "extinction" for e in fast.events)
    assert np.all(still.series("g", "N")[:, -1] > 150)


def test_breeder_theory_projection():
    th = QT.theory(QT.validate_params({"selection": "directional", "beta": 0.1, "VG0": 2.0, "VE": 2.0}), 5)
    z = next(s.data for s in th.series if s.observable == "z_mean")
    assert np.allclose(np.diff(z), 0.2)
