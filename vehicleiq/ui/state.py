"""Streamlit state + cached shared resources. Only NON-user data is cached across sessions (ontology, registry, public docs, models)."""
from __future__ import annotations

import logging
import os

import streamlit as st

from ..config import DATA_DIR, Settings, load_settings
from ..domain.registry import load_registry
from ..domain.resolver import load_ontology
from ..logging_config import configure_logging
from ..services.llm import LLMProvider, OpenAICompatibleProvider
from ..services.rag import RagIndex

log = logging.getLogger("vehicleiq.ui")


def _secrets() -> dict:
    try:
        return {k: v for k, v in st.secrets.items() if not isinstance(v, dict)}
    except Exception:  # noqa: BLE001 - no secrets file is a normal condition
        return {}


@st.cache_resource(show_spinner=False)
def settings() -> Settings:
    s = load_settings(os.environ, _secrets()); configure_logging(s.log_level); return s


@st.cache_resource(show_spinner=False)
def registry():
    return load_registry()


@st.cache_resource(show_spinner=False)
def ontology():
    return load_ontology()


@st.cache_resource(show_spinner="Indexing knowledge base…")
def rag() -> RagIndex:
    r = RagIndex(); n = r.ingest_dir(DATA_DIR / "docs"); log.info("RAG indexed %d chunks", n); return r


@st.cache_resource(show_spinner=False)
def llm() -> LLMProvider | None:
    s = settings()
    return OpenAICompatibleProvider(s.llm_base_url, s.llm_model, s.llm_api_key, s.llm_timeout_s) if s.llm_base_url and s.llm_model else None


@st.cache_resource(show_spinner="Loading detector…")
def _load(path: str, labels: str | None, conf: float):
    from ..vision.onnx_yolo import OnnxYoloDetector, load_labels
    return OnnxYoloDetector(path, load_labels(labels), conf)


def detector(kind: str = "detector"):
    """Returns (model | None, error_message | None). A missing model is a normal, reported state — never a fake detector."""
    s = settings(); path = s.detector_model if kind == "detector" else s.damage_model
    if not path:
        return None, None
    try:
        return _load(path, s.detector_labels if kind == "detector" else None, s.detector_conf), None
    except Exception as exc:  # noqa: BLE001 - surfaced to the user as a message
        log.warning("%s unavailable: %s", kind, exc)
        return None, getattr(exc, "user_message", "The model could not be loaded.")


def ss(key: str, default):
    if key not in st.session_state:
        st.session_state[key] = default
    return st.session_state[key]
