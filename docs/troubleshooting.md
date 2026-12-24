# Troubleshooting
| Symptom | Cause / fix |
|---|---|
| `ModuleNotFoundError: vehicleiq` when running a script | Run from the project root, or use `python scripts/run_local.py`. |
| `SystemError: … uses unknown slot ID` on import | A native wheel built for a different interpreter build (seen on 3.15 alphas). Use a stable interpreter (3.14) or a 3.15 release candidate/final, then `pip install --force-reinstall -r requirements.txt`. |
| PowerShell: *running scripts is disabled* | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, reopen the terminal, activate again. |
| `py -3.14` not found | Install Python 3.14 from python.org with the *py launcher*, or use the interpreter you have: `py -0` lists installed versions. |
| Inspect says "No vehicle detector is configured" | Expected without a model. Choose a category manually, or set `VEHICLEIQ_DETECTOR_MODEL` and `pip install -r requirements-vision.txt`. |
| "Detector needs the optional packages…" | Install `requirements-vision.txt` (needs a Python version with onnxruntime wheels). |
| Upload rejected | JPEG/PNG/WebP only, ≤ `VEHICLEIQ_MAX_UPLOAD_MB` (default 8 MB). Streamlit's own cap is in `.streamlit/config.toml`. |
| Cloud build fails resolving packages | Check the selected Python version in Advanced settings against `docs/compatibility.md`. |
| History vanished | History is per browser session; use **History → Download** to keep it. |
