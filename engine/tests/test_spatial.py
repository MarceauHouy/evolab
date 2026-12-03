"""Spatial stepping-stone model."""
import math

import numpy as np
import pytest

from evolab.core.registry import get_model
from conftest import run

SP = get_model("spatial")


def test_deterministic_neutral_uniform_is_stationary():
    th = SP.theory(SP.validate_params({"width": 8, "height": 5, "K": 40, "m": 0.3, "p0": 0.3}), 50)
    cline = next(s.data for s in th.series if s.observable == "cline")
    N = next(s.data for s in th.series if s.observable == "N_total")
    assert np.allclose(cline, 0.3)
    assert np.allclose(N, 8 * 5 * 40)


def test_dispersal_conserves_offspring_without_barrier():
    m = SP(SP.validate_params({"width": 7, "height": 4, "m": 0.6, "neighbourhood": "8"}), None, deterministic=True)
    X = np.random.default_rng(1).random((1, 4, 7))
    assert m._disperse(X).sum() == pytest.approx(X.sum())


def test_barrier_blocks_gene_flow():
    rs = run("spatial", {"width": 11, "height": 4, "K": 30, "m": 0.4, "barrier": True,
                         "initial_pattern": "secondary_contact"}, replicates=2, generations=60)
    cline = rs.series("g", "cline")[:, -1]
    assert np.all(cline[:, :5] == 1) and np.all(cline[:, 6:] == 0)
    assert np.all(np.isnan(cline[:, 5]))


def test_step_cline_width_matches_diffusion_theory():
    s, m = 0.01, 0.5
    q = SP.validate_params({"width": 80, "height": 1, "K": 1000, "m": m, "gradient": "step", "s_max": s, "p0": 0.5})
    th = SP.theory(q, 3000)
    c = next(x.data for x in th.series if x.observable == "cline")[-1]
    width = 1 / np.max(np.diff(c))
    pred = next(v.value for v in th.values if v.id == "cline_width")
    assert pred == pytest.approx(math.sqrt(0.25 * 6 / s))
    assert width == pytest.approx(pred, rel=0.15)


def test_range_expansion_speed_order_of_magnitude():
    rs = run("spatial", {"width": 60, "height": 6, "K": 200, "m": 0.4, "R0": 2.0, "initial_range": "left_edge"},
             replicates=2, generations=80, seed=4)
    front = rs.series("g", "front").mean(0)
    speed = (front[80] - front[30]) / 50
    pred = math.sqrt(2 * math.log(2.0) * 0.2)
    assert 0.5 * pred < speed < 1.5 * pred
