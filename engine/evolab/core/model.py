"""Base class and metadata types shared by all EvoLab models."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any, ClassVar

import numpy as np
from pydantic import BaseModel, ConfigDict, Field


def P(default: Any = ..., *, title: str, help: str = "", symbol: str | None = None,
      unit: str | None = None, live: bool = False, group: str = "General",
      widget: str | None = None, advanced: bool = False, **kw: Any) -> Any:
    """A model parameter with the metadata the user interface needs.

    ``live`` marks parameters that may be changed while a simulation runs (they are
    logged as interventions); every other parameter requires a new simulation.
    """
    extra: dict[str, Any] = {"group": group, "live": live}
    if symbol:
        extra["symbol"] = symbol
    if unit:
        extra["unit"] = unit
    if widget:
        extra["widget"] = widget
    if advanced:
        extra["advanced"] = True
    return Field(default, title=title, description=help, json_schema_extra=extra, **kw)


class ParamsBase(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


@dataclass(frozen=True)
class Observable:
    """A quantity recorded by a model.

    ``dims`` names the array dimensions (labels are supplied per run by
    ``Model.dim_labels``). ``kind`` is ``series`` (recorded every generation) or
    ``snapshot`` (recorded every ``snapshot_interval`` generations, possibly ragged).
    """
    id: str
    label: str
    unit: str = ""
    dims: tuple[str, ...] = ()
    kind: str = "series"
    category: str = "Population"
    description: str = ""
    symbol: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["dims"] = list(self.dims)
        return d


@dataclass
class TheorySeries:
    """A theoretical curve aligned with an observable (shape ``(G+1, *dims)``).

    ``kind`` is ``deterministic`` (infinite-population recursion of the same life
    cycle), ``expectation`` (exact or approximate expected value under drift) or
    ``variance`` (expected across-replicate variance).
    """
    observable: str
    label: str
    data: np.ndarray
    kind: str = "deterministic"
    exact: bool = True
    note: str = ""


@dataclass
class TheoryValue:
    """A named analytical result with its formula, validity conditions and source."""
    id: str
    label: str
    value: Any
    formula: str = ""
    assumptions: str = ""
    reference: str = ""
    approximate: bool = False
    unit: str = ""


@dataclass
class Theory:
    series: list[TheorySeries] = field(default_factory=list)
    values: list[TheoryValue] = field(default_factory=list)
    unavailable: list[str] = field(default_factory=list)  # why some theory is withheld

    def to_dict(self) -> dict[str, Any]:
        return {
            "series": [{"observable": s.observable, "label": s.label, "kind": s.kind,
                        "exact": s.exact, "note": s.note,
                        "shape": list(np.shape(s.data)),
                        "data": np.asarray(s.data, dtype=float)} for s in self.series],
            "values": [asdict(v) for v in self.values],
            "unavailable": list(self.unavailable),
        }


class Model(ABC):
    """A batch of R independent replicate populations of one experimental group.

    Replicates are batched for speed (state arrays carry a leading replicate axis), but
    each replicate draws its random numbers only from its own generator ``self.rngs[r]``,
    so a replicate's trajectory does not depend on how many replicates are run.
    ``observe`` returns arrays of shape (R, *dims); ``step`` advances one generation and
    returns events (dicts with ``type``, ``replicate`` and details). ``deterministic=True``
    replaces sampling by expectations (R = 1, no generators).
    """

    id: ClassVar[str]
    version: ClassVar[str]
    name: ClassVar[str]
    summary: ClassVar[str]
    category: ClassVar[str] = "Population genetics"
    Params: ClassVar[type[ParamsBase]]
    observables: ClassVar[list[Observable]]
    assumptions: ClassVar[list[str]] = []
    equations: ClassVar[list[dict[str, str]]] = []
    references: ClassVar[list[str]] = []
    individual_based: ClassVar[bool] = False
    default_plots: ClassVar[list[str]] = []

    def __init__(self, params: ParamsBase, rngs: list[np.random.Generator] | None,
                 deterministic: bool = False):
        self.params = params
        self.rngs = rngs or []
        self.R = len(self.rngs) if rngs else 1
        self.deterministic = deterministic
        self.generation = 0
        self.extinct = np.zeros(self.R, dtype=bool)

    # ----- metadata -------------------------------------------------------------
    @classmethod
    def describe(cls) -> dict[str, Any]:
        return {
            "id": cls.id, "version": cls.version, "name": cls.name, "summary": cls.summary,
            "category": cls.category, "individual_based": cls.individual_based,
            "parameters": cls.Params.model_json_schema(),
            "observables": [o.to_dict() for o in cls.observables],
            "assumptions": list(cls.assumptions), "equations": list(cls.equations),
            "references": list(cls.references), "default_plots": list(cls.default_plots),
            "live_parameters": cls.live_parameters(),
        }

    @classmethod
    def live_parameters(cls) -> list[str]:
        out = []
        for name, f in cls.Params.model_fields.items():
            extra = f.json_schema_extra if isinstance(f.json_schema_extra, dict) else {}
            if extra.get("live"):
                out.append(name)
        return out

    @classmethod
    def validate_params(cls, values: dict[str, Any]) -> ParamsBase:
        return cls.Params.model_validate(values)

    def dim_labels(self) -> dict[str, list[str]]:
        """Labels of each named dimension for this instance (e.g. deme names)."""
        return {}

    def snapshot_observables(self) -> list[str]:
        return [o.id for o in self.observables if o.kind == "snapshot"]

    # ----- dynamics --------------------------------------------------------------
    @abstractmethod
    def observe(self) -> dict[str, Any]:
        """Observable values for the current generation."""

    def snapshot(self) -> dict[str, list[np.ndarray]]:
        """Snapshot observables (maps, distributions): obs id -> one array per replicate."""
        return {}

    @abstractmethod
    def step(self) -> list[dict[str, Any]]:
        """Advance one generation; return events (dicts with ``type`` and details)."""

    def set_param(self, name: str, value: Any) -> None:
        if name not in self.live_parameters():
            raise ValueError(f"Parameter '{name}' cannot be changed during a run")
        new = self.Params.model_validate({**self.params.model_dump(), name: value})
        self.params = new
        self.on_param_change(name)

    def on_param_change(self, name: str) -> None:
        """Hook for models that cache derived quantities."""

    def inspect(self, replicate: int, limit: int = 200) -> dict[str, Any]:
        """A table describing the current population (individuals where they exist)."""
        return {"columns": [], "rows": [], "note": "No inspector for this model."}

    # ----- theory ----------------------------------------------------------------
    @classmethod
    def theory(cls, params: ParamsBase, generations: int,
               interventions: list[tuple[int, str, Any]] | None = None) -> Theory:
        return Theory(unavailable=["No theoretical expectation is implemented for this model."])

    @classmethod
    def run_deterministic(cls, params: ParamsBase, generations: int,
                          interventions: list[tuple[int, str, Any]] | None,
                          observables: list[str]) -> dict[str, np.ndarray]:
        """Iterate the model with sampling replaced by expectations (infinite population).

        Only meaningful for models that implement ``deterministic=True``.
        """
        m = cls(params, None, deterministic=True)
        by_gen: dict[int, list[tuple[str, Any]]] = {}
        for g, name, value in interventions or []:
            by_gen.setdefault(g, []).append((name, value))
        rows: dict[str, list[np.ndarray]] = {k: [] for k in observables}
        obs = m.observe()
        for k in observables:
            rows[k].append(np.asarray(obs[k][0], dtype=float))
        for t in range(generations):
            for name, value in by_gen.get(t, []):
                m.set_param(name, value)
            m.step()
            m.generation += 1
            obs = m.observe()
            for k in observables:
                rows[k].append(np.asarray(obs[k][0], dtype=float))
        return {k: np.stack(v) for k, v in rows.items()}


def nan_like(shape: tuple[int, ...] | int) -> np.ndarray:
    return np.full(shape, np.nan)
