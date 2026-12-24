"""Regression tests for 'every car body looks the same': each vehicle TYPE must have its own measurable design."""
import base64
import itertools
from array import array

import pytest

from vehicleiq.domain.models import Applicability as A
from vehicleiq.domain.models import Vehicle
from vehicleiq.domain.registry import load_registry
from vehicleiq.domain.resolver import generic_vehicle, load_ontology, resolve_components
from vehicleiq.services.ar_scene import QUANT, build_payload, encode_mesh
from vehicleiq.services.bodygen import build_parts, load_styles, style_key
from vehicleiq.services.mesh import bbox

REG = load_registry(); ONT = {c.component_id: c for c in load_ontology()}
CARS = ["generic_hatchback", "generic_sedan", "generic_suv", "generic_sports", "generic_ev", "generic_pickup"]
BIKES = ["generic_commuter", "generic_sport_bike", "generic_cruiser", "generic_scooter", "generic_adventure", "generic_electric_motorcycle"]


def parts_of(vehicle):
    st = frozenset(c.component_id for c in resolve_components(vehicle) if c.status in (A.applicable, A.optional))
    return build_parts(vehicle, st)


def ids(vehicle):
    return {p.component_id for p in parts_of(vehicle)}


def box_of(vehicle, *cids):
    sel = [p for p in parts_of(vehicle) if p.component_id in cids]
    lo, hi = bbox(([v for p in sel for v in p.verts], []))
    return lo, hi


def silhouette(vehicle, n=24):
    """Top outline (max y) of the whole vehicle sampled along its length -> comparable design signature."""
    pts = [v for p in parts_of(vehicle) if p.component_id not in ("wheel", "tire") for v in p.verts]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts); sig = []
    for i in range(n):
        x = x0 + (x1 - x0) * (i + 0.5) / n; ys = [p[1] for p in pts if abs(p[0] - x) < (x1 - x0) / n]
        sig.append(max(ys) if ys else 0.0)
    return sig


@pytest.mark.parametrize("vid", sorted(REG))
def test_every_vehicle_builds_valid_meshes_for_real_components(vid):
    v = REG[vid]; ps = parts_of(v)
    assert len(ps) >= 20
    for p in ps:
        assert p.component_id in ONT and v.category in ONT[p.component_id].vehicle_types
        assert all(0 <= i < len(p.verts) for t in p.faces for i in t) and all(len(set(t)) == 3 for t in p.faces)
        assert all(abs(c) < 30 for q in p.verts for c in q)            # fits the int16 quantisation range


def test_car_types_have_measurably_different_proportions():
    h = {k: box_of(REG[k], "body", "roof", "hood", "windshield")[1][1] for k in CARS}      # overall height of the bodywork
    ln = {k: (lambda b: b[1][0] - b[0][0])(box_of(REG[k], "body", "bumper")) for k in CARS}
    assert h["generic_sports"] < h["generic_sedan"] < h["generic_suv"]
    assert h["generic_sports"] < 1.25 and h["generic_suv"] > 1.7
    assert ln["generic_hatchback"] < ln["generic_sedan"] < ln["generic_pickup"]
    assert ln["generic_hatchback"] < 4.2 and ln["generic_pickup"] > 5.0


@pytest.mark.parametrize("group", [CARS, BIKES])
def test_no_two_vehicle_types_share_a_silhouette(group):
    """The reported bug: all bodies looked identical. Every pair must differ clearly in outline."""
    sigs = {k: silhouette(REG[k]) for k in group}
    for a, b in itertools.combinations(group, 2):
        sa, sb = sigs[a], sigs[b]
        if len(sa) == len(sb):
            diff = sum(abs(x - y) for x, y in zip(sa, sb, strict=True)) / len(sa)
            assert diff > 0.03, (a, b, diff)
    assert len({tuple(round(x, 2) for x in s) for s in sigs.values()}) == len(group)


def test_body_meshes_are_all_different_between_car_types():
    meshes = {k: next(p for p in parts_of(REG[k]) if p.component_id == "body").verts for k in CARS}
    assert len({hash(v) for v in meshes.values()}) == len(CARS)


