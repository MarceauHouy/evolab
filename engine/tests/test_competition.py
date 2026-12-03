"""Leslie–Gower competition."""
import numpy as np
import pytest

from evolab.core.registry import get_model
from conftest import run

CO = get_model("competition")


def test_interior_equilibrium_and_coexistence():
    q = CO.validate_params({"N1_0": 10, "N2_0": 300})
    th = CO.theory(q, 500)
    vals = {v.id: v.value for v in th.values}
    assert vals["outcome"] == "stable coexistence"
    N1 = next(s.data for s in th.series if s.observable == "N1")[-1]
    N2 = next(s.data for s in th.series if s.observable == "N2")[-1]
    assert N1 == pytest.approx(vals["N1_eq"], rel=1e-6) and N2 == pytest.approx(vals["N2_eq"], rel=1e-6)


def test_competitive_exclusion():
    q = CO.validate_params({"a21": 0.003})
    th = CO.theory(q, 2000)
    assert {v.id: v.value for v in th.values}["outcome"] == "population 1 excludes population 2"
    assert next(s.data for s in th.series if s.observable == "N2")[-1] < 1e-6


def test_priority_effect_stochastic_outcomes_vary():
    rs = run("competition", {"a12": 0.003, "a21": 0.003}, replicates=40, generations=300, seed=3)
    f = rs.series("g", "freq1")[:, -1]
    assert np.nanmin(f) == 0 and np.nanmax(f) == 1  # each population wins in some replicates
    assert any(e["type"] == "extinction_population" for e in rs.events)


def test_single_species_carrying_capacity():
    th = CO.theory(CO.validate_params({"N2_0": 0, "lambda1": 3.0, "a11": 0.01}), 300)
    assert next(s.data for s in th.series if s.observable == "N1")[-1] == pytest.approx(200)
