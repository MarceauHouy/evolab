"""Built-in library of example experiments (JSON protocols in this directory)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_DIR = Path(__file__).parent


def list_library() -> list[dict[str, Any]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(_DIR.glob("*.json"))]


def get(library_id: str) -> dict[str, Any]:
    for p in list_library():
        if p.get("library_id") == library_id:
            return p
    raise KeyError(f"No library experiment '{library_id}'")
