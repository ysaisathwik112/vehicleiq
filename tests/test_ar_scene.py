import json
import re

import pytest

from vehicleiq.domain.registry import load_registry
from vehicleiq.domain.resolver import load_ontology
from vehicleiq.services.ar_scene import DOTS, build_payload, label_for, subtitle_for

P = build_payload()
M = {m["id"]: m for m in P["models"]}
ONT = {c.component_id: c for c in load_ontology()}


def ids(model):
    return {p["id"] for p in M[model]["parts"]}


def test_payload_is_json_serialisable_and_compact():
    assert len(json.dumps(P)) < 1_000_000 and P["version"] and P["initial"] in M


def test_all_registry_vehicles_plus_two_generic_modes():
    assert len(P["models"]) == 14 and {g["id"] for g in P["groups"]} == {"cars", "bikes", "generic"}
    assert [m["id"] for m in P["models"] if m["group"] == "generic"] == ["generic_car", "generic_bike"]


def test_capability_filtering_in_ar():
    assert "engine" in ids("generic_sedan") and "engine" not in ids("generic_ev") and "electric_motor" in ids("generic_ev")
    assert "traction_battery" in ids("generic_ev") and "traction_battery" not in ids("generic_sedan")
    assert "door" not in ids("generic_commuter") and "clutch" not in ids("generic_scooter") and "clutch" in ids("generic_commuter")
    assert "chain_drive" in ids("generic_sport_bike") and "belt_drive" in ids("generic_cruiser") and "belt_drive" not in ids("generic_sport_bike")


def test_unknown_vehicle_shows_only_universal_parts_never_assumes():
    g = ids("generic_car")
    assert {"wheel", "tire", "headlight", "body"} <= g and not ({"engine", "traction_battery", "electric_motor", "turbocharger", "clutch"} & g)
    assert "unknown" in M["generic_car"]["subtitle"].lower()


@pytest.mark.parametrize("mid", sorted(M))
def test_every_part_is_valid_and_references_ontology(mid):
    for p in M[mid]["parts"]:
        assert p["id"] in ONT and p["status"] in ("applicable", "optional") and isinstance(p["wire"], bool)
        assert len(p["pos"]) == 3 and all(isinstance(x, (int, float)) for x in p["pos"]) and p["v"] and p["f"] and p["q"] == 1000.0
        assert p["color"].startswith("#") and p["layer"] and p["name"]
    assert len(M[mid]["parts"]) >= 20


def test_function_text_comes_from_data_not_invented():
    d = {p["id"]: p["fn"] for p in M["generic_sedan"]["parts"]}
    assert d["brake_disc"].startswith("Converts kinetic energy") and all(isinstance(v, str) for v in d.values())
    assert all(p["safety"] for p in M["generic_sedan"]["parts"] if p["id"] in ("brake_disc", "tire", "wheel"))


def test_subtitles_use_only_metadata_no_numeric_specs():
    reg = load_registry()
    for v in reg.values():
        sub = subtitle_for(v)
        assert sub and not re.search(r"\d", sub)            # no dimensions / power figures are ever invented
    assert "electric powertrain" in M["generic_ev"]["subtitle"] and "manual transmission" in M["generic_hatchback"]["subtitle"]
    assert label_for(reg["generic_ev"]) == "Electric Car" and DOTS


def test_initial_selection_and_deterministic_version():
    assert build_payload("generic_scooter")["initial"] == "generic_scooter" and build_payload("nope")["initial"] == P["models"][0]["id"]
    assert build_payload("generic_scooter")["version"] == P["version"]       # version depends on data, not on the selection
