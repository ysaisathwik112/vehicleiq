import streamlit as st

from vehicleiq.services.health import DOMAINS, Signal
from vehicleiq.services.inspection import health_for
from vehicleiq.ui import state, theme

theme.header("Vehicle Health", "Computed only from evidence you provide or from your latest inspection. Domains without evidence stay N/A — nothing is estimated.")
res = st.session_state.get("analysis"); manual = state.ss("manual_findings", [])
extra: list[Signal] = []
cols = st.columns(3)
for i, d in enumerate(d for d in DOMAINS if d != "exterior"):
    with cols[i % 3]:
        if st.checkbox(f"I have evidence for {d.replace('_', ' ')}", key=f"h_use_{d}"):
            extra.append(Signal(d, st.slider(f"{d.replace('_', ' ').title()} score", 0, 100, 80, key=f"h_{d}"), "user"))
h = health_for(res["a"] if res else None, manual, extra)
top = st.columns([1, 2])
with top[0]: theme.card("Overall health", "N/A" if h.overall is None else f"{h.overall:.0f}/100", big=True)
with top[1]:
    for d in DOMAINS:
        v = h.domains[d]; st.progress(0.0 if v is None else v / 100, text=f"{d.replace('_', ' ').title()}: {'N/A' if v is None else f'{v:.0f}'}  ({h.evidence_count[d]} signals)")
st.caption(h.note + " Damage penalties (5/15/30 points for minor/moderate/severe) are a documented heuristic, not a validated engineering metric.")
