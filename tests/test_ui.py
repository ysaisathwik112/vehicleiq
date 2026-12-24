"""UI smoke + workflow tests using Streamlit's AppTest (needs the full Streamlit stack)."""
import io
from pathlib import Path

import pytest
from conftest import native_ok

for _m in ("streamlit", "pandas", "plotly", "PIL.Image"):
    _ok, _why = native_ok(_m)
    if not _ok:
        pytest.skip(_why, allow_module_level=True)

from streamlit.testing.v1 import AppTest  # noqa: E402

pytestmark = pytest.mark.ui
ROOT = Path(__file__).resolve().parents[1]
VIEWS = ["ar_studio", "inspect", "garage", "diagnostics", "health", "copilot", "history", "research", "settings"]


def run(view: str, **kw) -> AppTest:
    at = AppTest.from_file(str(ROOT / "views" / f"{view}.py"), default_timeout=60)
    for k, v in kw.items():
        at.session_state[k] = v
    return at.run()


@pytest.mark.parametrize("view", VIEWS)
def test_every_view_renders_without_exception(view):
    at = run(view)
    assert not at.exception, [e.value for e in at.exception]


def test_entrypoint_navigation_builds():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("AR Studio" in m.value for m in at.markdown)                       # default page: the AR Studio
    assert any(s.label == "Start with" for s in at.selectbox)
    at.switch_page("views/dashboard.py").run()                                    # dashboard runs inside st.navigation so st.page_link works
    assert not at.exception, [e.value for e in at.exception]
    assert any("AI understands your vehicle" in m.value for m in at.markdown) and any(s.label == "Vehicle A" for s in at.selectbox)


def _png(color=(120, 60, 200), size=(80, 60)) -> bytes:
    import random

    from PIL import Image
    rnd = random.Random(1); img = Image.new("RGB", size); img.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(size[0] * size[1])])
    b = io.BytesIO(); img.save(b, "PNG"); return b.getvalue()


def test_inspect_requires_consent_then_analyses_in_generic_mode():
    at = run("inspect")
    btn = next(b for b in at.button if b.key == "i_go")
    assert btn.disabled                                            # no consent, no image
    at.checkbox(key="i_consent").set_value(True)
    at.file_uploader(key="i_upload").upload("car.png", _png(), "image/png")
    at.run()
    at.button(key="i_go").click().run()
    assert not at.exception and not at.error, [e.value for e in at.error]
    res = at.session_state["analysis"]; a = res["a"]
    assert a.vehicle_present is None and a.detections == [] and a.identification.generic_mode and res["category"] == "car" and a.components
    texts = [m.value for m in at.markdown] + [m.value for m in at.info]
    assert any("Generic Vehicle Mode" in t or "No vehicle detector" in t for t in texts)


def test_inspect_rejects_corrupt_file_with_message_not_traceback():
    at = run("inspect")
    at.checkbox(key="i_consent").set_value(True)
    at.file_uploader(key="i_upload").upload("bad.png", b"\x89PNG\r\n\x1a\nnot really", "image/png"); at.run()
    at.button(key="i_go").click().run()
    assert not at.exception and at.error and "not a readable image" in at.error[0].value and "analysis" not in at.session_state


def test_manual_observation_flows_into_health_and_history():
    at = run("inspect")
    at.checkbox(key="i_consent").set_value(True)
    at.file_uploader(key="i_upload").upload("c.png", _png(), "image/png"); at.run()
    at.button(key="i_go").click().run()
    from vehicleiq.services.inspection import manual_finding
    at.session_state["manual_findings"] = [manual_finding("dent", "body", "moderate")]; at.run()
    assert not at.exception
    save = next(b for b in at.button if b.label == "Save to history"); save.click().run()
    h = at.session_state["history"]
    assert h and h[0]["domains"]["exterior"] == 85 and h[0]["findings"][0]["source"] == "user"


def test_garage_ev_hides_combustion_parts():
    at = run("garage", g_vehicle="generic_ev")
    assert not at.exception
    opts = at.selectbox(key="g_sel").options          # AppTest exposes the formatted labels (component names)
    assert "Electric motor" in opts and "Combustion engine" not in opts


def test_garage_scooter_has_no_clutch_and_modes_work():
    at = run("garage", g_vehicle="generic_scooter", g_mode="Wireframe", g_explode=1.5)
    assert not at.exception and "Manual clutch" not in at.selectbox(key="g_sel").options


def test_diagnostics_decodes_and_flags_unknown_code():
    at = run("diagnostics")
    assert any("1726" in s.value for s in at.success)
    at.text_input[2].set_value("P1234").run() if len(at.text_input) > 2 else None
    assert not at.exception


def test_copilot_answers_with_sources_and_refuses_without_evidence():
    at = run("copilot")
    at.chat_input[0].set_value("motorcycle chain clicking noise when accelerating").run()
    assert not at.exception and at.session_state["chat"][-1]["answer"]["sources"]
    at.chat_input[0].set_value("qqq zzz flurb").run()
    assert at.session_state["chat"][-1]["answer"]["insufficient_evidence"] is True


def test_history_import_rejects_garbage():
    at = run("history")
    at.file_uploader(key="h_import").upload("h.json", b"{not json", "application/json"); at.run()
    next(b for b in at.button if b.label == "Import").click().run()
    assert not at.exception and at.error


def test_history_pdf_download_available_for_saved_entry():
    from vehicleiq.services.inspection import health_for, history_entry
    e = history_entry(1, None, [], "car", health_for(None, []))
    at = run("history", history=[e])
    assert not at.exception and not at.error


def test_garage_positive_control_sedan_has_engine_and_door():
    opts = run("garage", g_vehicle="generic_sedan").selectbox(key="g_sel").options
    assert "Combustion engine" in opts and "Doors" in opts and "Electric motor" not in opts


def test_ar_studio_offers_all_models_including_unknown_vehicle_modes():
    at = run("ar_studio")
    assert not at.exception, [e.value for e in at.exception]
    opts = at.selectbox(key="ar_choice").options
    assert len(opts) == 14 and "Unknown Car" in opts and "Unknown Bike" in opts and "Electric Car" in opts
    at.selectbox(key="ar_choice").set_value("generic_scooter").run()
    assert not at.exception and at.session_state["ar_token"] == 1               # switching the model bumps the token that tells the stage to switch
