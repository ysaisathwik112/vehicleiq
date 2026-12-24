import json

import pytest

from vehicleiq.domain.models import Applicability as A
from vehicleiq.domain.models import Category, ComponentDef, Vehicle
from vehicleiq.domain.registry import load_registry
from vehicleiq.domain.resolver import generic_vehicle, load_ontology, resolve_components
from vehicleiq.errors import ValidationError

REG = load_registry()
ONT = load_ontology()


def st(vid, comp):
    return {c.component_id: c.status for c in resolve_components(REG[vid], ONT)}[comp]


def test_registry_has_twelve_archetypes_without_duplicates():
    assert len(REG) == 12


@pytest.mark.parametrize("vid", sorted(REG))
def test_every_archetype_resolves_all_components(vid):
    assert len(resolve_components(REG[vid], ONT)) == len(ONT)


def test_ev_vs_ice():
    assert st("generic_sedan", "engine") == A.applicable and st("generic_ev", "engine") == A.not_applicable
    assert st("generic_ev", "electric_motor") == A.applicable and st("generic_ev", "battery_12v") == A.not_applicable


def test_bike_rules():
    assert st("generic_commuter", "door") == A.not_applicable
    assert st("generic_scooter", "clutch") == A.not_applicable and st("generic_commuter", "clutch") == A.applicable
    assert st("generic_cruiser", "belt_drive") == A.applicable and st("generic_cruiser", "chain_drive") == A.not_applicable


def test_optional_equipment():
    assert st("generic_suv", "turbocharger") == A.optional and st("generic_hatchback", "turbocharger") == A.not_applicable


@pytest.mark.parametrize("cat", ["car", "bike"])
def test_unknown_vehicle_never_assumes(cat):
    out = {c.component_id: c for c in resolve_components(generic_vehicle(cat), ONT)}
    assert out["wheel"].status == A.applicable and out["engine"].status == A.unknown and out["traction_battery"].status == A.unknown
    assert out["brake_disc"].notice == "Professional inspection recommended."


def test_new_vehicle_needs_only_metadata(tmp_path):
    (tmp_path / "x.json").write_text(json.dumps({"vehicle_id": "new", "category": "car", "capabilities": {"combustion_engine": False, "electric_powertrain": True}}))
    v = load_registry(tmp_path)["new"]
    assert {c.component_id: c.status for c in resolve_components(v, ONT)}["electric_motor"] == A.applicable


@pytest.mark.parametrize("bad", [{}, {"vehicle_id": "x"}, {"vehicle_id": "x", "category": "boat"}, {"vehicle_id": "", "category": "car"}, {"vehicle_id": "x", "category": "car", "capabilities": {"a": "yes"}}])
def test_invalid_vehicle_metadata_rejected(bad):
    with pytest.raises(ValidationError):
        Vehicle.from_dict(bad)


def test_registry_rejects_bad_json_and_duplicates(tmp_path):
    (tmp_path / "a.json").write_text("{not json")
    with pytest.raises(ValidationError):
        load_registry(tmp_path)
    (tmp_path / "a.json").write_text(json.dumps({"vehicle_id": "d", "category": "car"})); (tmp_path / "b.json").write_text(json.dumps({"vehicle_id": "d", "category": "bike"}))
    with pytest.raises(ValidationError):
        load_registry(tmp_path)


def test_component_def_validation():
    with pytest.raises(ValidationError):
        ComponentDef.from_dict({"component_id": "x"})
    assert Category("car") is Category.car
