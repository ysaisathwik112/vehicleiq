"""Explainable health score computed ONLY from supplied evidence."""
from __future__ import annotations

from dataclasses import dataclass

from ..errors import ValidationError

DOMAINS = ("exterior", "mechanical", "electrical", "safety", "maintenance", "ev_battery")
WEIGHTS = {"exterior": 1.0, "mechanical": 2.0, "electrical": 1.5, "safety": 2.0, "maintenance": 1.0, "ev_battery": 1.5}
PENALTY = {"minor": 5.0, "moderate": 15.0, "severe": 30.0}  # documented heuristic, not a validated engineering constant
INSUFFICIENT = "Insufficient evidence."


@dataclass(frozen=True, slots=True)
class Signal:
    domain: str
    score: float
    source: str


@dataclass(frozen=True, slots=True)
class HealthReport:
    overall: float | None
    domains: dict[str, float | None]
    evidence_count: dict[str, int]
    note: str


def exterior_score_from_findings(severities: list[str]) -> float:
    unknown = [s for s in severities if s not in PENALTY]
    if unknown:
        raise ValidationError(f"Unknown severity: {unknown[0]!r}")
    return max(0.0, 100.0 - sum(PENALTY[s] for s in severities))


def compute_health(signals: list[Signal]) -> HealthReport:
    by: dict[str, list[float]] = {d: [] for d in DOMAINS}
    for s in signals:
        if s.domain not in by:
            raise ValidationError(f"Unknown health domain: {s.domain!r}")
        by[s.domain].append(min(100.0, max(0.0, float(s.score))))
    dom = {d: (round(sum(v) / len(v), 1) if v else None) for d, v in by.items()}
    counts = {d: len(v) for d, v in by.items()}
    present = {d: x for d, x in dom.items() if x is not None}
    if not present:
        return HealthReport(None, dom, counts, INSUFFICIENT)
    w = sum(WEIGHTS[d] for d in present)
    return HealthReport(round(sum(WEIGHTS[d] * x for d, x in present.items()) / w, 1), dom, counts,
                        "Computed from supplied evidence only; domains without evidence are N/A.")
