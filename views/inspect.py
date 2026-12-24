import logging
import time

import streamlit as st
from PIL import ImageDraw

from vehicleiq.domain.models import Applicability
from vehicleiq.domain.resolver import generic_vehicle, resolve_components
from vehicleiq.errors import VehicleIQError
from vehicleiq.services.damage import DAMAGE_TYPES, SEVERITIES
from vehicleiq.services.imaging import decode_image
from vehicleiq.services.inspection import health_for, history_entry, manual_finding
from vehicleiq.services.pipeline import analyze
from vehicleiq.ui import state, theme

log = logging.getLogger("vehicleiq.inspect")
theme.header("Inspect", "Upload or capture a photo. Results always show confidence, source and limits; missing models are reported, never faked.")
s = state.settings(); det, det_err = state.detector("detector"); dmg, dmg_err = state.detector("damage")
for e in (det_err, dmg_err):
    if e: st.warning(e)
m = st.columns(3)
m[0].markdown(f"**Vehicle detector:** {'active — ' + det.name if det else 'not configured'}")
m[1].markdown(f"**Damage model:** {'active — ' + dmg.name if dmg else 'not configured'}")
m[2].markdown("**Image storage:** none (processed in memory)")
if det is None:
    st.info("No detection model is configured, so the app runs in **Generic Vehicle Mode** using the category you choose below "
            "(this is *your* input, not an AI prediction). See Settings for enabling a detector.")

consent = st.checkbox("I understand the image is sent to this app's server for analysis and is not stored.", key="i_consent")
tab_up, tab_cam = st.tabs(["Upload image", "Use camera"])
with tab_up: upload = st.file_uploader("JPEG, PNG or WebP", type=["jpg", "jpeg", "png", "webp"], key="i_upload")
with tab_cam: shot = st.camera_input("Take a photo", key="i_cam", disabled=not consent)
source = shot or upload
manual_cat = st.radio("Vehicle category (used only when no detector is configured)", ["car", "bike"], horizontal=True, key="i_cat") if det is None else None

if st.button("Analyze", type="primary", disabled=not (consent and source), key="i_go"):
    t0 = time.perf_counter()
    try:
        with st.spinner("Analysing…"):
            img = decode_image(source.getvalue(), s)
            a = analyze(img, det, dmg, manual_cat)
            ann = img.copy(); d = ImageDraw.Draw(ann)
            for x in a.detections:
                d.rectangle(x.box, outline="#5ab0ff", width=max(2, img.width // 300)); d.text((x.box[0] + 4, max(0, x.box[1] - 12)), f"{x.label} {x.confidence:.0%}", fill="#5ab0ff")
        st.session_state["analysis"] = {"a": a, "image": ann, "category": a.vehicle_category if a.vehicle_category != "unknown" else (manual_cat or "unknown")}
        st.session_state["manual_findings"] = []
        log.info("analysis done in %.0f ms (detector=%s)", (time.perf_counter() - t0) * 1000, bool(det))
    except VehicleIQError as exc:
        st.error(exc.user_message)
    except Exception:  # noqa: BLE001 - never leak stack traces to users
        log.exception("analysis failed"); st.error("The image could not be analysed. Try a different image.")

res = st.session_state.get("analysis")
if not res:
    st.stop()
a, manual = res["a"], state.ss("manual_findings", [])
left, right = st.columns([3, 2])
left.image(res["image"], caption=f"{a.size[0]}×{a.size[1]} px", width="stretch")
with right:
    st.markdown(theme.chip(f"category: {res['category']}") + theme.chip("Generic Vehicle Mode" if a.identification.generic_mode else "Identified"), unsafe_allow_html=True)
    if a.category_confidence is not None: st.metric("Category confidence", f"{a.category_confidence:.0%}")
    if a.identification.message and a.vehicle_present is not False: theme.note(a.identification.message)
    if a.message: theme.note(a.message)
    if a.quality.advice: theme.note(a.quality.advice)
    if a.multiple_vehicles: theme.note("Multiple vehicles detected; analysing the largest.")
    q = a.quality; st.caption(f"Sharpness {q.sharpness} · brightness {q.brightness} · contrast {q.contrast}")
health = health_for(a, manual)
tabs = st.tabs(["Components", "Findings", "Health & save"])
with tabs[0]:
    if not a.components and res["category"] in ("car", "bike"): a.components = resolve_components(generic_vehicle(res["category"]))
    if a.components:
        f = st.multiselect("Status filter", [x.value for x in Applicability], default=["applicable", "optional", "unknown"], key="i_f")
        rows = [{"Component": c.name, "System": c.system, "Status": c.status.value, "Safety critical": c.safety_critical, "Why": c.reason}
                for c in a.components if c.status.value in f]
        st.dataframe(rows, width="stretch", hide_index=True)
    else: st.info("Choose a vehicle category or use a detector to resolve components.")
with tabs[1]:
    st.markdown("**Model findings**")
    if a.findings: st.dataframe([{k: v for k, v in f.__dict__.items() if k != "caveat"} for f in a.findings], width="stretch", hide_index=True)
    else: st.caption("No model findings. " + ("A damage model is not configured; absence of findings is not proof of no damage." if dmg is None else "None detected above the confidence threshold."))
    st.markdown("**Your observations**")
    comp_opts = sorted({c.component_id: c.name for c in a.components if c.status in (Applicability.applicable, Applicability.optional)}.items(), key=lambda kv: kv[1])
    with st.form("manual", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        loc = c1.selectbox("Component", [k for k, _ in comp_opts], format_func=dict(comp_opts).get) if comp_opts else None
        typ = c2.selectbox("Finding", sorted(DAMAGE_TYPES), format_func=lambda x: x.replace("_", " "))
        sev = c3.selectbox("Severity", SEVERITIES)
        notes = st.text_input("Notes (optional)", max_chars=300)
        if st.form_submit_button("Add observation", disabled=not comp_opts):
            try: manual.append(manual_finding(typ, loc or "", sev, notes)); st.rerun()
            except VehicleIQError as exc: st.error(exc.user_message)
    if manual:
        st.dataframe(manual, width="stretch", hide_index=True)
        if st.button("Clear my observations"): manual.clear(); st.rerun()
with tabs[2]:
    st.metric("Overall health", "N/A" if health.overall is None else f"{health.overall:.0f}/100", help=health.note)
    st.dataframe([{"Domain": d, "Score": "N/A" if v is None else v, "Signals": health.evidence_count[d]} for d, v in health.domains.items()], width="stretch", hide_index=True)
    st.caption(health.note + " Visual evidence cannot confirm mechanical failure; safety-critical items need professional inspection.")
    if st.button("Save to history", type="primary"):
        hist = state.ss("history", []); nid = (hist[-1]["id"] + 1) if hist else 1
        hist.append(history_entry(nid, a, manual, res["category"], health)); del hist[:-s.history_limit]
        st.success(f"Saved as inspection #{nid}. Find it under History.")
