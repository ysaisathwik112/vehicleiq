# Python 3.15 compatibility report

**Status: NOT fully verified.** The application targets Python 3.15 but could only be verified on **3.14.4** (full stack) and on **3.15.0a8** (pure-Python core only). Nothing here claims 3.15.0 final compatibility.

## What was established
| Question | Finding | How |
|---|---|---|
| Is 3.15.0 final released? | Schedule (PEP 790) lists 3.15.0 final for 2026-10-01; a 3.15.0rc2 announcement (Sept 2026) was found. I could **not** confirm the final release from this environment. | web search of peps.python.org / blog.python.org |
| Newest 3.15 interpreter obtainable in the test sandbox | **3.15.0a8** (alpha, built 2026-04-14) via `uv python install 3.15` | `python3.15 -VV` |
| Do dependencies publish 3.15 wheels? | numpy, pandas, pyarrow, Pillow, plotly, reportlab, streamlit, pytest, ruff, opencv resolved; **onnxruntime did not** (no cp315 wheel) | `uv pip install --only-binary=:all:` per package |
| Do those wheels *work* on 3.15.0a8? | **No** for numpy, pandas, pyarrow, Pillow, reportlab: `SystemError: module … uses unknown slot ID 85` (wheels target a later 3.15 build than alpha 8). plotly and streamlit import. | `scripts/verify_environment.py` (below) |
| Other 3.15 breakage seen | `anyio` (Streamlit dependency) uses the new `sentinel` builtin (PEP 814), absent in 3.15.0a8 → its pytest plugin fails; disabled with `-p no:anyio` for the alpha run only | pytest on 3.15.0a8 |

Conclusion: the failures are **alpha-ABI mismatches**, which usually disappear on 3.15 final/RC, but that is an inference — **re-run `python scripts/verify_environment.py` and the full test suite on 3.15.0 final before relying on it.**

## Design response
* `vehicleiq/` core (domain, resolver, identification, health, OBD, maintenance, RAG, copilot, tracking, damage, metrics) is **standard-library only**.
* Pillow/numpy/onnxruntime are isolated to `services/imaging.py`, `services/pipeline.py`, `vision/` and the UI; reportlab is imported lazily.
* The suite skips (with the exact reason) modules whose native dependencies cannot import, instead of failing or silently passing.

## Evidence: `python scripts/verify_environment.py`
### Python 3.14.4 (full validation interpreter)
```
Python 3.14.4 (CPython) Linux-6.18.44-fc-v139-x86_64-with-glibc2.39

[Core]
  OK       core (stdlib only)                 
  OK       pipeline                           

[Application stack]
  OK       Pillow                             12.3.0
  OK       numpy (via Streamlit)              2.5.4
  OK       pandas (via Streamlit)             3.0.6
  OK       pyarrow (via Streamlit)            26.0.0
  OK       plotly                             7.1.0
  OK       reportlab                          5.0.1
  OK       streamlit                          1.66.0

[Optional]
  OK       onnxruntime (optional detector)    1.31.0

RESULT: all required imports OK
```
### Python 3.15.0a8 (alpha)
```
Python 3.15.0a8 (CPython) Linux-6.18.44-fc-v139-x86_64-with-glibc2.39
NOTE: pre-release interpreter (alpha); native wheels built for other builds may fail to import.

[Core]
  OK       core (stdlib only)                 
  BROKEN   pipeline                           SystemError: module PIL._imaging uses unknown slot ID 85

[Application stack]
  BROKEN   Pillow                             SystemError: module PIL._imaging uses unknown slot ID 85
```

## Test results by interpreter
| Interpreter | Command | Result |
|---|---|---|
| 3.14.4 | `python -m pytest -q` | 93 passed |
| 3.15.0a8 | `python -m pytest -q -p no:anyio` | 57 passed, 4 modules skipped (Pillow/reportlab/numpy/pandas ABI) |

## Deployment platforms and Python 3.15
* **Streamlit Community Cloud:** the Python version is chosen in *Advanced settings* when deploying. Community reports indicate it has moved to 3.14 by default and that `runtime.txt` is not honoured, so none is shipped. **Whether 3.15 is offered is unverified.**
* **Hugging Face Spaces (Streamlit SDK):** the Space README front-matter supports `python_version` and `sdk_version`. This project sets `python_version: "3.14"` (the tested runtime). **Whether 3.15 is accepted is unverified.**
* Moving to 3.15: change `.python-version`, the README front-matter `python_version`, the CI matrix, and the VS Code `py -3.14` command to 3.15 — only after the checks above pass.

## Update: AR Studio and per-type body generation on Python 3.15.0a8
The new Python modules (`mesh.py`, `bodygen.py`, `ar_scene.py`, `parts.py`) are **stdlib-only**. On 3.15.0a8 with a minimal venv (pytest + Pillow + ReportLab) the full suite gave **119 passed, 7 skipped** — including every geometry/design/AR-payload test. Skips state their reasons (Pillow/ReportLab ABI `SystemError`; streamlit, numpy, plotly not installed in that venv). On 3.14.4 with the full stack: **160 passed**. The browser code (three.js, MediaPipe) is independent of the Python version.
