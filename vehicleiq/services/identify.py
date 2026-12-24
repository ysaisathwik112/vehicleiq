"""Hierarchical identification with strict per-level thresholds. Never guesses."""
from __future__ import annotations

from dataclasses import dataclass, field

LEVELS = ("category", "body_type", "manufacturer", "model", "variant")
THRESHOLDS = {"category": 0.60, "body_type": 0.60, "manufacturer": 0.75, "model": 0.80, "variant": 0.85}
LOW_CONFIDENCE_MESSAGE = "Vehicle model could not be confidently identified."


@dataclass(frozen=True, slots=True)
class LevelPrediction:
    value: str
    confidence: float
    model: str
    timestamp: str | None = None


@dataclass(frozen=True, slots=True)
class Identification:
    accepted: dict[str, LevelPrediction] = field(default_factory=dict)
    generic_mode: bool = True
    message: str | None = LOW_CONFIDENCE_MESSAGE


def identify(preds: dict[str, LevelPrediction], thresholds: dict[str, float] | None = None) -> Identification:
    th = thresholds or THRESHOLDS
    accepted: dict[str, LevelPrediction] = {}
    for lvl in LEVELS:
        p = preds.get(lvl)
        if p is None or p.confidence < th[lvl]:
            break
        accepted[lvl] = p
    generic = "model" not in accepted
    return Identification(accepted, generic, LOW_CONFIDENCE_MESSAGE if generic else None)
