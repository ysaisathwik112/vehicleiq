"""Streamlit custom component wrapper for the browser AR Studio (webcam + MediaPipe Hands + Three.js).
All camera frames are processed inside the user's browser; nothing is uploaded."""
from __future__ import annotations

from pathlib import Path

import streamlit.components.v1 as components

_DIR = Path(__file__).resolve().parent / "ar_component"
_component = components.declare_component("vehicleiq_ar_studio", path=str(_DIR))


def ar_stage(payload: dict, key: str = "ar_stage", token: int = 0):
    """Render the AR stage. Returns the latest {model, selected, ...} event from the browser (or None).
    `token` changes force the stage to switch to payload['initial'] (e.g. when chosen in Streamlit)."""
    return _component(payload={**payload, "select_initial_token": token}, key=key, default=None)
