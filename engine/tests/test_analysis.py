"""End-to-end analyses on simulated runs."""
import json

import pytest

from evolab.analysis import analyze
from evolab.core.simulation import ResultSet
from conftest import run


def test_summary_and_pairwise():
    rs = run("wf_locus", {"N": 50, "p0": [0.1, 0.9], "s": 0.0},
             groups=[{"id": "c", "label": "Control", "role": "control"},
                     {"id": "s", "label": "Selected", "overrides": {"s": 0.3}},
                     {"id": "d", "label": "Selected less", "overrides": {"s": 0.1}}],
             replicates=20, generations=40, seed=1)
    out = analyze(rs, {"kind": "summary", "var": {"obs": "p", "component": 0}})
    json.dumps(out, allow_nan=False)
    assert [r["group"] for r in out["rows"]] == ["c", "s", "d"]
    assert out["pairwise"][0]["versus"] == "c" and out["pairwise"][0]["difference"] > 0
    assert out["omnibus"]["anova_p"] < 0.05
    assert "causation" not in out["caution"] or "design" in out["caution"]


def test_fixation_and_ne_estimate():
    rs = run("wf_locus", {"N": 40, "p0": [0.5, 0.5]}, replicates=2000, generations=60, seed=2)
    ne = analyze(rs, {"kind": "ne", "gen_from": 1, "gen_to": 40})
    assert ne["results"][0]["Ne"] == pytest.approx(40, rel=0.08)
    fx = analyze(rs, {"kind": "fixation"})
    r = fx["results"][0]
    assert r["fixed"] + r["lost"] + r["segregating"] == 2000
    assert r["theory"][0]["value"] == 0.5


def test_breeder_analysis_price_slope_near_one():
    rs = run("quantitative", {"N": 800, "loci": 50, "selection": "truncation"}, replicates=10, generations=10, seed=3)
    out = analyze(rs, {"kind": "breeder"})
    slope = out["results"][0]["R_on_price"]["slope"]
    assert 0.8 < slope < 1.2
    assert out["results"][0]["realized_h2"]["slope"] > 0.2


def test_timeseries_and_regression_on_loaded_run():
    rs = run("moran", {"N": 30}, replicates=10, generations=20)
    back = ResultSet.from_document(json.loads(json.dumps(rs.to_document())))
    ts = analyze(back, {"kind": "timeseries", "var": {"obs": "H"}})
    assert len(ts["groups"]["g"]["mean"]) == 21
    rg = analyze(back, {"kind": "regression", "y": {"obs": "H"}, "log_y": True})
    assert rg["results"][0]["slope"] < 0


def test_invalid_analysis_requests():
    rs = run("competition", {}, generations=5)
    with pytest.raises(ValueError):
        analyze(rs, {"kind": "fixation"})
    with pytest.raises(ValueError):
        analyze(rs, {"kind": "nope"})
    with pytest.raises(ValueError):
        analyze(rs, {"kind": "summary", "var": {"obs": "N1"}, "generation": 99})


def test_ne_bootstrap_interval_coverage():
    """The replicate-bootstrap CI for N_e should cover the true N close to its nominal 95 %."""
    N, covered, sims = 50, 0, 30
    for seed in range(sims):
        rs = run("wf_locus", {"N": N, "p0": [0.5, 0.5]}, replicates=20, generations=150, seed=100 + seed)
        r = analyze(rs, {"kind": "ne", "bootstrap": 400})["results"][0]
        hi = r["Ne_high"] if r["Ne_high"] is not None else float("inf")
        covered += r["Ne_low"] <= N <= hi
    assert covered / sims >= 0.8


def test_regression_ci_is_calibrated_under_neutral_drift():
    """Neutral drift: E[slope of p on t] = 0. The replicate-level CI must cover 0 about 95 % of the time."""
    covered, sims = 0, 60
    for seed in range(sims):
        rs = run("wf_locus", {"N": 200, "p0": [0.5, 0.5]}, replicates=15, generations=50, seed=500 + seed)
        r = analyze(rs, {"kind": "regression", "y": {"obs": "p", "component": 0}})["results"][0]
        covered += r["slope_ci_low"] <= 0 <= r["slope_ci_high"]
    assert covered / sims >= 0.85


def test_regression_mean_slope_equals_slope_of_mean_trajectory():
    import numpy as np
    rs = run("moran", {"N": 40}, replicates=12, generations=30, seed=2)
    r = analyze(rs, {"kind": "regression", "y": {"obs": "H"}})["results"][0]
    H = rs.series("g", "H")
    assert r["slope"] == pytest.approx(np.polyfit(np.arange(31), H.mean(0), 1)[0], rel=1e-9)
