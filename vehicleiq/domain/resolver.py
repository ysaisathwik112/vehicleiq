"""Capability-based component resolution — the core of vehicle universality."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from ..config import DATA_DIR
from .models import Applicability as A
from .models import Category, ComponentDef, ComponentState, Vehicle


@lru_cache(maxsize=4)
def load_ontology(path: str | None = None) -> tuple[ComponentDef, ...]:
    p = Path(path) if path else DATA_DIR / "ontology" / "components.json"
    return tuple(ComponentDef.from_dict(c) for c in json.loads(p.read_text(encoding="utf-8")))


def _resolve_one(v: Vehicle, c: ComponentDef) -> tuple[A, str]:
    if v.category not in c.vehicle_types:
        return A.not_applicable, f"not a {v.category.value} component"
    caps = v.capabilities
    for ex in c.excludes:
        if caps.get(ex) is True:
            return A.not_applicable, f"excluded by capability '{ex}'"
    unknown: str | None = None
    for req in c.requires_all:
        s = caps.get(req)
        if s is False:
            return A.not_applicable, f"requires '{req}' which is absent"
        if s is None:
            unknown = f"capability '{req}' unknown"
    if c.requires_any:
        states = [caps.get(r) for r in c.requires_any]
        if any(s is True for s in states):
            pass
        elif all(s is False for s in states):
            return A.not_applicable, f"none of {list(c.requires_any)} present"
        else:
            unknown = unknown or f"one of {list(c.requires_any)} unknown"
    if unknown:
        return A.unknown, unknown
    return (A.optional if c.optional else A.applicable), "capabilities satisfied"


def resolve_components(v: Vehicle, ontology: tuple[ComponentDef, ...] | None = None) -> list[ComponentState]:
    out = []
    for c in ontology or load_ontology():
        status, reason = _resolve_one(v, c)
        out.append(ComponentState(c.component_id, c.name, c.system, status, c.safety_critical, reason,
                                  "Professional inspection recommended." if c.safety_critical and status != A.not_applicable else None))
    return out


def generic_vehicle(category: str) -> Vehicle:
    """Generic Vehicle Mode: no capabilities known, so only universal parts resolve as applicable."""
    return Vehicle(vehicle_id=f"generic_{category}", category=Category(category))
