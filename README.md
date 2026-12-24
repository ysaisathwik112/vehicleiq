---
title: VehicleIQ Vehicle Intelligence
emoji: 🚗
colorFrom: blue
colorTo: gray
sdk: streamlit
sdk_version: 1.66.0
python_version: "3.14"
app_file: app.py
pinned: false
---

# VehicleIQ — Vehicle Intelligence & AR Inspection Platform

Capability-driven vehicle inspection for **cars, motorcycles, scooters, EVs, hybrids and unknown vehicles**. New vehicles are added as JSON metadata, not code. Every result carries its source and confidence; missing models and missing evidence are reported — never faked.

> **Python status:** targets 3.15; **verified on 3.14.4** (full stack) and **3.15.0a8** (pure-Python core only — numpy/Pillow/pandas wheels do not import on that alpha). 3.15.0 final is **unverified**. Evidence and migration steps: [`docs/compatibility.md`](docs/compatibility.md).

> **Renamed:** this project was previously called "UNIVEX". The Python package is now `vehicleiq`, environment variables use the `VEHICLEIQ_` prefix (was `UNIVEX_`), and the Streamlit component is `vehicleiq_ar_studio`. Check trademark/domain availability of the name before commercial use; only PyPI availability of `vehicleiq` was checked.

## Features
| Page | What it does |
|---|---|
| **AR Studio** | Webcam + in-browser hand tracking: fist assembles, open hand explodes a particle/wireframe model with leader-line labels, twist rotates, two hands zoom, peace = next model, point/pinch inspects a part. All 12 vehicle archetypes + Unknown Car/Bike, each with its **own body design** (hatchback, sedan, SUV, sports, EV, pickup, commuter, sport bike, cruiser, scooter, adventure, electric). See [`docs/ar-studio.md`](docs/ar-studio.md) |
| Dashboard | Status cards from your real session, vehicle-to-vehicle comparison (only fields both vehicles have) |
| Inspect | Upload/camera → safe decode → quality gate (blur/light/contrast) → optional ONNX detection → Generic Vehicle Mode → component resolution → optional damage model → your own observations → health → save |
| 3D Garage | WebGL 3D model per vehicle (rotate/zoom/pan), exploded view with dynamic layers, X-ray, wireframe, system isolation, component panel |
| Diagnostics | OBD-II PID and trouble-code decoding (paste raw responses), maintenance status from *your* intervals |
| Vehicle Health | Score from supplied evidence only; N/A when none |
| AI Copilot | OBSERVED / INFERRED / UNKNOWN answers grounded in a knowledge graph and retrieved documents; "Insufficient evidence." when unsupported; optional LLM rephrase |
| History | Session history with PDF report, JSON export/import |
| Research Lab | Model status, latency benchmark, precision/recall/F1/mAP evaluation from your data, live capability matrix |

![AR Studio](docs/screenshots/ar_exploded.jpg)

![Every vehicle type has its own body](docs/screenshots/ar_cars_by_type.jpg)

**Not included (needs your data/hardware):** detector/damage model weights, make/model classifier, world-tracked (ARCore/ARKit) AR, live OBD adapter transport. See *Known limitations*.

## Tech stack
Python · Streamlit · Plotly (3D) · Pillow · ReportLab · optional onnxruntime/numpy · pytest · Ruff.
AR Studio (browser): three.js · MediaPipe Hands (bundled offline) · Node only if you rebuild `frontend_ar/`.

## Project structure
```
app.py                 entry point (navigation)
views/                 one file per page
frontend_ar/           AR Studio sources (gestures, layout, three.js scene), Node tests, browser E2E
vehicleiq/ui/ar_component/ built AR bundle + offline MediaPipe runtime (committed; no Node needed to run)
vehicleiq/
  domain/              schema, capability resolver, registry (stdlib only)
  services/            pipeline, health, copilot, RAG, OBD, damage, tracking, metrics, report, mesh/parts …
  vision/              optional ONNX detector
  ui/                  state/caching, theme, 3D viewer
  data/                ontology, knowledge graph, vehicle registry, docs
tests/  scripts/  docs/  .streamlit/  .vscode/  .github/
```

## System requirements
Python 3.14 (tested), Windows/macOS/Linux, ~300 MB for dependencies, no GPU needed. A modern browser with WebGL2 (Chrome, Edge, Firefox, Safari) for AR Studio.

## Vehicle designs (data-driven)
Each type's body comes from `vehicleiq/data/styles.json`. A registry vehicle picks one with `"style": "suv"` (or falls back to `body_type`); unknown vehicles get a neutral design. Preview all designs with `python scripts/preview_bodies.py side|top`; measured sizes are in `docs/generalization.md` (`python scripts/generalization_report.py`).

## Quick start — execution steps

### Windows (PowerShell + Visual Studio Code)
```powershell
# 1. Extract vehicleiq.zip, then open a PowerShell terminal in the extracted folder
cd path\to\vehicleiq
code .                                           # opens VS Code in the project folder

# 2. Check Python (3.14 is the tested version; run `py -0` to list what you have)
py -3.14 --version

# 3. Create and activate a virtual environment
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1                    # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned, reopen the terminal

# 4. Install dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt    # runtime + tests + optional detector deps
#    runtime only (smaller):  python -m pip install -r requirements.txt

# 5. Verify the environment (every required import should say OK)
python scripts/verify_environment.py

# 6. Run the app  ->  opens http://localhost:8501
python -m streamlit run app.py

# 7. (optional) run the tests and lint
python -m pytest -q
ruff check .
```

