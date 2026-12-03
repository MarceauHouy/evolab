import numpy as np
import pytest

from evolab import Simulation


def protocol(model, params=None, groups=None, replicates=1, generations=10, seed=1, **kw):
    from evolab.core.registry import get_model
    try:
        version = get_model(model).version
    except KeyError:
        version = "1.0.0"
    return {"title": "test", "model": {"id": model, "version": version},
            "parameters": params or {}, "groups": groups if groups is not None else [{"id": "g", "label": "G"}],
            "replicates": replicates, "generations": generations, "seed": seed, **kw}


def run(model, params=None, **kw):
    sim = Simulation(protocol(model, params, **kw))
    sim.step(sim.G)
    return sim.results()


def within(observed, expected, se, k=4.0):
    """Monte Carlo check: |observed − expected| ≤ k standard errors."""
    assert abs(observed - expected) <= k * se, f"{observed} vs {expected} (±{k}×{se})"


@pytest.fixture
def rng():
    return np.random.default_rng(12345)
