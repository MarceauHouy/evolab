"""Validation of the Wright–Fisher locus model against exact and analytical results."""
import math

import numpy as np
import pytest
from scipy import stats

from evolab import Simulation
from evolab.core.registry import get_model
from evolab.models.wf_locus import deterministic_equilibrium, kimura_fixation
from conftest import protocol, run, within

WF = get_model("wf_locus")


def theory(params, G, ivs=None):
    return WF.theory(WF.validate_params(params), G, ivs)


def tseries(th, obs, kind):
    return next(s.data for s in th.series if s.observable == obs and s.kind == kind)


# ---------- Hardy–Weinberg ---------------------------------------------------------------
def test_hardy_weinberg_reached_in_one_generation_deterministic():
    th = theory({"N": 1000, "p0": [0.3, 0.7], "F_init": 1.0}, 3)
    geno = tseries(th, "geno", "deterministic")[:, 0]
    assert np.allclose(geno[0], [0.3, 0.0, 0.7])
    assert np.allclose(geno[1], [0.09, 0.42, 0.49], atol=1e-12)
    assert np.allclose(geno[2], geno[1])


def test_inbreeding_genotype_frequencies():
    th = theory({"N": 1000, "p0": [0.3, 0.7], "F_mating": 0.5}, 2)
    g = tseries(th, "geno", "deterministic")[1, 0]
    F, p, q = 0.5, 0.3, 0.7
    assert np.allclose(g, [p * p * (1 - F) + p * F, 2 * p * q * (1 - F), q * q * (1 - F) + q * F])


def test_hwe_test_false_positive_rate_is_nominal():
    rs = run("wf_locus", {"N": 2000, "p0": [0.4, 0.6]}, replicates=200, generations=20, seed=11)
    pv = rs.series("g", "hwe_p")[:, 1:, 0].ravel()
    rate = np.mean(pv < 0.05)
    assert 0.035 <= rate <= 0.065, rate


def test_initial_genotype_allocation_matches_allele_frequency():
    m = WF(WF.validate_params({"N": 10, "p0": [0.5, 0.5]}), None)
    assert m._freqs(m.counts)[0, 0, 0] == 0.5
    m = WF(WF.validate_params({"N": 7, "p0": [0.3, 0.7], "F_init": 1.0}), None)
    assert m.counts[0, 0, 1] == 0  # no heterozygotes


# ---------- Neutral drift: exact Markov chain ------------------------------------------------
def exact_neutral_chain(N, p0, u, v, G):
    """Distribution of A1 copies under binomial sampling of 2N genes after mutation."""
    n = 2 * N
    i = np.arange(n + 1)
    p = i / n
    pm = p * (1 - u) + (1 - p) * v
    T = stats.binom.pmf(i[None, :], n, pm[:, None])
    dist = np.zeros(n + 1)
    dist[int(round(p0 * n))] = 1
    EH, VarP = [], []
    for _ in range(G + 1):
        EH.append(np.sum(dist * 2 * p * (1 - p)))
        VarP.append(np.sum(dist * p * p) - np.sum(dist * p) ** 2)
        dist = dist @ T
    return np.array(EH), np.array(VarP)


@pytest.mark.parametrize("u,v", [(0, 0), (0.01, 0.02)])
def test_neutral_moments_exact_against_markov_chain(u, v):
    N, G = 6, 40
    th = theory({"N": N, "p0": [0.25, 0.75], "u": u, "v": v}, G)
    EH, VarP = exact_neutral_chain(N, 0.25, u, v, G)
    assert np.allclose(tseries(th, "H_exp", "expectation")[:, 0], EH, atol=1e-12)
    assert np.allclose(tseries(th, "p", "variance")[:, 0, 0], VarP, atol=1e-12)


