"""Model registry: a model becomes available to protocols and the UI by registering."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .model import Model

_MODELS: dict[str, type["Model"]] = {}


def register(cls: type["Model"]) -> type["Model"]:
    if cls.id in _MODELS:
        raise ValueError(f"Model id '{cls.id}' registered twice")
    _MODELS[cls.id] = cls
    return cls


def get_model(model_id: str) -> type["Model"]:
    try:
        return _MODELS[model_id]
    except KeyError:
        raise KeyError(f"Unknown model '{model_id}'. Available: {', '.join(sorted(_MODELS))}") from None


def list_models() -> list[type["Model"]]:
    return [_MODELS[k] for k in _MODELS]
