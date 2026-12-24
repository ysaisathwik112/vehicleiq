import platform
import sys

import streamlit as st

from vehicleiq import __version__
from vehicleiq.ui import state, theme

theme.header("Settings & Privacy")
s = state.settings()
st.subheader("Privacy")
st.markdown("- Images are decoded and analysed **in memory**; this app never writes them to disk.\n- Analysis starts only after you tick the consent box and press **Analyze**.\n"
            "- History lives in your browser session; export it to keep it.\n- No analytics, no third-party calls unless you configure an LLM endpoint.")
st.subheader("Configuration (read-only)")
st.dataframe([{"Setting": k, "Value": ("•••• set" if "key" in k and v else v) if v is not None else "—"} for k, v in
              {"max_upload_mb": s.max_upload_mb, "max_image_side": s.max_image_side, "detector_model": s.detector_model, "damage_model": s.damage_model,
               "detector_conf": s.detector_conf, "llm_endpoint": s.llm_base_url, "llm_api_key": s.llm_api_key, "history_limit": s.history_limit}.items()], width="stretch", hide_index=True)
st.caption("Set values with environment variables `VEHICLEIQ_<NAME>` or Streamlit secrets (see `.streamlit/secrets.toml.example`).")
st.subheader("Environment")
st.code(f"VehicleIQ {__version__}\nPython {sys.version.split()[0]} ({platform.platform()})\nStreamlit {st.__version__}")
