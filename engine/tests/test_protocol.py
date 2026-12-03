"""Protocol validation, boundary conditions and invalid parameters."""
import pytest

from evolab.core.protocol import validate_protocol
from evolab.library import list_library
from conftest import protocol


def errors(**kw):
    return validate_protocol(protocol(**kw))


def test_valid_protocol():
    assert errors(model="wf_locus") == []


@pytest.mark.parametrize("params,fragment", [
    ({"N": 0}, "N"),
    ({"p0": [0.6, 0.6]}, "sum to 1"),
    ({"p0": [0.5, 0.3, 0.2]}, "2 values"),
    ({"s": -1.5}, "s"),
    ({"s": 1.0, "h": -2}, "1 + h·s"),
    ({"u": 0.7, "v": 0.6}, "u + v"),
    ({"migration_model": "custom", "demes": 2}, "migration_matrix"),
    ({"migration_model": "custom", "demes": 2, "migration_matrix": [[0.5, 0.4], [0, 1]]}, "rows summing"),
    ({"fitness_matrix": [[1, 2], [1, 1]]}, "symmetric"),
    ({"size_schedule": [{"generation": 0, "N": 5}]}, "generation"),
    ({"unknown_parameter": 1}, "unknown_parameter"),
])
def test_invalid_wf_parameters(params, fragment):
    errs = errors(model="wf_locus", params=params)
    assert errs and any(fragment in e for e in errs), errs


def test_invalid_protocol_fields():
    assert errors(model="wf_locus", replicates=0)
    assert errors(model="wf_locus", generations=0)
    assert errors(model="wf_locus", seed=-1)
    assert errors(model="wf_locus", groups=[])
    assert errors(model="no_such_model")
    dup = [{"id": "a", "label": "A"}, {"id": "a", "label": "B"}]
    assert any("unique" in e for e in errors(model="wf_locus", groups=dup))


def test_interventions_validated():
    ok = errors(model="wf_locus", interventions=[{"generation": 3, "parameter": "s", "value": 0.1}])
    assert ok == []
    bad = errors(model="wf_locus", interventions=[{"generation": 3, "parameter": "alleles", "value": 3}])
    assert any("cannot change" in e for e in bad)
    late = errors(model="wf_locus", generations=5, interventions=[{"generation": 5, "parameter": "s", "value": 0.1}])
    assert any("after the end" in e for e in late)
    badval = errors(model="wf_locus", interventions=[{"generation": 1, "parameter": "s", "value": -3}])
    assert any("intervention at generation 1" in e for e in badval)


def test_incompatible_model_version():
    p = protocol("wf_locus")
    p["model"]["version"] = "2.0.0"
    assert any("incompatible" in e for e in validate_protocol(p))


def test_group_overrides_validated_per_group():
    errs = errors(model="wf_locus", groups=[{"id": "a", "label": "A"}, {"id": "b", "label": "B", "overrides": {"N": -5}}])
    assert any("group 'B'" in e for e in errs)


def test_library_protocols_valid():
    lib = list_library()
    assert len(lib) >= 15
    ids = set()
    for p in lib:
        assert validate_protocol(p) == [], p["library_id"]
        g = p["guide"]
        for field in ("objective", "question", "initial_conditions", "expected"):
            assert g[field], (p["library_id"], field)
        assert g["independent_variables"] and g["dependent_variables"] and g["assumptions"] and g["observations"]
        assert p["library_id"] not in ids
        ids.add(p["library_id"])
