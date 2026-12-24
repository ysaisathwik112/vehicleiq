import json
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from vehicleiq.config import DATA_DIR
from vehicleiq.domain.models import Detection
from vehicleiq.domain.registry import load_registry
from vehicleiq.errors import ValidationError, VehicleIQError
from vehicleiq.services import obd
from vehicleiq.services.compare import compare
from vehicleiq.services.copilot import INSUFFICIENT, Context, answer
from vehicleiq.services.damage import assess_damage
from vehicleiq.services.graph import export_cypher, failure_modes_for_symptom, triples
from vehicleiq.services.health import Signal, compute_health, exterior_score_from_findings
from vehicleiq.services.identify import LevelPrediction as P
from vehicleiq.services.identify import identify
from vehicleiq.services.llm import OpenAICompatibleProvider
from vehicleiq.services.maintenance import MaintRecord, maintenance_status
from vehicleiq.services.metrics import evaluate
from vehicleiq.services.rag import RagIndex, chunk_text
from vehicleiq.services.tracking import DetectionScheduler, IoUTracker
from vehicleiq.services.twin import DigitalTwin, Observation
from vehicleiq.services.voice import parse_command

RAG = RagIndex(); RAG.ingest_dir(DATA_DIR / "docs")
IDS = ["brake_disc", "tire", "engine", "chain_drive", "traction_battery"]


def test_identify_stops_at_first_low_confidence_level():
    r = identify({"category": P("car", .95, "m"), "body_type": P("suv", .8, "m"), "manufacturer": P("x", .9, "m"), "model": P("y", .5, "m")})
    assert r.generic_mode and set(r.accepted) == {"category", "body_type", "manufacturer"} and r.message == "Vehicle model could not be confidently identified."
    assert identify({}).generic_mode and not identify({lvl: P("v", .99, "m") for lvl in ("category", "body_type", "manufacturer", "model")}).generic_mode


def test_health_never_fabricates():
    r = compute_health([]); assert r.overall is None and r.note == "Insufficient evidence."
    r = compute_health([Signal("exterior", 90, "d")]); assert r.overall == 90 and r.domains["ev_battery"] is None
    with pytest.raises(ValidationError):
        compute_health([Signal("nope", 1, "s")])
    assert compute_health([Signal("exterior", 500, "s")]).overall == 100  # clamped


def test_exterior_penalties_and_bad_severity():
    assert exterior_score_from_findings(["minor", "moderate", "severe"]) == 50 and exterior_score_from_findings(["severe"] * 5) == 0
    with pytest.raises(ValidationError):
        exterior_score_from_findings(["catastrophic"])


def test_obd_decode():
    assert obd.decode_pid("41 0C 1A F8")["value"] == 1726.0 and obd.decode_pid("41 0D 3C")["value"] == 60 and obd.decode_pid("41 05 7B")["value"] == 83
    assert not obd.decode_pid("NO DATA")["ok"] and not obd.decode_pid("41 99 00")["ok"] and not obd.decode_pid("41 0C 1A")["ok"]
    assert obd.decode_dtc_bytes(0x01, 0x33) == "P0133" and obd.decode_dtc_bytes(0xC1, 0x23) == "U0123"
    assert obd.decode_mode03("43 01 71 03 00 00 00") == ["P0171", "P0300"]
    assert obd.interpret_dtc("p0300")["meaning"].startswith("Random") and "Insufficient evidence" in obd.interpret_dtc("P1234")["meaning"] and not obd.interpret_dtc("XYZ")["valid"]


def test_maintenance_never_invents_intervals():
    t = date(2026, 10, 6)
    assert maintenance_status(MaintRecord("tire"), t)["status"] == "unknown"
    assert maintenance_status(MaintRecord("tire", date(2026, 1, 1), interval_days=100), t)["status"] == "overdue"
    assert maintenance_status(MaintRecord("tire", date(2026, 9, 1), interval_days=100), t)["status"] == "ok"
    assert maintenance_status(MaintRecord("x", last_service_km=0, interval_km=5000), t, 6000)["status"] == "overdue"
    assert maintenance_status(MaintRecord("x", interval_days=30), t)["status"] == "unknown"


def test_graph_and_cypher():
    assert ("brake_disc", "HAS_FAILURE_MODE", "Wear or scoring") in triples() and "MERGE" in export_cypher()
    assert any(m["component"] == "chain_drive" for m in failure_modes_for_symptom("clicking noise when accelerating"))


def test_rag_retrieval_and_rejection():
    r = RAG.retrieve("how do I check a motorcycle chain slack"); assert r and r[0][1].doc == "chain_drive.md"
    assert RAG.retrieve("zxqv wibble frobnicate") == [] and RagIndex().retrieve("anything") == [] and len(chunk_text("w " * 1000)) >= 3


