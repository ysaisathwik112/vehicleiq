import streamlit as st

from vehicleiq.domain.models import Applicability
from vehicleiq.domain.resolver import resolve_components
from vehicleiq.services.ar_scene import build_payload
from vehicleiq.services.graph import component_knowledge
from vehicleiq.ui import state, theme


@st.cache_data(show_spinner=False, max_entries=4)
def _payload(height: int, particles: int | None) -> dict:
    return build_payload(settings={"height": height, **({"particles": particles} if particles else {})})


theme.inject()
st.markdown("#### AR Studio")
st.caption("Webcam + hand tracking, entirely in your browser — **no video leaves your device**. "
           "Make a fist to assemble, open your hand to explode, twist to rotate, two hands to zoom, peace sign for the next model.")
payload = _payload(int(state.ss("ar_height", 720)), None)
models = {m["id"]: m["label"] for m in payload["models"]}
c1, c2 = st.columns([3, 2])
choice = c1.selectbox("Start with", list(models), format_func=models.get, key="ar_choice")
particles = c2.select_slider("Particle budget (lower = faster on weak devices)", [15000, 25000, 40000, 60000, 90000], value=60000, key="ar_particles")
token = int(state.ss("ar_token", 0))
if state.ss("ar_last_choice", choice) != choice:
    st.session_state["ar_token"] = token = token + 1
    st.session_state["ar_last_choice"] = choice

try:
    from vehicleiq.ui.ar_component import ar_stage
    event = ar_stage({**_payload(720, particles), "initial": choice}, key="ar_stage", token=token)
except Exception:  # noqa: BLE001 - never show a traceback; the rest of the app keeps working
    st.error("The AR stage could not be loaded in this environment. The 3D Garage page offers a non-camera 3D viewer.")
    st.stop()

if event and event.get("selected"):
    cid, vid = event["selected"], event.get("model")
    k = component_knowledge(cid)
    states = {c.component_id: c for c in resolve_components(state.registry().get(vid)) } if vid in state.registry() else {}
    c = states.get(cid)
    st.subheader(c.name if c else cid.replace("_", " ").title())
    st.markdown(theme.chip(event.get("system", "")) + (theme.chip("safety critical") if (c and c.safety_critical) else ""), unsafe_allow_html=True)
    st.write(k["function"] if k else "No curated knowledge for this component yet. Insufficient evidence.")
    for fm in (k or {}).get("failure_modes", []):
        with st.expander(fm["mode"]):
            st.write("**Symptoms:** " + ", ".join(fm["symptoms"])); st.write("**Check:** " + fm["diagnostic"]); st.write("**Maintenance:** " + fm["maintenance"])
    if c and c.status == Applicability.optional:
        st.caption("Optional equipment on this vehicle type.")
    if c and c.notice or (k and k["safety"] == "critical"):
        theme.note("Professional inspection recommended.")
elif event and event.get("model"):
    st.caption(f"Viewing: {models.get(event['model'], event['model'])}")
with st.expander("Browser requirements, privacy and limits"):
    st.markdown("- Needs a modern browser with **WebGL2** and camera permission (HTTPS or localhost). Without a camera, use the mouse: drag = rotate, wheel = zoom, slider = explode.\n"
                "- Hand tracking runs **locally** (MediaPipe Hands bundled with the app — no CDN). Nothing is recorded or uploaded.\n"
                "- Models are schematic and generated from each vehicle's capabilities; an EV has no engine, a scooter no clutch, an unknown vehicle only universal parts.\n"
                "- 'Snap' is detected as a thumb–middle-finger touch pose, not the sound of a finger snap.\n"
                "- Mobile/low-power devices: reduce the particle budget above.")
