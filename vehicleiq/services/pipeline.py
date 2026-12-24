"""Image analysis pipeline: validate -> quality -> (optional) detect -> category -> identify -> components -> (optional) damage -> health."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from PIL import Image

from ..domain.models import Applicability, ComponentState, Detection
from ..domain.resolver import generic_vehicle, resolve_components
from ..vision.coco import ONTOLOGY_CATEGORY, VEHICLE_LABELS
from .damage import DamageFinding, assess_damage
from .health import HealthReport, Signal, compute_health, exterior_score_from_findings
from .identify import Identification, LevelPrediction, identify
from .imaging import Quality, assess_quality


class DetectorLike(Protocol):
    name: str
    def detect(self, img: Image.Image) -> list[Detection]: ...


@dataclass
class Analysis:
    size: tuple[int, int]
    quality: Quality
    detector_available: bool
    detections: list[Detection] = field(default_factory=list)
    vehicle_present: bool | None = None
    vehicle_category: str = "unknown"
    category_confidence: float | None = None
    multiple_vehicles: bool = False
    identification: Identification = field(default_factory=Identification)
    components: list[ComponentState] = field(default_factory=list)
    findings: list[DamageFinding] = field(default_factory=list)
    health: HealthReport | None = None
    message: str | None = None


def analyze(img: Image.Image, detector: DetectorLike | None, damage_detector: DetectorLike | None = None, manual_category: str | None = None) -> Analysis:
    """`manual_category` ('car'|'bike') is a user-provided override used when no detector is available (clearly not an AI result)."""
    a = Analysis(img.size, assess_quality(img), detector is not None)
    ont_cat: str | None = None
    if detector is None:
        a.message = "No vehicle detector is configured; using your selected category in Generic Vehicle Mode." if manual_category else \
                    "No vehicle detector is configured. Select a vehicle category to continue in Generic Vehicle Mode."
        ont_cat = manual_category
    else:
        a.detections = detector.detect(img)
        veh = sorted((d for d in a.detections if d.label in VEHICLE_LABELS), key=lambda d: -((d.box[2] - d.box[0]) * (d.box[3] - d.box[1])))
        a.vehicle_present = bool(veh)
        if veh:
            main = veh[0]; a.vehicle_category, a.category_confidence, a.multiple_vehicles = VEHICLE_LABELS[main.label], main.confidence, len(veh) > 1
            a.identification = identify({"category": LevelPrediction(a.vehicle_category, main.confidence, main.model)})
            ont_cat = ONTOLOGY_CATEGORY.get(a.vehicle_category)
            if ont_cat is None:
                a.message = f"The component ontology does not yet cover '{a.vehicle_category}'."
        else:
            a.message = "No vehicle detected."
    if ont_cat:
        a.components = resolve_components(generic_vehicle(ont_cat))
        if damage_detector is not None:
            a.findings = assess_damage(damage_detector.detect(img), (img.height, img.width))
    sig = [Signal("exterior", exterior_score_from_findings([f.severity for f in a.findings]), "damage_detector")] if damage_detector is not None and ont_cat else []
    a.health = compute_health(sig)
    return a


def applicable_ids(components: list[ComponentState]) -> list[str]:
    return [c.component_id for c in components if c.status in (Applicability.applicable, Applicability.optional)]
