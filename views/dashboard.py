import streamlit as st

from vehicleiq.services.compare import compare
from vehicleiq.ui import state, theme

theme.inject()
theme.hero("VehicleIQ · Vehicle Intelligence Platform", "AI understands your vehicle.",
           "Capability-driven inspection for cars, motorcycles, scooters, EVs and unknown vehicles — with explicit evidence, confidence and limits on every result.")
c = st.columns(5)
with c[0]: st.page_link("views/ar_studio.py", label="AR Studio", icon=":material/back_hand:", width="stretch")
with c[1]: st.page_link("views/inspect.py", label="Start inspection", icon=":material/photo_camera:", width="stretch")
with c[2]: st.page_link("views/garage.py", label="3D garage", icon=":material/view_in_ar:", width="stretch")
with c[3]: st.page_link("views/history.py", label="Vehicle history", icon=":material/history:", width="stretch")
with c[4]: st.page_link("views/copilot.py", label="AI copilot", icon=":material/chat:", width="stretch")

hist = state.ss("history", []); last = hist[-1] if hist else None
k = st.columns(4)
with k[0]: theme.card("Last inspection", f"#{last['id']} · {last['category']}" if last else "None yet", big=True)
with k[1]: theme.card("Overall health", "N/A" if not last or last["overall_health"] is None else f"{last['overall_health']:.0f}/100", big=True)
with k[2]: theme.card("Saved inspections", str(len(hist)), big=True)
with k[3]:
    det, err = state.detector(); theme.card("Vehicle detector", "Active" if det else ("Error" if err else "Not configured"), big=True, cls="uv-ok" if det else "uv-warn")
if not last:
    st.info("No inspections yet. Open **Inspect**, upload a photo and save the result to see it here. Nothing on this page is placeholder data.")
st.subheader("Compare vehicle archetypes")
reg = state.registry(); ids = sorted(reg)
a_col, b_col = st.columns(2)
a = a_col.selectbox("Vehicle A", ids, index=ids.index("generic_sedan")); b = b_col.selectbox("Vehicle B", ids, index=ids.index("generic_commuter"))
res = compare(reg[a], reg[b])
st.dataframe([{"Field": f["field"], "A": str(f["a"]), "B": str(f["b"]), "Same": f["equal"]} for f in res["fields"]] +
             [{"Field": f"capability: {x['capability']}", "A": str(x["a"]), "B": str(x["b"]), "Same": x["a"] == x["b"]} for x in res["capabilities"]], width="stretch", hide_index=True)
st.caption("Only fields present on both vehicles are compared; no specification is invented. Not comparable: " + (", ".join(res["not_comparable"]) or "—"))