def test_neutral_drift_monte_carlo_matches_theory():
    N, G, R = 40, 30, 3000
    rs = run("wf_locus", {"N": N, "p0": [0.3, 0.7]}, replicates=R, generations=G, seed=3)
    p = rs.series("g", "p")[:, :, 0, 0]
    H = rs.series("g", "H_exp")[:, :, 0]
    th = theory({"N": N, "p0": [0.3, 0.7]}, G)
    EH = tseries(th, "H_exp", "expectation")[:, 0]
    V = tseries(th, "p", "variance")[:, 0, 0]
    for t in (1, 10, 30):
        within(p[:, t].mean(), 0.3, p[:, t].std(ddof=1) / math.sqrt(R))
        within(H[:, t].mean(), EH[t], H[:, t].std(ddof=1) / math.sqrt(R))
        assert abs(p[:, t].var(ddof=1) / V[t] - 1) < 0.12
    assert np.allclose(EH, 0.42 * (1 - 1 / (2 * N)) ** np.arange(G + 1))


def test_bottleneck_expectation_uses_size_history():
    sched = [{"generation": 5, "N": 4}, {"generation": 8, "N": 100}]
    th = theory({"N": 100, "p0": [0.5, 0.5], "size_schedule": sched}, 12)
    H = tseries(th, "H_exp", "expectation")[:, 0]
    sizes = [100] * 4 + [4] * 3 + [100] * 5  # sizes of generations 1..12
    expect = 0.5 * np.cumprod([1] + [1 - 1 / (2 * n) for n in sizes])
    assert np.allclose(H, expect)
    rs = run("wf_locus", {"N": 100, "size_schedule": sched}, generations=12)
    assert list(rs.series("g", "N")[0, :, 0]) == [100] * 5 + [4] * 3 + [100] * 5


def test_founders():
    rs = run("wf_locus", {"N": 200, "founders": 3, "alleles": 3, "p0": [0.5, 0.3, 0.2]}, replicates=400, generations=1, seed=8)
    assert np.all(rs.series("g", "N")[:, 0, 0] == 3)
    assert np.all(rs.series("g", "N")[:, 1, 0] == 200)
    # P(allele with frequency 0.2 absent from 6 gene copies) = 0.8^6
    absent = np.mean(rs.series("g", "p")[:, 0, 0, 2] == 0)
    within(absent, 0.8 ** 6, math.sqrt(0.8 ** 6 * (1 - 0.8 ** 6) / 400))
    th = theory({"N": 200, "founders": 3, "alleles": 3, "p0": [0.5, 0.3, 0.2]}, 1)
    val = next(v.value for v in th.values if v.id == "founder_alleles")
    assert val == pytest.approx(3 - 0.5 ** 6 - 0.7 ** 6 - 0.8 ** 6)


# ---------- Selection ----------------------------------------------------------------------
@pytest.mark.parametrize("s,h", [(0.1, 0.5), (0.1, 1.0), (0.1, 0.0), (-0.05, 0.3), (0.2, 1.5)])
def test_one_generation_selection_recursion(s, h):
    p = 0.3
    th = theory({"N": 1000, "p0": [p, 1 - p], "s": s, "h": h}, 1)
    q = 1 - p
    w11, w12 = 1 + s, 1 + h * s
    wbar = p * p * w11 + 2 * p * q * w12 + q * q
    expected = (p * p * w11 + p * q * w12) / wbar
    assert tseries(th, "p", "deterministic")[1, 0, 0] == pytest.approx(expected, abs=1e-12)


def genotype_chain_fixation(N, p0, s, h):
    """Exact fixation probability of A1 for the model's life cycle, with genotype counts as state."""
    states = [(a, b, N - a - b) for a in range(N + 1) for b in range(N + 1 - a)]
    index = {st: k for k, st in enumerate(states)}
    w = np.array([1 + s, 1 + h * s, 1.0])
    T = np.zeros((len(states), len(states)))
    X = np.array(states)
    for k, (a, b, c) in enumerate(states):
        cw = np.array([a, b, c]) * w
        ps = (cw[0] + cw[1] / 2) / cw.sum()
        P = np.array([ps * ps, 2 * ps * (1 - ps), (1 - ps) ** 2])
        T[k] = stats.multinomial.pmf(X, N, P)
    fixed, lost = index[(N, 0, 0)], index[(0, 0, N)]
    trans = [k for k in range(len(states)) if k not in (fixed, lost)]
    Q = T[np.ix_(trans, trans)]
    b = T[np.ix_(trans, [fixed])][:, 0]
    u = np.linalg.solve(np.eye(len(trans)) - Q, b)
    m = WF(WF.validate_params({"N": N, "p0": [p0, 1 - p0]}), None)
    start = tuple(int(x) for x in m.counts[0, 0])
    return u[trans.index(index[start])]


