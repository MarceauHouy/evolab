"""Facade used by the desktop application (through Pyodide in a Web Worker).

Text crosses the boundary as JSON strings; numerical arrays are packed into one
contiguous float64 buffer with a JSON header describing offsets and shapes, which the
JavaScript side reads without copying element by element.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np

from . import __version__
from .analysis import analyze as _analyze
from .analysis.service import _safe
from .core.protocol import Protocol, validate_protocol
from .core.registry import get_model, list_models
from .core.simulation import ResultSet, Simulation, provenance, verify as _verify
from .library import list_library


class _Packer:
    def __init__(self) -> None:
        self.parts: list[np.ndarray] = []
        self.offset = 0

    def add(self, a: Any) -> dict[str, Any]:
        a = np.ascontiguousarray(a, dtype=np.float64)
        entry = {"shape": list(a.shape), "offset": self.offset, "size": int(a.size)}
        self.parts.append(a.ravel())
        self.offset += a.size
        return entry

    def buffer(self) -> np.ndarray:
        return np.concatenate(self.parts) if self.parts else np.zeros(0)


_sim: Simulation | None = None
_rs: ResultSet | None = None       # loaded run (when no live simulation)
_sent = 0                          # last generation sent to the UI
_snap_sent: dict[str, dict[str, int]] = {}
_events_sent = 0


def init() -> str:
    return json.dumps({"engine_version": __version__, "provenance": provenance(),
                       "models": [m.describe() for m in list_models()], "library": list_library()})


def validate(protocol_json: str) -> str:
    return json.dumps(validate_protocol(json.loads(protocol_json)))


def _meta(rs_or_sim) -> dict[str, Any]:
    proto: Protocol = rs_or_sim.protocol
    labels = rs_or_sim._labels if isinstance(rs_or_sim, Simulation) else rs_or_sim.dim_labels
    return {"protocol": proto.model_dump(mode="json"), "generations": proto.generations,
            "groups": [{"id": g.id, "label": g.label, "role": g.role, "dim_labels": labels.get(g.id, {})}
                       for g in proto.groups]}


def start(protocol_json: str, live_json: str = "[]") -> str:
    global _sim, _rs, _sent, _snap_sent, _events_sent
    _sim = Simulation(json.loads(protocol_json), json.loads(live_json))
    _rs = None
    _sent, _events_sent = -1, 0
    _snap_sent = {g.id: {} for g in _sim.protocol.groups}
    return json.dumps({**_meta(_sim), "snapshot_interval": _sim.snapshot_interval})


def _frame(rs: ResultSet, since: int, events_from: int, snap_sent: dict[str, dict[str, int]]):
    pk = _Packer()
    groups = []
    t0, t1 = since + 1, rs.generation
    for g in rs.protocol.groups:
        series = []
        if t1 >= t0:
            for k, arr in rs.data[g.id].items():
                series.append({"obs": k, **pk.add(arr[:, t0:t1 + 1])})
        snaps = []
        for k, lst in rs.snapshots.get(g.id, {}).items():
            start_i = snap_sent.get(g.id, {}).get(k, 0)
            for r, t, a in lst[start_i:]:
                snaps.append({"obs": k, "replicate": r, "generation": t, **pk.add(a)})
            snap_sent.setdefault(g.id, {})[k] = len(lst)
        groups.append({"id": g.id, "series": series, "snapshots": snaps})
    header = {"generation": rs.generation, "from": t0, "groups": groups,
              "events": rs.events[events_from:], "done": rs.generation >= rs.protocol.generations}
    return json.dumps(header, allow_nan=False, default=_json_default), pk.buffer()


def _json_default(o: Any) -> Any:
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    raise TypeError(type(o))


def step(n: int):
    """Advance and return (header_json, float64 buffer) with everything not yet sent."""
    global _sent, _events_sent
    if _sim is None:
        raise RuntimeError("No simulation")
    _sim.step(int(n))
    rs = _sim.results()
    out = _frame(rs, _sent, _events_sent, _snap_sent)
    _sent, _events_sent = rs.generation, len(rs.events)
    return out


def intervene(parameter: str, value_json: str, group: str | None = None, note: str = "") -> str:
    if _sim is None:
        raise RuntimeError("No simulation")
    iv = _sim.intervene(parameter, json.loads(value_json), group or None, note)
    return json.dumps(iv.model_dump(mode="json"))


def _current() -> ResultSet:
    if _sim is not None:
        return _sim.results()
    if _rs is not None:
        return _rs
    raise RuntimeError("No results")


def theory():
    """Theoretical expectations for every group (with interventions applied so far)."""
    rs = _current()
    cls = rs.model_cls
    pk = _Packer()
    out = {}
    for g in rs.protocol.groups:
        params = cls.validate_params(rs.protocol.group_params(g))
        th = cls.theory(params, rs.protocol.generations, rs.interventions_applied(g.id)).to_dict()
        for s in th["series"]:
            s.update(pk.add(s.pop("data")))
        out[g.id] = th
    return json.dumps(_safe(out), allow_nan=False, default=_json_default), pk.buffer()


def load_run(doc_json: str):
    """Load a saved run; returns (meta_json, header_json, buffer) with all data."""
    global _sim, _rs
    _rs = ResultSet.from_document(json.loads(doc_json))
    _sim = None
    head, buf = _frame(_rs, -1, 0, {})
    meta = {**_meta(_rs), "live_interventions": [iv.model_dump(mode="json") for iv in _rs.live_interventions],
            "provenance": _rs.provenance, "snapshot_interval": None}
    return json.dumps(meta), head, buf


def run_document() -> str:
    return json.dumps(_current().to_document(), allow_nan=False)


def csv(observables_json: str = "null", groups_json: str = "null") -> str:
    return _current().to_csv(json.loads(observables_json), json.loads(groups_json))


def analyze(request_json: str) -> str:
    return json.dumps(_analyze(_current(), json.loads(request_json)), allow_nan=False)


def inspect(group: str, replicate: int, limit: int = 300) -> str:
    if _sim is None:
        return json.dumps({"columns": [], "rows": [], "note": "Individuals are available only for the "
                                                            "simulation currently in memory (re-run the experiment)."})
    return json.dumps(_sim.inspect(group, int(replicate), int(limit)), allow_nan=False, default=_json_default)


def verify_current() -> str:
    return json.dumps(_safe(_verify(_current().to_document())), allow_nan=False, default=_json_default)


def describe(model_id: str) -> str:
    return json.dumps(get_model(model_id).describe())
