"""Execution of a protocol: replicated populations stepped in lock-step, with recording."""

from __future__ import annotations

import csv
import io
import math
import platform
import sys
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pydantic
import scipy

from .. import __version__
from .protocol import Intervention, Protocol
from .registry import get_model

RUN_FORMAT = "evolab-run"
RUN_FORMAT_VERSION = 1


def make_rng(seed: int, group_index: int, replicate: int) -> np.random.Generator:
    """Independent, reproducible stream for one replicate of one group."""
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed, spawn_key=(group_index, replicate))))


def provenance() -> dict[str, Any]:
    return {
        "software": "EvoLab", "engine_version": __version__,
        "python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__,
        "pydantic": pydantic.VERSION, "platform": f"{sys.platform}-{platform.machine()}",
        "rng": "numpy.random.PCG64(SeedSequence(seed, spawn_key=(group_index, replicate)))",
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


class ResultSet:
    """Recorded data of a run (live simulation or loaded file), indexed by group."""

    def __init__(self, protocol: Protocol, data: dict[str, dict[str, np.ndarray]],
                 snapshots: dict[str, dict[str, list[tuple[int, int, np.ndarray]]]],
                 events: list[dict[str, Any]], generation: int,
                 live_interventions: list[Intervention], dim_labels: dict[str, dict[str, list[str]]],
                 prov: dict[str, Any] | None = None):
        self.protocol = protocol
        self.model_cls = get_model(protocol.model.id)
        self.data = data            # group_id -> obs -> array (R, G+1, *shape)
        self.snapshots = snapshots  # group_id -> obs -> [(replicate, generation, array)]
        self.events = events
        self.generation = generation
        self.live_interventions = live_interventions
        self.dim_labels = dim_labels  # group_id -> dim -> labels
        self.provenance = prov or provenance()

    # ----- access ---------------------------------------------------------------
    @property
    def series_observables(self) -> list[str]:
        return [o.id for o in self.model_cls.observables if o.kind == "series"]

    def obs_meta(self, obs_id: str):
        for o in self.model_cls.observables:
            if o.id == obs_id:
                return o
        raise KeyError(f"Unknown observable '{obs_id}'")

    def series(self, group_id: str, obs_id: str) -> np.ndarray:
        """Array (replicates, generations_reached + 1, *dims)."""
        return self.data[group_id][obs_id][:, : self.generation + 1]

    def component_labels(self, group_id: str, obs_id: str) -> list[str]:
        meta = self.obs_meta(obs_id)
        shape = self.data[group_id][obs_id].shape[2:]
        if not shape:
            return [""]
        labels = self.dim_labels.get(group_id, {})
        axes = [labels.get(d) or [str(i + 1) for i in range(n)] for d, n in zip(meta.dims, shape)]
        out = [""]
        for ax in axes:
            out = [f"{a}; {b}" if a else b for a in out for b in ax]
        return out

    def interventions_applied(self, group_id: str) -> list[tuple[int, str, Any]]:
        out = self.protocol.interventions_for(group_id)
        out += [(iv.generation, iv.parameter, iv.value) for iv in self.live_interventions
                if iv.group in (None, group_id)]
        return out

    # ----- serialisation ---------------------------------------------------------
    def to_document(self) -> dict[str, Any]:
        groups = []
        for g in self.protocol.groups:
            snaps = {k: [{"replicate": r, "generation": t, "shape": list(a.shape), "data": _jsonable(a)}
                         for r, t, a in v] for k, v in self.snapshots.get(g.id, {}).items()}
            groups.append({
                "id": g.id, "dim_labels": self.dim_labels.get(g.id, {}),
                "series": {k: _jsonable(self.series(g.id, k)) for k in self.data[g.id]},
                "snapshots": snaps,
            })
        return {
            "format": RUN_FORMAT, "format_version": RUN_FORMAT_VERSION,
            "protocol": self.protocol.model_dump(mode="json"),
            "model": {"id": self.model_cls.id, "version": self.model_cls.version},
            "live_interventions": [iv.model_dump(mode="json") for iv in self.live_interventions],
            "generation_reached": self.generation,
            "complete": self.generation >= self.protocol.generations,
            "provenance": self.provenance,
            "events": self.events,
            "groups": groups,
        }

    @classmethod
    def from_document(cls, doc: dict[str, Any]) -> "ResultSet":
        if doc.get("format") != RUN_FORMAT:
            raise ValueError("Not an EvoLab run file")
        if doc.get("format_version") != RUN_FORMAT_VERSION:
            raise ValueError(f"Unsupported run file version {doc.get('format_version')}")
        protocol = Protocol.model_validate(doc["protocol"])
        gen = int(doc["generation_reached"])
        data, snaps, labels = {}, {}, {}
        for g in doc["groups"]:
            data[g["id"]] = {k: _from_json(v) for k, v in g["series"].items()}
            snaps[g["id"]] = {k: [(s["replicate"], s["generation"],
                                   _from_json(s["data"]).reshape(s["shape"])) for s in v]
                              for k, v in g.get("snapshots", {}).items()}
            labels[g["id"]] = g.get("dim_labels", {})
        live = [Intervention.model_validate(x) for x in doc.get("live_interventions", [])]
        return cls(protocol, data, snaps, doc.get("events", []), gen, live, labels, doc.get("provenance"))

    def to_csv(self, observables: list[str] | None = None, groups: list[str] | None = None) -> str:
        obs = observables or self.series_observables
        gids = groups or [g.id for g in self.protocol.groups]
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\n")
        # Columns must be identical across groups; components are labelled from the first group.
        header = ["group", "group_label", "replicate", "generation"]
        for k in obs:
            meta = self.obs_meta(k)
            unit = f" ({meta.unit})" if meta.unit else ""
            for lab in self.component_labels(gids[0], k):
                header.append(f"{k}[{lab}]{unit}" if lab else f"{k}{unit}")
        w.writerow(header)
        labels = {g.id: g.label for g in self.protocol.groups}
        for gid in gids:
            arrays = [self.series(gid, k).reshape(self.series(gid, k).shape[0], self.generation + 1, -1) for k in obs]
            ncols = sum(a.shape[2] for a in arrays)
            if ncols != len(header) - 4:
                raise ValueError(f"Group '{gid}' has a different number of components (e.g. demes or loci) than "
                                 f"the first group; export the groups separately (Data tab: Export this group)")
            block = np.concatenate(arrays, axis=2)
            for r in range(block.shape[0]):
                for t in range(self.generation + 1):
                    w.writerow([gid, labels[gid], r + 1, t] + [_fmt(x) for x in block[r, t]])
        return out.getvalue()


class Simulation:
    """Run a protocol. ``live_interventions`` replays changes made interactively."""

    def __init__(self, protocol: Protocol | dict[str, Any],
                 live_interventions: list[Intervention | dict[str, Any]] | None = None):
        self.protocol = protocol if isinstance(protocol, Protocol) else Protocol.model_validate(protocol)
        p = self.protocol
        self.cls = get_model(p.model.id)
        self.G = p.generations
        self.snapshot_interval = p.snapshot_interval or max(1, math.ceil(self.G / 200))
        self.runners: list[dict[str, Any]] = []
        for gi, g in enumerate(p.groups):
            params = self.cls.validate_params(p.group_params(g))
            rngs = [make_rng(p.seed, gi, r) for r in range(p.replicates)]
            self.runners.append({"group": g.id, "gi": gi, "model": self.cls(params, rngs)})
        self._scheduled: dict[int, list[Intervention]] = {}
        for iv in p.interventions:
            self._scheduled.setdefault(iv.generation, []).append(iv)
        self._replay: dict[int, list[Intervention]] = {}
        for iv in live_interventions or []:
            iv = iv if isinstance(iv, Intervention) else Intervention.model_validate(iv)
            self._replay.setdefault(iv.generation, []).append(iv)
        self.live_log: list[Intervention] = []
        self.events: list[dict[str, Any]] = []
        self.generation = 0
        self._series_ids = [o.id for o in self.cls.observables if o.kind == "series"]
        self._data: dict[str, dict[str, np.ndarray]] = {}
        self._snaps: dict[str, dict[str, list[tuple[int, int, np.ndarray]]]] = {g.id: {} for g in p.groups}
        self._labels = {run["group"]: run["model"].dim_labels() for run in self.runners}
        self._record()

    # ----- recording ---------------------------------------------------------------
    def _record(self) -> None:
        t = self.generation
        R = self.protocol.replicates
        for run in self.runners:
            obs = run["model"].observe()
            gd = self._data.get(run["group"])
            if gd is None:
                gd = self._data[run["group"]] = {
                    k: np.full((R, self.G + 1, *np.shape(obs[k])[1:]), np.nan) for k in self._series_ids}
            for k in self._series_ids:
                gd[k][:, t] = obs[k]
            if t % self.snapshot_interval == 0 or t == self.G:
                for k, arrays in run["model"].snapshot().items():
                    for r, a in enumerate(arrays):
                        self._snaps[run["group"]].setdefault(k, []).append((r, t, np.array(a, dtype=float)))

    # ----- control -----------------------------------------------------------------
    @property
    def done(self) -> bool:
        return self.generation >= self.G

    def _apply(self, iv: Intervention) -> None:
        for run in self.runners:
            if iv.group in (None, run["group"]):
                run["model"].set_param(iv.parameter, iv.value)

    def step(self, n: int = 1) -> int:
        """Advance up to ``n`` generations; returns the number actually done."""
        done = 0
        while done < n and not self.done:
            t = self.generation
            for iv in self._scheduled.get(t, []) + self._replay.get(t, []):
                self._apply(iv)
            for run in self.runners:
                m = run["model"]
                if m.extinct.all():
                    continue
                for ev in m.step():
                    self.events.append({"group": run["group"], "generation": t + 1, **ev})
            for run in self.runners:
                run["model"].generation = t + 1
            self.generation = t + 1
            self._record()
            done += 1
        return done

    def intervene(self, parameter: str, value: Any, group: str | None = None, note: str = "") -> Intervention:
        """Change a live parameter now (effective for the next generation) and log it."""
        if self.done:
            raise ValueError("The run is complete")
        if parameter not in self.cls.live_parameters():
            raise ValueError(f"'{parameter}' cannot be changed during a run; start a new simulation")
        if group is not None and group not in self._labels:
            raise ValueError(f"Unknown group '{group}'")
        for run in self.runners:  # validate everything before changing anything
            if group in (None, run["group"]):
                self.cls.Params.model_validate({**run["model"].params.model_dump(), parameter: value})
        iv = Intervention(generation=self.generation, parameter=parameter, value=value, group=group, note=note)
        self._apply(iv)
        self.live_log.append(iv)
        return iv

    def results(self) -> ResultSet:
        return ResultSet(self.protocol, self._data, self._snaps, self.events, self.generation,
                         list(self.live_log) + [iv for v in self._replay.values() for iv in v],
                         self._labels)

    def inspect(self, group: str, replicate: int, limit: int = 200) -> dict[str, Any]:
        for run in self.runners:
            if run["group"] == group and 0 <= replicate < run["model"].R:
                return run["model"].inspect(replicate, limit)
        raise ValueError("No such replicate")


def verify(doc: dict[str, Any]) -> dict[str, Any]:
    """Re-run a saved run from its protocol and interventions and compare all series."""
    original = ResultSet.from_document(doc)
    sim = Simulation(original.protocol, original.live_interventions)
    sim.step(original.generation)
    rerun = ResultSet.from_document(sim.results().to_document())  # same serialisation as the original
    report, identical, equivalent = [], True, True
    for gid, obs in original.data.items():
        for k, a in obs.items():
            b = rerun.series(gid, k)
            a = a[:, : original.generation + 1]
            same = bool(np.array_equal(a, b, equal_nan=True))
            if a.shape == b.shape and np.array_equal(np.isnan(a), np.isnan(b)):
                d = np.abs(np.nan_to_num(a) - np.nan_to_num(b))
                rel = d / np.maximum(np.maximum(np.abs(np.nan_to_num(a)), np.abs(np.nan_to_num(b))), 1e-300)
                diff, rdiff = float(d.max(initial=0.0)), float(rel.max(initial=0.0))
            else:
                diff = rdiff = float("inf")
            close = rdiff <= VERIFY_RTOL
            identical &= same
            equivalent &= close
            report.append({"group": gid, "observable": k, "identical": same, "within_tolerance": close,
                           "max_abs_difference": diff, "max_rel_difference": rdiff})
    status = "identical" if identical else "equivalent" if equivalent else "different"
    return {"status": status, "identical": identical, "equivalent": equivalent, "tolerance": VERIFY_RTOL,
            "generations": original.generation, "details": report,
            "original_provenance": original.provenance, "this_engine": provenance()}


# Relative tolerance for "equivalent": last-digit differences of derived statistics between
# platforms (libm, summation order); any difference in the simulated population exceeds it.
VERIFY_RTOL = 1e-12


# ----- helpers -------------------------------------------------------------------------
def _jsonable(a: np.ndarray) -> Any:
    a = np.asarray(a, dtype=float)
    if a.ndim == 0:
        return None if not np.isfinite(a) else float(a)
    o = a.astype(object)
    o[~np.isfinite(a)] = None
    return o.tolist()


def _from_json(v: Any) -> np.ndarray:
    return np.array(v, dtype=float)  # None -> nan


def _fmt(x: float) -> str:
    if not np.isfinite(x):
        return ""
    return repr(float(x)) if x != int(x) or abs(x) >= 1e15 else str(int(x))
