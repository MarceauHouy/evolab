"""Deterministic random number generation, replay of interventions, serialisation."""
import json

import numpy as np
import pytest

from evolab import Simulation
from evolab.core.simulation import ResultSet, verify
from evolab.library import list_library
from conftest import protocol

MODELS = {
    "wf_locus": {"N": 30, "s": 0.05},
    "moran": {"N": 30},
    "multilocus": {"N": 50, "selected_locus": 2, "s": 0.1, "selected_p0": 0.2},
    "quantitative": {"N": 60, "loci": 10, "selection": "stabilizing"},
    "spatial": {"width": 6, "height": 3, "K": 10, "gradient": "linear", "s_max": 0.1},
    "sexual_selection": {"N": 200},
    "competition": {},
}


@pytest.mark.parametrize("model", MODELS)
def test_same_seed_same_result(model):
    p = protocol(model, MODELS[model], replicates=3, generations=15, seed=42)
    a, b = Simulation(p), Simulation(p)
    a.step(15), b.step(15)
    ra, rb = a.results(), b.results()
    for k in ra.data["g"]:
        assert np.array_equal(ra.data["g"][k], rb.data["g"][k], equal_nan=True), k


@pytest.mark.parametrize("model", [m for m in MODELS if m != "competition"])
def test_different_seed_different_result(model):
    r1 = Simulation(protocol(model, MODELS[model], replicates=2, generations=15, seed=1))
    r2 = Simulation(protocol(model, MODELS[model], replicates=2, generations=15, seed=2))
    r1.step(15), r2.step(15)
    k = r1.cls.default_plots[0]
    assert not np.array_equal(r1.results().data["g"][k], r2.results().data["g"][k], equal_nan=True)


@pytest.mark.parametrize("model", MODELS)
def test_replicate_independent_of_number_of_replicates(model):
    big = Simulation(protocol(model, MODELS[model], replicates=5, generations=12, seed=9))
    small = Simulation(protocol(model, MODELS[model], replicates=2, generations=12, seed=9))
    big.step(12), small.step(12)
    for k, arr in small.results().data["g"].items():
        assert np.array_equal(arr, big.results().data["g"][k][:2], equal_nan=True), k


def test_group_streams_independent_of_other_groups():
    g1 = [{"id": "a", "label": "A"}]
    g2 = [{"id": "a", "label": "A"}, {"id": "b", "label": "B", "overrides": {"s": 0.2}}]
    s1 = Simulation(protocol("wf_locus", {"N": 20}, groups=g1, replicates=3, generations=20))
    s2 = Simulation(protocol("wf_locus", {"N": 20}, groups=g2, replicates=3, generations=20))
    s1.step(20), s2.step(20)
    assert np.array_equal(s1.results().data["a"]["p"], s2.results().data["a"]["p"], equal_nan=True)


def test_live_interventions_are_replayed_exactly():
    p = protocol("wf_locus", {"N": 50}, replicates=4, generations=40, seed=5)
    sim = Simulation(p)
    sim.step(10)
    sim.intervene("s", 0.2)
    sim.step(15)
    sim.intervene("N", 10)
    sim.step(15)
    doc = json.loads(json.dumps(sim.results().to_document()))
    rep = verify(doc)
    assert rep["identical"], [d for d in rep["details"] if not d["identical"]]
    # and differs from a run without the interventions
    plain = Simulation(p)
    plain.step(40)
    assert not np.array_equal(plain.results().data["g"]["p"], sim.results().data["g"]["p"], equal_nan=True)


def test_invalid_live_intervention_changes_nothing():
    sim = Simulation(protocol("wf_locus", {"N": 50}, groups=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}]))
    with pytest.raises(Exception):
        sim.intervene("s", -5.0)
    with pytest.raises(ValueError):
        sim.intervene("alleles", 3)
    assert all(r["model"].params.s == 0 for r in sim.runners)
    assert sim.live_log == []


def test_scheduled_intervention_applies_between_generations():
    p = protocol("wf_locus", {"N": 100}, generations=10, interventions=[{"generation": 4, "parameter": "N", "value": 7}])
    rs = Simulation(p)
    rs.step(10)
    N = rs.results().series("g", "N")[0, :, 0]
    assert list(N[:5]) == [100] * 5 and list(N[5:]) == [7] * 6


def test_document_roundtrip_and_csv():
    sim = Simulation(protocol("wf_locus", {"N": 20, "demes": 2, "m": 0.1}, replicates=2, generations=5))
    sim.step(5)
    rs = sim.results()
    doc = json.loads(json.dumps(rs.to_document(), allow_nan=False))
    back = ResultSet.from_document(doc)
    for k in rs.data["g"]:
        assert np.array_equal(rs.series("g", k), back.series("g", k), equal_nan=True)
    assert doc["provenance"]["numpy"] and doc["provenance"]["engine_version"]
    csv = rs.to_csv().splitlines()
    assert csv[0].startswith("group,group_label,replicate,generation,p[Deme 1; A1]")
    assert len(csv) == 1 + 2 * 6


def test_library_runs_reproducible_short():
    for p in list_library():
        p = {**p, "generations": min(p["generations"], 3), "replicates": min(p["replicates"], 2)}
        p["interventions"] = [iv for iv in p["interventions"] if iv["generation"] < 3]
        sim = Simulation(p)
        sim.step(3)
        assert verify(json.loads(json.dumps(sim.results().to_document())))["identical"], p["library_id"]


def test_verify_distinguishes_rounding_from_real_differences():
    sim = Simulation(protocol("wf_locus", {"N": 50}, replicates=3, generations=10, seed=4))
    sim.step(10)
    doc = json.loads(json.dumps(sim.results().to_document()))
    assert verify(doc)["status"] == "identical"
    tiny = json.loads(json.dumps(doc))
    tampered = json.loads(json.dumps(doc))
    def poke(d, f):
        grp = d["groups"][0]
        arr = grp["series"]["H_exp"]
        arr[0][5][0] = f(arr[0][5][0])
    poke(tiny, lambda v: v * (1 + 1e-15))
    poke(tampered, lambda v: v + 0.01)
    assert verify(tiny)["status"] == "equivalent"
    assert verify(tampered)["status"] == "different"