def test_copilot_sections_and_no_hallucination():
    a = answer("The bike makes a clicking noise while accelerating, chain", Context(), RAG, IDS)
    assert a.sources and a.unknown and not a.observed and any("chain" in s.lower() for s in a.inferred)
    a = answer("What is wrong with the brake disc?", Context(observations=[{"component": "brake_disc", "finding": "visible scoring", "confidence": .8, "source": "user"}]), RAG, IDS)
    assert a.observed and a.safety_notice == "Professional inspection recommended."
    b = answer("qqq zzz flurb", Context(), RAG, IDS); assert b.insufficient_evidence and b.inferred == [INSUFFICIENT] and b.confidence is None


def test_llm_adapter_and_graceful_failure():
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"])); out = json.dumps({"choices": [{"message": {"content": "rephrased"}}]}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(out)
        def log_message(self, *a): pass
    srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    p = OpenAICompatibleProvider(f"http://127.0.0.1:{srv.server_port}/v1", "m", "k")
    assert answer("motorcycle chain clicking", Context(), RAG, IDS, p).inferred[0] == "rephrased"
    assert answer("qqq zzz flurb", Context(), RAG, IDS, p).inferred == [INSUFFICIENT]   # never called without evidence
    srv.shutdown()
    dead = OpenAICompatibleProvider("http://127.0.0.1:9/v1", "m", timeout=0.5)
    assert answer("motorcycle chain clicking", Context(), RAG, IDS, dead).inferred[0] != "rephrased"   # failure never breaks the answer
    with pytest.raises(VehicleIQError):
        OpenAICompatibleProvider("file:///etc/passwd", "m")   # regression: scheme validation


def test_compare_only_common_fields():
    reg = load_registry(); r = compare(reg["generic_sedan"], reg["generic_commuter"])
    assert "category" in {f["field"] for f in r["fields"]} and "manufacturer" in r["not_comparable"] and "manufacturer" not in {f["field"] for f in r["fields"]}


def test_twin_evolves():
    tw = DigitalTwin("v1")
    tw.apply([Observation("tire", "ok", .9, "d", "t1")], {"voltage": 12.4}).apply([Observation("tire", "worn", .8, "d", "t2")])
    assert tw.component_state["tire"].condition == "worn" and len(tw.changes_for("tire")) == 2 and tw.sensor_state["voltage"] == 12.4


def test_voice_commands():
    assert parse_command("Show me the braking system") == {"intent": "show_system", "system": "braking"}
    assert parse_command("switch to exploded view")["mode"] == "exploded" and parse_command("blah")["intent"] == "unknown"


def test_tracker_and_scheduler():
    calls = {"n": 0}
    def det(_):
        calls["n"] += 1; return [Detection("car", .9, (10 + calls["n"], 10, 110 + calls["n"], 60), "s")]
    sch = DetectionScheduler(det, every_n=4); ids = set()
    for _ in range(12):
        tr = sch.process(None); assert len(tr) == 1; ids.add(tr[0].track_id)
    assert calls["n"] == 3 and ids == {1}
    t = IoUTracker(max_missed=1); t.update([Detection("car", .9, (0, 0, 10, 10), "m"), Detection("car", .9, (100, 100, 110, 110), "m")])
    assert {x.track_id for x in t.tracks} == {1, 2}; t.update([]); t.update([]); assert t.tracks == []


def test_damage_rules():
    dets = [Detection("scratch", .9, (0, 0, 10, 10), "dm"), Detection("tire_damage", .8, (0, 0, 200, 100), "dm"), Detection("scratch", .2, (0, 0, 5, 5), "dm"), Detection("person", .99, (0, 0, 5, 5), "dm")]
    f = assess_damage(dets, (1000, 1000), [Detection("front_bumper", .9, (0, 0, 300, 300), "c")])
    assert len(f) == 2 and f[0].severity == "minor" and f[0].location == "front_bumper"
    assert f[1].recommendation == "Professional inspection recommended." and "cannot be confirmed" in f[1].caveat


def test_eval_metrics_known_values():
    gt = [[("car", (0, 0, 10, 10))], [("car", (0, 0, 10, 10)), ("bike", (20, 20, 30, 30))]]
    pr = [[("car", .9, (0, 0, 10, 10))], [("car", .8, (0, 0, 10, 10)), ("car", .7, (50, 50, 60, 60))]]
    r = evaluate(pr, gt)
    assert r["precision"] == pytest.approx(2 / 3, abs=1e-3) and r["recall"] == pytest.approx(2 / 3, abs=1e-3) and r["per_class_ap"] == {"bike": 0.0, "car": 1.0}
    with pytest.raises(ValueError):
        evaluate([[]], [[], []])
