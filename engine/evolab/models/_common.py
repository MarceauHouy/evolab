"""Helpers shared by model implementations."""

from __future__ import annotations

from typing import Any

from ..core.model import ParamsBase


def param_timeline(params: ParamsBase, generations: int,
                   interventions: list[tuple[int, str, Any]] | None) -> list[ParamsBase]:
    """Effective parameters for each transition t → t+1 (t = 0 … generations−1)."""
    by_gen: dict[int, list[tuple[str, Any]]] = {}
    for g, name, value in interventions or []:
        by_gen.setdefault(g, []).append((name, value))
    out, cur = [], params
    for t in range(generations):
        if t in by_gen:
            cur = type(cur).model_validate({**cur.model_dump(), **dict(by_gen[t])})
        out.append(cur)
    return out


def interventions_by_generation(interventions: list[tuple[int, str, Any]] | None) -> dict[int, list[tuple[str, Any]]]:
    by_gen: dict[int, list[tuple[str, Any]]] = {}
    for g, name, value in interventions or []:
        by_gen.setdefault(g, []).append((name, value))
    return by_gen