def test_fixation_probability_matches_exact_chain_with_dominance():
    N, p0, s, h = 8, 0.25, 0.3, 0.8
    exact = genotype_chain_fixation(N, p0, s, h)
    R = 4000
    rs = run("wf_locus", {"N": N, "p0": [p0, 1 - p0], "s": s, "h": h}, replicates=R, generations=400, seed=21)
    final = rs.series("g", "p")[:, -1, 0, 0]
    assert np.all((final == 0) | (final == 1))
    within(np.mean(final == 1), exact, math.sqrt(exact * (1 - exact) / R))


def test_neutral_fixation_probability_is_p0():
    R = 3000
    rs = run("wf_locus", {"N": 15, "p0": [0.2, 0.8]}, replicates=R, generations=600, seed=4)
    final = rs.series("g", "p")[:, -1, 0, 0]
    within(np.mean(final == 1), 0.2, math.sqrt(0.16 / R))
    fix = [e for e in rs.events if e["type"] == "fixation" and e["allele"] == 0]
    assert len(fix) == int(np.sum(final == 1))


def test_kimura_formula_closed_form_and_limits():
    for p, N, s in [(0.1, 50, 0.05), (0.01, 500, 0.01), (0.5, 20, -0.1)]:
        exact = -math.expm1(-2 * N * s * p) / -math.expm1(-2 * N * s)
        assert kimura_fixation(p, N, s, 0.5) == pytest.approx(exact, rel=1e-8)
    assert kimura_fixation(0.3, 100, 1e-9, 0.5) == pytest.approx(0.3, abs=1e-6)
    assert kimura_fixation(0.01, 1000, -0.5, 0.5) < 1e-100


def test_kimura_approximation_against_simulation_dominant():
    N, p0, s, h = 50, 0.1, 0.05, 1.0
    R = 2000
    rs = run("wf_locus", {"N": N, "p0": [p0, 1 - p0], "s": s, "h": h}, replicates=R, generations=1500, seed=31)
    final = rs.series("g", "p")[:, -1, 0, 0]
    seg = np.mean((final > 0) & (final < 1))
    assert seg < 0.01
    u = kimura_fixation(p0, N, s, h)
    # diffusion approximation: allow its own small error on top of Monte Carlo error
    assert abs(np.mean(final == 1) - u) < 4 * math.sqrt(u * (1 - u) / R) + 0.02


# ---------- Mutation ------------------------------------------------------------------------
def test_mutation_selection_balance():
    v, s = 1e-4, -0.1
    eq_rec = deterministic_equilibrium(WF.validate_params({"p0": [0.0, 1.0], "s": s, "h": 0.0, "v": v}))
    eq_add = deterministic_equilibrium(WF.validate_params({"p0": [0.0, 1.0], "s": s, "h": 0.5, "v": v}))
    assert eq_rec == pytest.approx(math.sqrt(v / -s), rel=0.03)
    assert eq_add == pytest.approx(v / (0.5 * -s), rel=0.03)
    rs = run("wf_locus", {"N": 50000, "p0": [0.0, 1.0], "s": s, "h": 0.5, "v": v}, replicates=3, generations=800, seed=6)
    late = rs.series("g", "p")[:, 400:, 0, 0].mean()
    assert late == pytest.approx(eq_add, rel=0.15)


