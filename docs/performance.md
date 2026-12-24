# Performance (measured)

Environment: Python 3.14.4 · Linux-6.18.44-fc-v236-x86_64-with-glibc2.39 · 1 logical CPUs · sandbox (shared, not a tuned benchmark host)

| Operation | Result | Notes |
|---|---|---|
| Cold interpreter + import core (process wall time) | 87 ms | includes interpreter startup |
| Load ontology (41 components) + registry (12 vehicles), uncached | 0.4 ms median | min 0.4 / max 0.8 |
| Resolve components for all 12 vehicles | 0.42 ms median | min 0.39 / max 0.47 |
| Index knowledge base (hashing embedder) | 1.2 ms | 5 chunks |
| Copilot answer (retrieval + graph, no LLM) | 0.33 ms median | min 0.29 / max 0.50 |
| Generate all 14 vehicle meshes + AR payload (cold) | 78 ms | 14 models, cached afterwards |
| Build Plotly 3D figure from cached meshes (generic_sedan, 53 traces) | 53 ms median | min 36 / max 95; cached reruns skip this via st.cache_data |
| Build Plotly 3D figure from cached meshes (generic_cruiser, 36 traces) | 26 ms median | min 21 / max 49; cached reruns skip this via st.cache_data |
| Validate + decode image (1280x960 JPEG, 948 KB) | 10 ms median | min 10 / max 13 |
| Quality assessment (Pillow only) | 15 ms median | min 14 / max 16 |
| Full pipeline, no detector (generic mode) | 14 ms median | min 14 / max 15 |
| Peak RSS of this benchmark process | 172 MB | ru_maxrss |
| Detector inference latency / FPS | NOT MEASURED | no model weights bundled; use Research Lab → benchmark with your model |
| Streamlit time-to-first-page / cache hit rate | NOT MEASURED | needs a browser session; not automated here |

Regenerate with `python scripts/benchmark.py`. Numbers vary by host; treat them as relative, not as guarantees.

## AR Studio (measured with `frontend_ar/e2e/perf.mjs`, headless Chromium, software WebGL)
| Operation | Result | Notes |
|---|---|---|
| `ar.js` bundle (three.js + app, minified) | 488 KB | |
| Bundled MediaPipe runtime (WASM + 2 models) | 23.3 MB | loaded only when the camera starts |
| Scene payload, all 14 models | ≈700 KB JSON (≈50 KB/model) | quantised int16/uint16 meshes, base64 |
| Generate all 14 meshes + payload (Python, cold) | ≈125 ms / ≈80 ms | cached afterwards (`lru_cache`) |
| Build a 60k-particle model in the browser | ≈170–200 ms | one-off per model |
| Switch to an already-built model | ≈0.7 ms | |
| Render fps, 60k particles | ≈30 fps | **software GL; not representative of a GPU** |
| Adaptive LOD | 90k → ≈28k particles in 14 s on a slow renderer | fps < 24 sheds 25 %, fps > 50 restores 20 % |
| Hand tracking per frame | ≈1.7–2.8 s | **software GL; not representative** |
| Real-GPU / mobile fps and latency | NOT MEASURED | needs target hardware |
