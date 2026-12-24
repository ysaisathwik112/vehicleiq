"""Centralised settings. Sources (later wins): defaults < environment variables < Streamlit secrets."""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
DATA_DIR = PACKAGE_DIR / "data"


@dataclass(frozen=True, slots=True)
class Settings:
    max_upload_mb: int = 8
    max_image_side: int = 1280
    max_image_pixels: int = 40_000_000
    detector_model: str | None = None        # path to YOLOv8-format ONNX file (optional)
    detector_labels: str | None = None       # JSON list of class names (default COCO-80)
    damage_model: str | None = None
    detector_conf: float = 0.35
    llm_base_url: str | None = None          # OpenAI-compatible endpoint (optional)
    llm_model: str | None = None
    llm_api_key: str | None = None
    llm_timeout_s: float = 20.0
    history_limit: int = 50
    log_level: str = "INFO"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


_FIELDS = {"max_upload_mb": int, "max_image_side": int, "max_image_pixels": int, "detector_model": str, "detector_labels": str,
           "damage_model": str, "detector_conf": float, "llm_base_url": str, "llm_model": str, "llm_api_key": str,
           "llm_timeout_s": float, "history_limit": int, "log_level": str}


def load_settings(env: Mapping[str, str] | None = None, secrets: Mapping[str, object] | None = None) -> Settings:
    """Parse settings. Keys are `VEHICLEIQ_<FIELD>` in env and `<field>` or `VEHICLEIQ_<FIELD>` in secrets. Invalid values raise ConfigError."""
    from .errors import ConfigError
    env = os.environ if env is None else env
    values: dict[str, object] = {}
    for name, typ in _FIELDS.items():
        raw = None
        for src in (env, secrets or {}):
            for key in (f"VEHICLEIQ_{name.upper()}", name):
                if key in src and str(src[key]).strip() != "":
                    raw = src[key]
        if raw is None:
            continue
        try:
            values[name] = typ(raw)
        except (TypeError, ValueError) as exc:
            raise ConfigError(f"Invalid value for {name}: expected {typ.__name__}") from exc
    s = Settings(**values)  # type: ignore[arg-type]
    if not (1 <= s.max_upload_mb <= 50) or not (0.0 < s.detector_conf < 1.0) or s.history_limit < 1:
        raise ConfigError("Settings out of range (max_upload_mb 1-50, detector_conf 0-1, history_limit >= 1).")
    return s
