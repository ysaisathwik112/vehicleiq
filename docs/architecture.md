# Architecture
```
app.py (st.set_page_config + st.navigation)
 └─ views/*.py            thin pages: layout, widgets, calling services; no business rules
     └─ vehicleiq/ui/        state.py (cached shared resources, session helpers) · theme.py · viewer3d.py (Plotly Mesh3d)
         └─ vehicleiq/services/   pure logic: pipeline, inspection, identify, health, damage, copilot, rag, graph, obd, maintenance, compare, twin, tracking, metrics, report, imaging, mesh, parts, llm
             └─ vehicleiq/domain/ Vehicle · ComponentDef · ComponentState · capability resolver · registry   (stdlib only)
 vehicleiq/vision/             optional ONNX (YOLOv8-format) detector + COCO labels
 vehicleiq/data/               ontology/components.json · graph/graph.json · vehicle_registry/*.json · docs/*.md
```
**Dependency rule:** arrows only point downward; `domain` and most `services` import nothing third-party, so they test fast and run on any interpreter.

## Vehicle designs
`data/styles.json` (design parameters per type) → `services/bodygen.py` (lofted meshes, only for the parts the capability resolver allows) → `ui/viewer3d.py` (Plotly) and `services/ar_scene.py` (quantised payload for the AR stage). A vehicle selects its design with the optional `style` field (falls back to `body_type`, then `generic_<category>`).

## Key decisions
* **Capability-driven components** — vehicles declare tri-state capabilities (true / false / unknown); components declare requirements. Missing information resolves to `unknown`, never to an assumption. New vehicles are JSON, not code.
* **No fake models** — with no detector configured the app says so and runs Generic Vehicle Mode from a *user-chosen* category. Findings entered by the user are tagged `source: user`.
* **Evidence-only scoring** — health domains with no evidence are N/A; damage penalties are a documented heuristic.
* **Caching policy** — `st.cache_resource` only for non-user data (ontology, registry, public docs index, loaded model). `st.cache_data` (bounded) for 3D figures keyed by vehicle/view parameters. User uploads, analyses and history live only in `st.session_state`.
* **3D** — Plotly `Mesh3d` WebGL generated from the resolved components; selection is via a selector (Plotly does not support click-picking on 3D meshes).
* **Persistence** — none server-side. History is session-scoped with JSON export/import (validated), because Streamlit Cloud/HF disk is ephemeral.
* **Scaling** — one Streamlit process per app instance; sessions are isolated, shared caches hold only public data. For heavy models or many users, move inference to a separate service and keep this app as a client.

## Extension points
Add vehicles (`data/vehicle_registry`), components (`data/ontology`), knowledge (`data/graph`, `data/docs`), a detector (`VEHICLEIQ_DETECTOR_MODEL`), an LLM (`VEHICLEIQ_LLM_*`), new pages (`views/` + `app.py`).
