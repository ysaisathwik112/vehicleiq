from datetime import date

import streamlit as st

from vehicleiq.services import obd
from vehicleiq.services.maintenance import MaintRecord, maintenance_status
from vehicleiq.ui import theme

theme.header("Diagnostics", "OBD-II is optional. Paste raw adapter responses; no readings are simulated.")
c1, c2 = st.columns(2)
with c1:
    st.subheader("Live parameter (Mode 01)")
    raw = st.text_input("Adapter response", "41 0C 1A F8", help="Example: 41 0D 3C → speed 60 km/h")
    r = obd.decode_pid(raw)
    st.success(f"**{r['name']}** = {r['value']} {r['unit']}") if r["ok"] else st.warning(r["error"])
with c2:
    st.subheader("Trouble codes")
    codes = st.text_input("Codes (comma-separated)", "P0300, P0171"); raw3 = st.text_input("…or raw Mode 03 response", placeholder="43 01 71 03 00 00 00")
    found = [c for c in (x.strip() for x in codes.replace(";", ",").split(",")) if c] + (obd.decode_mode03(raw3) if raw3 else [])
    for c in found[:30]:
        d = obd.interpret_dtc(c)
        (st.error if not d["valid"] else st.info)(f"**{d['code']}** — {d['meaning']}" + (f"  \n_{d['note']}_" if d["valid"] else ""))
st.subheader("Maintenance status")
st.caption("Intervals come from you or the manufacturer manual; none are invented. Rows without an interval show *unknown*.")
base = [{"component": "tire", "last_service_date": None, "interval_days": None, "last_service_km": None, "interval_km": None}]
df = st.data_editor(base, num_rows="dynamic", width="stretch", key="maint", column_config={
    "last_service_date": st.column_config.DateColumn("Last service"), "interval_days": st.column_config.NumberColumn("Interval (days)", min_value=1, step=1),
    "last_service_km": st.column_config.NumberColumn("Last service (km)", min_value=0), "interval_km": st.column_config.NumberColumn("Interval (km)", min_value=1)})
odo = st.number_input("Current odometer (km)", min_value=0.0, value=0.0, step=100.0)
rows = []
for r in df:
    if not r.get("component"): continue
    rec = MaintRecord(str(r["component"]), r.get("last_service_date"), r.get("last_service_km"), int(r["interval_days"]) if r.get("interval_days") else None, r.get("interval_km"))
    rows.append(maintenance_status(rec, date.today(), odo or None))
st.dataframe(rows, width="stretch", hide_index=True)
