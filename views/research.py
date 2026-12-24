import json
import statistics
import time

import streamlit as st

from vehicleiq.domain.models import Applicability
from vehicleiq.domain.resolver import resolve_components
from vehicleiq.errors import VehicleIQError
from vehicleiq.services.imaging import decode_image
from vehicleiq.services.metrics import evaluate
from vehicleiq.ui import state, theme

theme.header("Research Lab", "Measure models on your own data. Every number shown here is computed from your inputs — none are pre-filled.")
s = state.settings(); det, err = state.detector()
t1, t2, t3 = st.tabs(["Model status & benchmark", "Evaluate predictions", "Capability matrix"])
with t1:
    st.dataframe([{"Role": "Vehicle detector", "Configured": bool(s.detector_model), "Loaded": det is not None, "Detail": det.name if det else (err or "—")},
                  {"Role": "Damage model", "Configured": bool(s.damage_model), "Loaded": state.detector("damage")[0] is not None, "Detail": "—"}], width="stretch", hide_index=True)
    files = st.file_uploader("Benchmark images (up to 10)", type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True, key="r_bench")
    if st.button("Run benchmark", disabled=not (files and det)):
        try:
            imgs = [decode_image(f.getvalue(), s) for f in files[:10]]; det.detect(imgs[0]); lat = []
            for im in imgs:
                t = time.perf_counter(); det.detect(im); lat.append((time.perf_counter() - t) * 1000)
            q = sorted(lat); p95 = q[min(len(q) - 1, int(0.95 * len(q)))]
            mean = statistics.fmean(lat)
            st.dataframe([{"images": len(imgs), "mean ms": round(mean, 2), "p50 ms": round(statistics.median(lat), 2), "p95 ms": round(p95, 2), "FPS": round(1000 / mean, 2)}], hide_index=True)
            st.caption("Latency measured on this server, single-threaded, after one warm-up call. GPU/memory metrics are not collected.")
        except VehicleIQError as exc: st.error(exc.user_message)
    if det is None: st.info("Configure a detector model (Settings) to enable benchmarking.")
with t2:
    st.caption("Provide predictions and ground truth as JSON. Boxes are [x1,y1,x2,y2]. The example is synthetic and only demonstrates the format.")
    ex_p = '[[["car", 0.9, [0,0,10,10]]], [["car", 0.8, [0,0,10,10]], ["car", 0.7, [50,50,60,60]]]]'; ex_g = '[[["car", [0,0,10,10]]], [["car", [0,0,10,10]], ["bike", [20,20,30,30]]]]'
    p = st.text_area("Predictions: per image [label, confidence, box]", ex_p); g = st.text_area("Ground truth: per image [label, box]", ex_g); thr = st.slider("IoU threshold", 0.1, 0.95, 0.5, 0.05)
    if st.button("Evaluate"):
        try:
            r = evaluate([[(lab, float(c), tuple(b)) for lab, c, b in im] for im in json.loads(p)], [[(lab, tuple(b)) for lab, b in im] for im in json.loads(g)], thr)
            st.dataframe([{k: v for k, v in r.items() if k != "per_class_ap"}], hide_index=True); st.json(r["per_class_ap"])
        except (ValueError, TypeError, json.JSONDecodeError): st.error("Inputs must be valid JSON in the documented shape, with the same number of images in both lists.")
with t3:
    reg = state.registry(); rows = []
    for vid, v in sorted(reg.items()):
        c = [x.status for x in resolve_components(v)]; rows.append({"Vehicle": vid, "Category": v.category.value, **{a.value: c.count(a) for a in Applicability}})
    st.dataframe(rows, width="stretch", hide_index=True)
    st.caption("Generated live from the capability resolver. 'unknown' means the vehicle metadata does not say whether the capability exists.")
