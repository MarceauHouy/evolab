"""Experimental protocol: the complete, reproducible description of an experiment."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .registry import get_model

MAX_SEED = 2**63 - 1


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelRef(_Strict):
    id: str
    version: str


class Group(_Strict):
    """An experimental group: the base parameters plus a set of overrides."""
    id: str = Field(pattern=r"^[A-Za-z0-9_\-]{1,40}$")
    label: str = Field(min_length=1, max_length=80)
    role: Literal["control", "experimental"] = "experimental"
    overrides: dict[str, Any] = Field(default_factory=dict)


class Intervention(_Strict):
    """A parameter change applied between generation ``generation`` and the next.

    ``group`` = None applies it to every group.
    """
    generation: int = Field(ge=0)
    parameter: str
    value: Any
    group: str | None = None
    note: str = ""


class Guide(_Strict):
    """Scientific description of a library experiment (shown to users, never used by the engine)."""
    objective: str = ""
    question: str = ""
    initial_conditions: str = ""
    independent_variables: list[str] = Field(default_factory=list)
    dependent_variables: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    expected: str = ""
    observations: list[str] = Field(default_factory=list)
    level: Literal["secondary", "undergraduate", "advanced"] = "secondary"
    suggested_plots: list[str] = Field(default_factory=list)


class Protocol(_Strict):
    format: Literal["evolab-protocol"] = "evolab-protocol"
    format_version: Literal[1] = 1
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    library_id: str | None = None
    model: ModelRef
    parameters: dict[str, Any] = Field(default_factory=dict)
    groups: list[Group] = Field(min_length=1, max_length=50)
    replicates: int = Field(ge=1, le=10_000)
    generations: int = Field(ge=1, le=100_000)
    seed: int = Field(ge=0, le=MAX_SEED)
    interventions: list[Intervention] = Field(default_factory=list)
    snapshot_interval: int | None = Field(default=None, ge=1)
    guide: Guide | None = None

    @model_validator(mode="after")
    def _check(self) -> "Protocol":
        cls = get_model(self.model.id)  # raises KeyError for unknown models
        major = lambda v: v.split(".")[0]  # noqa: E731
        if major(self.model.version) != major(cls.version):
            raise ValueError(
                f"Protocol was written for {self.model.id} v{self.model.version}; "
                f"this engine provides v{cls.version} (incompatible major version)")
        ids = [g.id for g in self.groups]
        if len(set(ids)) != len(ids):
            raise ValueError("Group ids must be unique")
        errors = []
        for g in self.groups:
            try:
                cls.validate_params({**self.parameters, **g.overrides})
            except ValidationError as e:
                for err in e.errors():
                    loc = ".".join(str(x) for x in err["loc"]) or "(parameters)"
                    errors.append(f"group '{g.label}': {loc}: {err['msg']}")
        live = set(cls.live_parameters())
        for iv in self.interventions:
            if iv.parameter not in live:
                errors.append(f"intervention at generation {iv.generation}: "
                              f"'{iv.parameter}' cannot change during a run")
            if iv.group is not None and iv.group not in ids:
                errors.append(f"intervention at generation {iv.generation}: unknown group '{iv.group}'")
            if iv.generation >= self.generations:
                errors.append(f"intervention at generation {iv.generation} is after the end of the run")
        if not errors:  # interventions must leave every affected group with valid parameters
            for g in self.groups:
                cur = {**self.parameters, **g.overrides}
                for iv in sorted(self.interventions, key=lambda x: x.generation):
                    if iv.group in (None, g.id):
                        cur = {**cur, iv.parameter: iv.value}
                        try:
                            cls.validate_params(cur)
                        except ValidationError as e:
                            errors.append(f"intervention at generation {iv.generation} ({iv.parameter} = "
                                          f"{iv.value!r}) in group '{g.label}': {e.errors()[0]['msg']}")
                            break
        if errors:
            raise ValueError("; ".join(errors))
        return self

    def group_params(self, group: Group) -> dict[str, Any]:
        return {**self.parameters, **group.overrides}

    def interventions_for(self, group_id: str) -> list[tuple[int, str, Any]]:
        return [(iv.generation, iv.parameter, iv.value) for iv in self.interventions
                if iv.group in (None, group_id)]


def validate_protocol(data: dict[str, Any]) -> list[str]:
    """Return human-readable validation errors (empty list if valid)."""
    try:
        Protocol.model_validate(data)
        return []
    except ValidationError as e:
        out = []
        for err in e.errors():
            loc = ".".join(str(x) for x in err["loc"])
            msg = err["msg"].removeprefix("Value error, ")
            out.extend(f"{loc + ': ' if loc else ''}{m}" for m in msg.split("; "))
        return out
    except KeyError as e:
        return [str(e.args[0])]
