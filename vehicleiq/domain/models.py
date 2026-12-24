"""Universal vehicle schema (stdlib dataclasses; no third-party dependency)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from ..errors import ValidationError


class Category(StrEnum):
    car = "car"
    bike = "bike"


class Applicability(StrEnum):
    applicable = "applicable"
    optional = "optional"
    not_applicable = "not_applicable"
    unknown = "unknown"


def _bool_map(raw: Any, what: str) -> dict[str, bool]:
    if not isinstance(raw, dict) or not all(isinstance(k, str) and isinstance(v, bool) for k, v in raw.items()):
        raise ValidationError(f"{what} must be a mapping of string -> true/false")
    return dict(raw)


@dataclass(frozen=True, slots=True)
class Vehicle:
    vehicle_id: str
    category: Category
    body_type: str = "unknown"
    manufacturer: str | None = None
    model: str | None = None
    variant: str | None = None
    model_year: int | None = None
    fuel_type: str | None = None
    propulsion: str | None = None
    style: str | None = None            # key into data/styles.json (falls back to body_type, then generic_<category>)
    dimensions: dict[str, float] = field(default_factory=dict)
    capabilities: dict[str, bool] = field(default_factory=dict)  # True present · False known absent · missing unknown

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Vehicle:
        try:
            vid = d["vehicle_id"]
            if not isinstance(vid, str) or not vid.strip():
                raise ValidationError("vehicle_id must be a non-empty string")
            cat = Category(d["category"])
        except KeyError as exc:
            raise ValidationError(f"Missing required field: {exc.args[0]}") from exc
        except ValueError as exc:
            raise ValidationError(f"Unsupported category: {d.get('category')!r}") from exc
        known = {f for f in cls.__dataclass_fields__}
        extra = {k: v for k, v in d.items() if k in known and k not in ("vehicle_id", "category", "capabilities", "dimensions")}
        return cls(vehicle_id=vid, category=cat, capabilities=_bool_map(d.get("capabilities", {}), "capabilities"),
                   dimensions={str(k): float(v) for k, v in d.get("dimensions", {}).items()}, **extra)


@dataclass(frozen=True, slots=True)
class ComponentDef:
    component_id: str
    name: str
    system: str
    vehicle_types: tuple[Category, ...]
    requires_all: tuple[str, ...] = ()
    requires_any: tuple[str, ...] = ()
    excludes: tuple[str, ...] = ()
    optional: bool = False
    safety_critical: bool = False
    function: str = ""

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ComponentDef:
        try:
            return cls(d["component_id"], d["name"], d["system"], tuple(Category(c) for c in d["vehicle_types"]),
                       tuple(d.get("requires_all", ())), tuple(d.get("requires_any", ())), tuple(d.get("excludes", ())),
                       bool(d.get("optional", False)), bool(d.get("safety_critical", False)), d.get("function", ""))
        except (KeyError, ValueError) as exc:
            raise ValidationError(f"Invalid component definition: {d.get('component_id', '?')}") from exc


@dataclass(frozen=True, slots=True)
class ComponentState:
    component_id: str
    name: str
    system: str
    status: Applicability
    safety_critical: bool
    reason: str
    notice: str | None = None


@dataclass(frozen=True, slots=True)
class Detection:
    label: str
    confidence: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 in pixels
    model: str


def utcnow_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
