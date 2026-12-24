import streamlit as st

from vehicleiq.domain.models import Applicability
from vehicleiq.domain.resolver import resolve_components
from vehicleiq.services.graph import component_knowledge
from vehicleiq.services.parts import VIEWS
from vehicleiq.services.voice import parse_command
from vehicleiq.ui import state, theme
from vehicleiq.ui.viewer3d import build_figure, visible_parts

theme.header("3D Garage", "Interactive 3D model generated from each vehicle's resolved capabilities. Parts that do not apply to the vehicle are not drawn.")
reg = state.registry()


@st.cache_data(max_entries=256, show_spinner=False)
def fig_for(vehicle_id: str, mode: str, view: str, explode: float, body: bool, selected: str | None):
    v = reg[vehicle_id]
    return build_figure(v, tuple(resolve_components(v)), mode, view, explode, body, selected)


ids = sorted(reg)
top = st.columns([2, 2, 2, 1])
vid = top[0].selectbox("Vehicle", ids, format_func=lambda x: x.replace("_", " ").title(), key="g_vehicle")
mode = top[1].segmented_control("Render mode", ["Solid", "X-ray", "Wireframe"], default="Solid", key="g_mode") or "Solid"
view = top[2].selectbox("System view", list(VIEWS), key="g_view")
body = top[3].toggle("Body panels", True, key="g_body")
explode = st.slider("Exploded view", 0.0, 3.0, 0.0, 0.05, key="g_explode", help="Separates the vehicle into the layers that exist for this vehicle type.")
cmd = st.text_input("Command", placeholder='e.g. "show braking system", "x-ray", "switch to exploded view"', key="g_cmd")
if cmd:
    r = parse_command(cmd)
    if r["intent"] == "unknown": st.caption("Command not understood. Try: show engine · show braking system · x-ray · wireframe · explode.")
    else: st.caption(f"Parsed: {r}. Apply it with the controls above (commands are parsed, not auto-applied, to keep the UI predictable).")

v = reg[vid]; comps = resolve_components(v); parts, by, layers = visible_parts(v, comps)
drawn = sorted({p.component_id for p in parts}, key=lambda i: by[i].name)
left, right = st.columns([3, 1.4])
with right:
    sel = st.selectbox("Select component", ["—"] + drawn, format_func=lambda i: "—" if i == "—" else by[i].name, key="g_sel")
    selected = None if sel == "—" else sel
    st.caption(f"Layers for this vehicle: {', '.join(layers)}")
with left:
    st.plotly_chart(fig_for(vid, mode, view, explode, body, selected), width="stretch", config={"displaylogo": False, "scrollZoom": True})
with right:
    if selected:
        c = by[selected]; k = component_knowledge(selected)
        st.markdown(f"#### {c.name}")
        st.markdown(theme.chip(c.system) + theme.chip(c.status.value) + (theme.chip("safety critical") if c.safety_critical else ""), unsafe_allow_html=True)
        st.write(k["function"] if k else (c.reason and "No curated knowledge for this component yet. Insufficient evidence."))
        for fm in (k or {}).get("failure_modes", []):
            with st.expander(fm["mode"]):
                st.write("**Symptoms:** " + ", ".join(fm["symptoms"])); st.write("**Check:** " + fm["diagnostic"]); st.write("**Maintenance:** " + fm["maintenance"])
        if c.notice: theme.note(c.notice)
        st.caption(f"Why {c.status.value}: {c.reason}.")
    else:
        st.info("Pick a component to see its function, failure modes and safety notes.")
with st.expander("Not drawn for this vehicle"):
    hidden = [c for c in comps if c.status in (Applicability.not_applicable, Applicability.unknown)]
    st.dataframe([{"Component": c.name, "Status": c.status.value, "Reason": c.reason} for c in hidden], width="stretch", hide_index=True)
st.caption("Geometry is procedural and schematic (generated per vehicle type from `data/styles.json`; no proprietary CAD). Interior seating is not modelled.")
