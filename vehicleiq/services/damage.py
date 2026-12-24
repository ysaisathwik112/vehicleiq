"""Damage assessment. Severity comes from measurable box area x confidence; mechanical failure is never asserted."""
from __future__ import annotations

from dataclasses import dataclass

from ..domain.models import Detection, utcnow_iso

DAMAGE_TYPES = frozenset({"scratch", "dent", "crack", "broken_light", "broken_mirror", "paint_damage", "rust", "tire_damage", "glass_damage",
                          "bumper_damage", "panel_deformation", "bent_component", "lever_damage", "exhaust_damage",
                          "chain_sprocket_abnormality", "fork_damage", "rim_damage"})
SAFETY_TYPES = frozenset({"tire_damage", "crack", "glass_damage", "fork_damage", "rim_damage", "bent_component", "broken_light", "chain_sprocket_abnormality"})
SEVERITIES = ("minor", "moderate", "severe")
CAVEAT = "Visual evidence only; mechanical or structural failure cannot be confirmed from this image."
PRO = "Professional inspection recommended."


@dataclass(frozen=True, slots=True)
class DamageFinding:
    damage_type: str
    location: str
    severity: str
    confidence: float
    recommendation: str
    evidence: str
    model: str
    timestamp: str
    caveat: str = CAVEAT


def severity_from_area(area_ratio: float, confidence: float) -> str:
    score = area_ratio * confidence
    return "minor" if score < 0.01 else "moderate" if score < 0.05 else "severe"


def _locate(box: tuple[float, float, float, float], comps: list[Detection]) -> str:
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return next((c.label for c in comps if c.box[0] <= cx <= c.box[2] and c.box[1] <= cy <= c.box[3]), "unlocalized")


def assess_damage(dets: list[Detection], image_hw: tuple[int, int], components: list[Detection] | None = None, min_conf: float = 0.4) -> list[DamageFinding]:
    h, w = image_hw
    out = []
    for i, d in enumerate(dets):
        if d.label not in DAMAGE_TYPES or d.confidence < min_conf:
            continue
        b = d.box
        sev = severity_from_area(max(0.0, (b[2] - b[0]) * (b[3] - b[1])) / float(h * w), d.confidence)
        rec = PRO if (d.label in SAFETY_TYPES or sev == "severe") else "Monitor and re-inspect; consult a professional if it worsens."
        out.append(DamageFinding(d.label, _locate(b, components or []), sev, round(d.confidence, 3), rec,
                                 f"image region #{i} box={[round(v) for v in b]}", d.model, utcnow_iso()))
    return out
