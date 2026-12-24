"""Builds the JSON scene payload for the browser AR Studio from capability-resolved vehicles (stdlib only).
Parts appear only if their component resolves to applicable/optional, so the same engine serves cars, bikes, EVs and unknown vehicles."""
from __future__ import annotations

import base64
import hashlib
import json
import sys
from array import array

from ..domain.models import Applicability, ComponentState, Vehicle
from ..domain.registry import load_registry
from ..domain.resolver import generic_vehicle, load_ontology, resolve_components
from .bodygen import build_parts
from .graph import component_knowledge
from .parts import LAYER_ORDER, Part, layer_of

LABELS = {"generic_ev": "Electric Car", "generic_suv": "SUV", "generic_sports": "Sports Car", "generic_pickup": "Pickup Truck", "generic_hatchback": "Hatchback",
          "generic_sedan": "Sedan", "generic_commuter": "Commuter Bike", "generic_sport_bike": "Sport Bike", "generic_cruiser": "Cruiser", "generic_scooter": "Scooter",
          "generic_adventure": "Adventure Bike", "generic_electric_motorcycle": "Electric Motorcycle"}
GROUPS = [{"id": "cars", "label": "CARS"}, {"id": "bikes", "label": "BIKES"}, {"id": "generic", "label": "UNKNOWN VEHICLE"}]
DOTS = ["#ef6b6b", "#5ab0ff", "#f5c451", "#4cc38a", "#b48cff", "#ff9f5a"]
_CAP_PHRASES = [("electric_powertrain", "electric powertrain"), ("hybrid_system", "hybrid system"), ("combustion_engine", "combustion engine"),
                ("manual_transmission", "manual transmission"), ("automatic_transmission", "automatic transmission"), ("turbocharger", "turbocharged"),
                ("chain_drive", "chain drive"), ("belt_drive", "belt drive"), ("shaft_drive", "shaft drive"), ("abs", "ABS"), ("airbags", "airbags"), ("adas", "ADAS")]


def label_for(v: Vehicle) -> str:
    return LABELS.get(v.vehicle_id) or v.vehicle_id.replace("generic_", "").replace("_", " ").title()


def subtitle_for(v: Vehicle) -> str:
    """Only facts present in the vehicle metadata. No dimensions or specs are ever invented."""
    bits = [b for b in (v.body_type if v.body_type != "unknown" else None, v.fuel_type, v.propulsion) if b]
    bits += [text for key, text in _CAP_PHRASES if v.capabilities.get(key) is True]
    return " · ".join(bits) if bits else "capabilities unknown · Generic Vehicle Mode"


def _function(state: ComponentState, ontology_fn: dict[str, str]) -> str:
    k = component_knowledge(state.component_id)
    return (k["function"] if k else ontology_fn.get(state.component_id, "")).strip()


QUANT = 1000.0   # 1 unit = 1000 steps -> int16 covers +-32 units at 1 mm resolution


def encode_mesh(part: Part) -> dict:
    """Quantised, part-centred mesh: int16 xyz + uint16 triangle indices, base64. ~6 bytes/vertex, ~6 bytes/face."""
    xs, ys, zs = ([p[i] for p in part.verts] for i in range(3))
    c = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
    v = array("h", (round((p[i] - c[i]) * QUANT) for p in part.verts for i in range(3))); f = array("H", (i for t in part.faces for i in t))
    if sys.byteorder == "big":
        v.byteswap(); f.byteswap()
    return {"pos": [round(x, 4) for x in c], "v": base64.b64encode(v.tobytes()).decode(), "f": base64.b64encode(f.tobytes()).decode(), "q": QUANT, "wire": part.wire}


def model_spec(v: Vehicle, group: str, idx: int, label: str | None = None) -> dict:
    fn = {c.component_id: c.function for c in load_ontology()}
    states = {s.component_id: s for s in resolve_components(v)}
    wanted = frozenset(cid for cid, s in states.items() if s.status in (Applicability.applicable, Applicability.optional))
    parts = []
    for p in build_parts(v, wanted):
        s = states[p.component_id]
        parts.append({"id": p.component_id, "name": s.name, "system": s.system, "layer": layer_of(s.system), "fn": _function(s, fn), "color": p.color,
                      "safety": s.safety_critical, "status": s.status.value, **encode_mesh(p)})
    order = {lay: i for i, lay in enumerate(LAYER_ORDER)}
    parts.sort(key=lambda x: (order.get(x["layer"], 99), x["id"]))
    return {"id": v.vehicle_id, "label": label or label_for(v), "group": group, "subtitle": subtitle_for(v), "dot": DOTS[idx % len(DOTS)], "parts": parts}


def build_payload(initial: str | None = None, registry: dict[str, Vehicle] | None = None, settings: dict | None = None) -> dict:
    reg = registry if registry is not None else load_registry()
    order = ["generic_hatchback", "generic_sedan", "generic_suv", "generic_sports", "generic_ev", "generic_pickup",
             "generic_commuter", "generic_sport_bike", "generic_cruiser", "generic_scooter", "generic_adventure", "generic_electric_motorcycle"]
    ids = [i for i in order if i in reg] + sorted(i for i in reg if i not in order)
    from ..domain.models import Category
    models = [model_spec(reg[vid], "cars", n) for n, vid in enumerate(i for i in ids if reg[i].category == Category.car)]
    models += [model_spec(reg[vid], "bikes", n) for n, vid in enumerate(i for i in ids if reg[i].category == Category.bike)]
    models.append(model_spec(generic_vehicle("car"), "generic", 0, "Unknown Car"))
    models.append(model_spec(generic_vehicle("bike"), "generic", 1, "Unknown Bike"))
    ver = hashlib.sha1(json.dumps(models, sort_keys=True).encode(), usedforsecurity=False).hexdigest()[:12]
    return {"version": ver, "models": models, "groups": [g for g in GROUPS if any(m["group"] == g["id"] for m in models)],
            "initial": initial if initial in {m["id"] for m in models} else models[0]["id"], "settings": settings or {}}
