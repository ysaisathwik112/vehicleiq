import json

import pytest

from vehicleiq.errors import ValidationError
from vehicleiq.services.health import Signal
from vehicleiq.services.inspection import all_findings, health_for, history_entry, manual_finding, report_dict, validate_history


def test_manual_finding_validation_and_safety():
    f = manual_finding("tire_damage", "tire", "minor", "x" * 500)
    assert f["source"] == "user" and f["confidence"] is None and f["recommendation"] == "Professional inspection recommended." and len(f["notes"]) == 300
    assert "Monitor" in manual_finding("scratch", "door", "minor")["recommendation"]
    for args in [("laser", "door", "minor"), ("scratch", "door", "huge"), ("scratch", "  ", "minor")]:
        with pytest.raises(ValidationError):
            manual_finding(*args)


def test_health_only_from_evidence():
    assert health_for(None, []).overall is None
    h = health_for(None, [manual_finding("scratch", "door", "moderate")])
    assert h.domains["exterior"] == 85 and h.domains["mechanical"] is None
    h = health_for(None, [], [Signal("mechanical", 70, "user")]); assert h.overall == 70 and h.domains["exterior"] is None


def test_history_roundtrip_and_validation():
    m = [manual_finding("dent", "body", "minor")]
    e = history_entry(1, None, m, "car", health_for(None, m))
    assert validate_history(json.loads(json.dumps([e])))[0]["id"] == 1 and report_dict(e)["date"] == e["date"][:10]
    assert all_findings(None, m)[0]["source"] == "user"
    for bad in ["x", [1], [{"id": 1}], [{"id": 1, "date": "d", "category": "car", "findings": "no", "domains": {}}], [e] * 300]:
        with pytest.raises(ValidationError):
            validate_history(bad)


def test_viewer_filters_by_resolved_state():
    pytest.importorskip("plotly")
    from vehicleiq.domain.registry import load_registry
    from vehicleiq.domain.resolver import resolve_components
    from vehicleiq.ui.viewer3d import visible_parts
    reg = load_registry()
    ids = lambda v: {p.component_id for p in visible_parts(reg[v], resolve_components(reg[v]))[0]}
    assert "engine" in ids("generic_sedan") and "engine" not in ids("generic_ev") and "electric_motor" in ids("generic_ev")
    assert "door" not in ids("generic_commuter") and "clutch" not in ids("generic_scooter")
    _, _, layers = visible_parts(reg["generic_ev"], resolve_components(reg["generic_ev"]))
    assert "Powertrain" not in layers and "Electrical & EV" in layers   # layers are dynamic per vehicle
