"""Moran process and haploid Wright–Fisher against exact birth–death chains."""
import math

import numpy as np
import pytest
from scipy import stats

from evolab.core.registry import get_model
from conftest import run, within

MO = get_model("moran")


def chain(N, r, dA, dB, u, v):
    """One-event transition matrix of the Moran chain on the count of A."""
    i = np.arange(N + 1, dtype=float)
    b = r * i / (r * i + (N - i))
    a = b * (1 - u) + (1 - b) * v
    d = dA * i / (dA * i + dB * (N - i))
    up, down = a * (1 - d), (1 - a) * d
    T = np.diag(1 - up - down)
    T[np.arange(N), np.arange(1, N + 1)] = up[:-1]
    T[np.arange(1, N + 1), np.arange(N)] = down[1:]
    return T


@pytest.mark.parametrize("u,v", [(0, 0), (0.02, 0.01)])
def test_moran_expected_heterozygosity_exact(u, v):
    N, G = 12, 30
    T = np.linalg.matrix_power(chain(N, 1, 1, 1, u, v), N)
    dist = np.zeros(N + 1)
    dist[4] = 1
    x = np.arange(N + 1) / N
    H = []
    for _ in range(G + 1):
        H.append(np.sum(dist * 2 * x * (1 - x)))
        dist = dist @ T
    th = MO.theory(MO.validate_params({"N": N, "p0": 4 / N, "u": u, "v": v}), G)
    assert np.allclose(next(s.data for s in th.series if s.observable == "H"), H, atol=1e-12)


def test_moran_fixation_and_absorption_time_exact():
    N, r, dA, dB = 15, 1.3, 1.0, 1.2
    T = chain(N, r, dA, dB, 0, 0)
    trans = list(range(1, N))
    Q = T[np.ix_(trans, trans)]
    Nmat = np.linalg.inv(np.eye(N - 1) - Q)
    fix = Nmat @ T[np.ix_(trans, [N])][:, 0]
    tabs = Nmat.sum(1) / N
    th = MO.theory(MO.validate_params({"N": N, "p0": 5 / N, "r": r, "d_A": dA, "d_B": dB}), 10)
    vals = {v.id: v.value for v in th.values}
    assert vals["fix_prob_A"] == pytest.approx(fix[4], rel=1e-10)
    assert vals["t_abs"] == pytest.approx(tabs[4], rel=1e-8)


def test_moran_simulation_matches_exact_fixation():
    N, R = 10, 3000
    rs = run("moran", {"N": N, "p0": 0.3, "r": 1.5}, replicates=R, generations=300, seed=17)
    final = rs.series("g", "p")[:, -1]
    th = MO.theory(MO.validate_params({"N": N, "p0": 0.3, "r": 1.5}), 300)
    u = next(v.value for v in th.values if v.id == "fix_prob_A")
    within(np.mean(final == 1), u, math.sqrt(u * (1 - u) / R))


def test_moran_drift_twice_as_fast_as_wright_fisher():
    N, G, R = 50, 40, 2000
    mo = run("moran", {"N": N, "p0": 0.5}, replicates=R, generations=G, seed=1)
    wf = run("moran", {"N": N, "p0": 0.5, "scheme": "wright_fisher"}, replicates=R, generations=G, seed=1)
    Hm, Hw = mo.series("g", "H")[:, G], wf.series("g", "H")[:, G]
    within(Hm.mean(), 0.5 * (1 - 2 / N ** 2) ** (N * G), Hm.std() / math.sqrt(R))
    within(Hw.mean(), 0.5 * (1 - 1 / N) ** G, Hw.std() / math.sqrt(R))


def test_wright_fisher_scheme_exact_moments():
    N, G = 8, 25
    i = np.arange(N + 1)
    T = stats.binom.pmf(i[None, :], N, (i / N * 0.98 + (1 - i / N) * 0.01)[:, None])
    dist = np.zeros(N + 1)
    dist[2] = 1
    H = []
    for _ in range(G + 1):
        H.append(np.sum(dist * 2 * (i / N) * (1 - i / N)))
        dist = dist @ T
    th = MO.theory(MO.validate_params({"N": N, "p0": 0.25, "u": 0.02, "v": 0.01, "scheme": "wright_fisher"}), G)
    assert np.allclose(next(s.data for s in th.series if s.observable == "H"), H, atol=1e-12)