def test_mutation_only_deterministic_approach():
    u, v = 0.01, 0.03
    th = theory({"p0": [1.0, 0.0], "u": u, "v": v}, 200)
    p = tseries(th, "p", "deterministic")[:, 0, 0]
    t = np.arange(201)
    exact = v / (u + v) + (1 - v / (u + v)) * (1 - u - v) ** t
    assert np.allclose(p, exact, atol=1e-12)


def test_k_allele_mutation_drift_equilibrium():
    N, u, k = 50, 0.005, 4
    th = theory({"N": N, "alleles": k, "p0": [1, 0, 0, 0], "u": u}, 3000)
    H = tseries(th, "H_exp", "expectation")[-1, 0]
    theta = 4 * N * u
    approx = theta / (1 + theta * k / (k - 1))
    assert H == pytest.approx(approx, rel=0.05)  # Kimura–Crow is a diffusion approximation


# ---------- Migration and structure ------------------------------------------------------------
def test_two_deme_migration_deterministic():
    m = 0.1
    th = theory({"demes": 2, "N": 100, "p0_demes": [[1, 0], [0, 1]], "m": m}, 30)
    p = tseries(th, "p", "deterministic")[:, :, 0]
    assert np.allclose(p[:, 0] - p[:, 1], (1 - 2 * m) ** np.arange(31))
    assert np.allclose(p.mean(1), 0.5)


def test_island_model_differentiation_ordering():
    gst = {}
    for m in (0.001, 0.01, 0.1):
        rs = run("wf_locus", {"demes": 10, "N": 50, "m": m}, replicates=6, generations=1200, seed=13)
        gst[m] = np.nanmean(rs.series("g", "G_ST")[:, 600:])
    assert gst[0.001] > gst[0.01] > gst[0.1]
    approx = 1 / (1 + 4 * 50 * 0.01)
    assert 0.5 * approx < gst[0.01] < 1.5 * approx, gst


def test_stepping_stone_matrix_rows_sum_to_one():
    from evolab.models.wf_locus import dispersal_matrix
    for mm in ("island", "stepping_stone", "stepping_stone_circular"):
        M = dispersal_matrix(WF.validate_params({"demes": 5, "m": 0.3, "migration_model": mm}))
        assert np.allclose(M.sum(1), 1) and np.allclose(np.diag(M), 0.7)


# ---------- Regulated demography -----------------------------------------------------------------
def test_regulated_equilibrium_and_extinction():
    th = theory({"demography": "regulated", "N": 10, "K": 500, "R0": 2.0}, 200)
    N = tseries(th, "N", "deterministic")[:, 0]
    assert N[-1] == pytest.approx(500, rel=1e-6)
    rs = run("wf_locus", {"demography": "regulated", "N": 50, "K": 100, "R0": 1.5, "p0": [1.0, 0.0], "s": -0.6},
             replicates=5, generations=100, seed=2)
    assert all(rs.series("g", "N_total")[:, -1] == 0)
    assert sum(e["type"] == "extinction" for e in rs.events) == 5
    assert np.all(np.isnan(rs.series("g", "p")[:, -1]))


def test_frequency_dependence_stable_polymorphism():
    th = theory({"N": 1000, "p0": [0.1, 0.9], "fd_strength": 1.0}, 500)
    assert tseries(th, "p", "deterministic")[-1, 0, 0] == pytest.approx(0.5, abs=1e-6)
    th = theory({"N": 1000, "p0": [0.4, 0.6], "fd_strength": -1.0}, 2000)
    assert tseries(th, "p", "deterministic")[-1, 0, 0] < 1e-3


def test_overdominance_equilibrium_value():
    s, h = 0.1, 2.0  # w11 = 1.1, w12 = 1.2, w22 = 1
    th = theory({"p0": [0.1, 0.9], "s": s, "h": h}, 10)
    val = next(v.value for v in th.values if v.id == "p_poly")
    assert val == pytest.approx((1.2 - 1) / (2 * 1.2 - 1.1 - 1))
    th = theory({"p0": [0.1, 0.9], "s": s, "h": h}, 3000)
    assert tseries(th, "p", "deterministic")[-1, 0, 0] == pytest.approx(val, abs=1e-6)
