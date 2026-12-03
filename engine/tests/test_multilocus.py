"""Recombination and linkage disequilibrium."""
import math

import numpy as np

from evolab import Simulation
from conftest import protocol, run, within


def test_recombinant_gamete_fraction_equals_r():
    """Double heterozygotes in coupling (11/00): a fraction r of gametes must be recombinant (10 or 01)."""
    for r in (0.0, 0.1, 0.35, 0.5):
        sim = Simulation(protocol("multilocus", {"N": 5000, "loci": 2, "r": r, "p0": 0.5}, generations=1, seed=3))
        m = sim.runners[0]["model"]
        hap = np.zeros((10000, 2), np.uint8)
        hap[0::2] = 1  # every individual is 11/00
        m.pop[0] = hap
        m.step()
        g = m.pop[0]
        rec = np.mean(g[:, 0] != g[:, 1])
        within(rec, r, math.sqrt(max(r * (1 - r), 1e-12) / 10000) + 1e-12)


def test_ld_decay_follows_robbins():
    N, r, G, R = 5000, 0.2, 10, 8
    rs = run("multilocus", {"N": N, "loci": 2, "r": r, "p0": 0.5, "initial_ld": "coupling"},
             replicates=R, generations=G, seed=5)
    D = rs.series("g", "D_adj")[:, :, 0].mean(0)
    t = np.arange(G + 1)
    expected = 0.25 * ((1 - r) * (1 - 1 / (2 * N))) ** t
    assert np.max(np.abs(D - expected)) < 0.006


def test_multilocus_distance_composition():
    """Loci k intervals apart recombine with c = (1 − (1 − 2r)^k)/2 (no interference)."""
    sim = Simulation(protocol("multilocus", {"N": 20000, "loci": 4, "r": 0.1, "p0": 0.5}, generations=1, seed=4))
    m = sim.runners[0]["model"]
    hap = np.zeros((40000, 4), np.uint8)
    hap[0::2] = 1
    m.pop[0] = hap
    m.step()
    g = m.pop[0]
    c = np.mean(g[:, 0] != g[:, 3])
    exp = (1 - (1 - 0.2) ** 3) / 2
    within(c, exp, math.sqrt(exp * (1 - exp) / 40000))


def test_no_recombination_preserves_haplotypes():
    rs = run("multilocus", {"N": 300, "loci": 3, "r": 0.0, "initial_ld": "coupling"}, replicates=3, generations=30)
    assert np.all(rs.series("g", "n_hap")[:, -1] <= 2)


def test_hitchhiking_reduces_linked_diversity():
    rs = run("multilocus", {"N": 300, "loci": 7, "r": 0.005, "selected_locus": 4, "selected_p0": 0.2, "s": 0.3},
             replicates=12, generations=120, seed=8)
    sel = rs.series("g", "p")[:, -1, 3]
    H = rs.series("g", "H_exp")[:, -1]
    fixed = sel == 1
    assert fixed.sum() >= 6
    near, far = H[fixed][:, [2, 4]].mean(), H[fixed][:, [0, 6]].mean()
    assert near <= far + 0.02
