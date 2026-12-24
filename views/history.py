import json

import streamlit as st

from vehicleiq.errors import VehicleIQError
from vehicleiq.services.inspection import report_dict, validate_history
from vehicleiq.services.report import build_report_pdf
from vehicleiq.ui import state, theme

theme.header("History", "Kept in this browser session only. Download your history to keep it; Streamlit Cloud storage is ephemeral.")
hist = state.ss("history", [])
if not hist:
    st.info("No saved inspections yet. Run **Inspect → Save to history**, or import a history file below.")
else:
    st.dataframe([{"#": e["id"], "Date": e["date"], "Category": e["category"], "Mode": "Generic" if e["generic_mode"] else "Identified",
                   "Health": "N/A" if e["overall_health"] is None else e["overall_health"], "Findings": len(e["findings"])} for e in reversed(hist)], width="stretch", hide_index=True)
    pick = st.selectbox("Inspection", [e["id"] for e in reversed(hist)], format_func=lambda i: f"#{i}")
    e = next(x for x in hist if x["id"] == pick)
    c = st.columns(3)
    try: c[0].download_button("Download PDF report", build_report_pdf(report_dict(e)), f"inspection-{pick}.pdf", "application/pdf")
    except Exception: c[0].error("The PDF report could not be generated.")
    c[1].download_button("Download history (JSON)", json.dumps(hist, indent=2), "vehicleiq-history.json", "application/json")
    if c[2].button("Delete this inspection"): hist[:] = [x for x in hist if x["id"] != pick]; st.rerun()
    st.json(e, expanded=False)
up = st.file_uploader("Import history (JSON)", type=["json"], key="h_import")
if up is not None and st.button("Import"):
    try:
        data = validate_history(json.loads(up.getvalue().decode("utf-8")))
        have = {x["id"] for x in hist}; hist.extend(x for x in data if x["id"] not in have); st.success(f"Imported {len(data)} entries."); st.rerun()
    except (VehicleIQError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        st.error(getattr(exc, "user_message", "That file is not valid history JSON."))
