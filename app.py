"""VehicleIQ entry point:  streamlit run app.py   (Streamlit Community Cloud / Hugging Face Spaces: app.py)"""
import streamlit as st

st.set_page_config(page_title="VehicleIQ — Vehicle Intelligence", page_icon=":material/directions_car:", layout="wide", initial_sidebar_state="expanded")

from vehicleiq import __version__  # noqa: E402  (page config must be the first Streamlit call)
from vehicleiq.ui import theme  # noqa: E402

theme.inject()
pages = {
    "Platform": [
        st.Page("views/ar_studio.py", title="AR Studio", icon=":material/back_hand:", default=True),
        st.Page("views/dashboard.py", title="Dashboard", icon=":material/dashboard:"),
        st.Page("views/inspect.py", title="Inspect", icon=":material/photo_camera:"),
        st.Page("views/garage.py", title="3D Garage", icon=":material/view_in_ar:"),
    ],
    "Intelligence": [
        st.Page("views/diagnostics.py", title="Diagnostics", icon=":material/car_repair:"),
        st.Page("views/health.py", title="Vehicle Health", icon=":material/monitor_heart:"),
        st.Page("views/copilot.py", title="AI Copilot", icon=":material/chat:"),
    ],
    "Workspace": [
        st.Page("views/history.py", title="History", icon=":material/history:"),
        st.Page("views/research.py", title="Research Lab", icon=":material/science:"),
        st.Page("views/settings.py", title="Settings & Privacy", icon=":material/shield:"),
    ],
}
with st.sidebar:
    st.markdown("### VehicleIQ")
    st.caption(f"Vehicle Intelligence Platform · v{__version__}")
st.navigation(pages).run()