### macOS / Linux
```bash
cd vehicleiq
python3.14 -m venv .venv && source .venv/bin/activate
python -m pip install --upgrade pip && python -m pip install -r requirements-dev.txt
python scripts/verify_environment.py
python -m streamlit run app.py
```

### Using the app
1. The app opens on **AR Studio**. Choose a vehicle under *Start with* (6 cars, 6 bikes, plus Unknown Car/Bike).
2. Click **Allow** when the browser asks for the camera (camera access needs `localhost` or HTTPS). Hold a hand up: **fist** = assemble, **open hand** = explode, **twist/raise** = rotate, **two hands** = zoom, **peace sign** = next model.
3. No camera? Drag to rotate, scroll to zoom, use the *Exploded view* slider, click a part for its details.
4. **Inspect** analyses an uploaded photo, **3D Garage** is the camera-free 3D viewer, **Diagnostics** decodes OBD-II codes, **AI Copilot** answers questions with sources, **History** exports PDF reports.
5. In VS Code press **F5** ("VehicleIQ (Streamlit)") to debug; choose the `.venv` interpreter via *Python: Select Interpreter*.

### Optional steps
```powershell
# Enable real vehicle detection (needs a YOLOv8-format ONNX file; none is bundled)
python -m pip install -r requirements-vision.txt
$env:VEHICLEIQ_DETECTOR_MODEL = "C:\models\detector.onnx"     # macOS/Linux: export VEHICLEIQ_DETECTOR_MODEL=/models/detector.onnx
python -m streamlit run app.py

# Run on another port / from any folder
python scripts/run_local.py --port 8600

# Rebuild the AR front-end after editing frontend_ar/src (needs Node 20+; end users never need this)
cd frontend_ar; npm install; npm test; npm run build; cd ..

# Regenerate design previews and reports
python scripts/preview_bodies.py side        # docs/screenshots/body_designs_side.jpg
python scripts/generalization_report.py      # docs/generalization.md
python scripts/benchmark.py                  # docs/performance.md
```
Port already in use? Add `--server.port 8600`. More fixes: [`docs/troubleshooting.md`](docs/troubleshooting.md).
When Python 3.15 final is verified, replace `3.14` with `3.15` above and in `.python-version`, the front-matter, and the CI matrix.

## Configuration
Everything is optional. Use environment variables (`VEHICLEIQ_<NAME>`, see `.env.example`) or Streamlit secrets (`.streamlit/secrets.toml.example`).
| Setting | Purpose |
|---|---|
| `detector_model` / `detector_labels` / `detector_conf` | YOLOv8-format ONNX detector (needs `requirements-vision.txt`); export with `yolo export model=yolov8n.pt format=onnx` |
| `damage_model` | ONNX model whose class names are damage types (`scratch`, `dent`, …) |
| `llm_base_url` / `llm_model` / `llm_api_key` | OpenAI-compatible endpoint for optional answer rephrasing (never needed) |
| `max_upload_mb`, `history_limit`, `log_level` | limits and logging |

## Deployment
See [`docs/deployment.md`](docs/deployment.md). Short version — **entry point `app.py`**, dependencies `requirements.txt`:
* **Streamlit Community Cloud:** push to GitHub → *Create app* → repo/branch/`app.py` → Advanced settings: Python version + optional secrets.
* **Hugging Face Spaces:** new Space, SDK *Streamlit*, push the repo (front-matter above configures it); add secrets in Space settings.
**No deployment was performed or verified for this build.**

## Security
Uploads validated by size, real format (Pillow), dimension and decompression-bomb limits; no pickle/eval; secrets only from env/secrets; users never see tracebacks (`showErrorDetails=false`); shared caches hold only public data; PDF text is XML-escaped; LLM URLs must be http(s). Limits: Streamlit has no built-in authentication — put the app behind your platform's access control if the data is sensitive. Dependencies were not scanned with a vulnerability tool in this build.

## Performance
Measured numbers (and what was **not** measured) are in [`docs/performance.md`](docs/performance.md); regenerate with `python scripts/benchmark.py`. Techniques: shared resources cached once, bounded figure cache, lazy imports (ReportLab, ONNX), inference only on button press, detect-every-N tracking scheduler.

## Testing
`python -m pytest -q` and `cd frontend_ar && npm test` (18 gesture/layout tests) — domain, services, imaging, pipeline, 3D mesh, ONNX end-to-end (synthetic model through real onnxruntime), and Streamlit `AppTest` UI workflows. Tests needing native packages skip with an explicit reason if those packages cannot import.

## Known limitations
* Python 3.15.0 final unverified; platform support for 3.15 unverified.
* No detector/damage/make-model weights bundled — Inspect works in Generic Vehicle Mode with a user-chosen category until you add a model.
* Visual analysis is advisory; it cannot confirm mechanical failure. Safety-critical parts always show "Professional inspection recommended."
* Damage penalties (5/15/30) are a documented heuristic, not a validated metric.
* 3D geometry is schematic; selection uses a selector (no click-picking). No interior modelling.
* History is session-scoped (export to keep). No authentication. Docker image and cloud deployments not built/verified here.
* ELM327 hardware transport is not implemented (paste-based OBD decoding is). AR Studio's hand/gesture tracking is browser-side 2D hand tracking, **not** world-anchored ARCore/ARKit tracking; it was not benchmarked on real GPUs/phones (see `docs/ar-studio.md`).

## Future extension points
Detector/damage model training pipeline, fine-grained make/model classifier, persistent storage backend, auth, Qdrant/semantic embeddings, multi-camera and AR clients.

## License
No license selected — add one before publishing.
