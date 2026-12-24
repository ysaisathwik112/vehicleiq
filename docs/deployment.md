# Deployment
Entry point for every target: **`app.py`**. Dependencies: **`requirements.txt`** (the optional `requirements-vision.txt` is only for a local ONNX detector).

## Streamlit Community Cloud
1. Push the project root to a GitHub repository (branch `main`). Do **not** commit `.streamlit/secrets.toml`, `.env` or `*.onnx` (all git-ignored).
2. share.streamlit.io → **Create app** → pick the repo, branch `main`, main file path `app.py`.
3. **Advanced settings** → choose the Python version (tested: 3.14; see `compatibility.md` for 3.15) and paste optional secrets (see `.streamlit/secrets.toml.example`). The app runs with no secrets.
4. Deploy. First build installs `requirements.txt`.
Limits: community-tier memory/CPU are modest — keep detector models small; disk is ephemeral; apps sleep when idle.

## Hugging Face Spaces (Streamlit SDK)
1. Create a Space → SDK **Streamlit**. 2. Upload/push all files (the README front-matter already declares `sdk: streamlit`, `sdk_version`, `python_version`, `app_file: app.py`). 3. Space → Settings → **Variables and secrets**: add `VEHICLEIQ_*` values as secrets if needed.
4. To use a detector, upload a small `.onnx` to the Space repo (or download it at build time) and set `VEHICLEIQ_DETECTOR_MODEL`; install `requirements-vision.txt` by appending its lines to `requirements.txt` in the Space.
Limits: free CPU hardware, ephemeral disk; avoid downloading large models on every start.

## Docker (self-hosting)
`docker build -t vehicleiq . && docker run -p 8501:8501 vehicleiq` — **not verified in this build environment** (no Docker available).
