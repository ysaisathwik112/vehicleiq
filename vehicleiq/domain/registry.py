"""Metadata-driven vehicle registry: every *.json under the registry directory is one Vehicle."""
from __future__ import annotations

import json
from pathlib import Path

from ..config import DATA_DIR
from ..errors import ValidationError
from .models import Vehicle


def load_registry(root: str | Path | None = None) -> dict[str, Vehicle]:
    out: dict[str, Vehicle] = {}
    for f in sorted(Path(root or DATA_DIR / "vehicle_registry").rglob("*.json")):
        try:
            v = Vehicle.from_dict(json.loads(f.read_text(encoding="utf-8")))
        except json.JSONDecodeError as exc:
            raise ValidationError(f"{f.name}: invalid JSON") from exc
        if v.vehicle_id in out:
            raise ValidationError(f"Duplicate vehicle_id {v.vehicle_id!r}")
        out[v.vehicle_id] = v
    return out