def test_type_specific_features_follow_capabilities_and_style():
    assert "cargo_bed" in ids(REG["generic_pickup"]) and all("cargo_bed" not in ids(REG[k]) for k in CARS if k != "generic_pickup")
    assert "spoiler" in ids(REG["generic_sports"]) and "spoiler" not in ids(REG["generic_suv"]) and "spoiler" not in ids(REG["generic_hatchback"])
    sp = box_of(REG["generic_sports"], "spoiler"); assert sp[1][1] > 0.9                    # a raised wing, not a lip
    assert "engine" not in ids(REG["generic_ev"]) and {"traction_battery", "electric_motor"} <= ids(REG["generic_ev"])
    assert "fairing" in ids(REG["generic_sport_bike"]) and "fairing" in ids(REG["generic_scooter"]) and "fairing" not in ids(REG["generic_cruiser"])
    assert "fuel_tank" not in ids(REG["generic_electric_motorcycle"]) and "engine" not in ids(REG["generic_electric_motorcycle"]) and "traction_battery" in ids(REG["generic_electric_motorcycle"])
    assert "clutch" not in ids(REG["generic_scooter"]) and "door" not in ids(REG["generic_cruiser"])
    assert "belt_drive" in ids(REG["generic_cruiser"]) and "chain_drive" in ids(REG["generic_sport_bike"])


def test_bike_types_have_their_own_geometry():
    def wheel_boxes(k):
        tires = sorted((p for p in parts_of(REG[k]) if p.component_id == "tire"), key=lambda p: bbox((list(p.verts), []))[0][0])
        rear, front = (bbox((list(t.verts), [])) for t in tires)
        return rear, front
    wb, rr, fr = {}, {}, {}
    for k in BIKES:
        rear, front = wheel_boxes(k); wb[k] = (front[0][0] + front[1][0]) / 2 - (rear[0][0] + rear[1][0]) / 2
        fr[k] = (front[1][1] - front[0][1]) / 2; rr[k] = rear[1][2] - rear[0][2]
    assert wb["generic_scooter"] < wb["generic_commuter"] < wb["generic_sport_bike"] < wb["generic_adventure"] < wb["generic_cruiser"]
    assert fr["generic_scooter"] < fr["generic_commuter"] < fr["generic_adventure"]                      # small scooter wheels, tall 21-inch-style adventure front
    assert rr["generic_cruiser"] > rr["generic_commuter"]                                                 # fat cruiser rear tyre
    top = {k: box_of(REG[k], "seat")[1][1] for k in BIKES}
    assert top["generic_cruiser"] < top["generic_sport_bike"] < top["generic_adventure"]                 # low cruiser, tall adventure seat


def test_unknown_vehicle_uses_neutral_generic_design_and_never_assumes():
    car, bike = generic_vehicle("car"), generic_vehicle("bike")
    assert style_key(car) == "generic_car" and style_key(bike) == "generic_bike"
    assert not ({"engine", "traction_battery", "cargo_bed", "spoiler", "fairing", "fuel_tank", "clutch"} & (ids(car) | ids(bike)))
    assert {"wheel", "tire", "body", "roof"} <= ids(car) and {"wheel", "tire", "frame", "seat"} <= ids(bike)


def test_new_vehicle_needs_only_metadata_to_get_a_design():
    v = Vehicle.from_dict({"vehicle_id": "my_new_truck", "category": "car", "style": "pickup", "capabilities": {"combustion_engine": True, "pickup_bed": True}})
    assert style_key(v) == "pickup" and "cargo_bed" in ids(v)
    assert style_key(Vehicle.from_dict({"vehicle_id": "x", "category": "car", "body_type": "suv"})) == "suv"            # falls back to body_type
    assert style_key(Vehicle.from_dict({"vehicle_id": "y", "category": "bike", "style": "nonsense"})) == "generic_bike"  # unknown style -> neutral


def test_every_style_in_data_file_is_used_by_a_registry_vehicle_or_generic():
    used = {style_key(v) for v in REG.values()} | {"generic_car", "generic_bike"}
    assert used == set(load_styles()["car"]) | set(load_styles()["bike"])


def test_mesh_encoding_roundtrips_within_quantisation_error():
    p = next(p for p in parts_of(REG["generic_sedan"]) if p.component_id == "body"); e = encode_mesh(p)
    v = array("h"); v.frombytes(base64.b64decode(e["v"])); f = array("H"); f.frombytes(base64.b64decode(e["f"]))
    assert len(v) == len(p.verts) * 3 and len(f) == len(p.faces) * 3 and e["q"] == QUANT
    for i, q in enumerate(p.verts[:50]):
        for k in range(3):
            assert abs(v[i * 3 + k] / QUANT + e["pos"][k] - q[k]) < 1.2 / QUANT


def test_payload_size_is_bounded():
    import json
    assert len(json.dumps(build_payload())) < 1_000_000


def test_plotly_figures_build_for_every_vehicle_and_mode():
    pytest.importorskip("plotly")
    from vehicleiq.ui.viewer3d import build_figure
    for vid in ("generic_sedan", "generic_pickup", "generic_cruiser"):
        v = REG[vid]; comps = tuple(resolve_components(v))
        for mode in ("Solid", "X-ray", "Wireframe"):
            fig = build_figure(v, comps, mode, "All systems", 0.8, True, "wheel")
            assert len(fig.data) >= 20
