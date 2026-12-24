"""Report whether this interpreter can run VehicleIQ. Usage: python scripts/verify_environment.py
Distinguishes ABI failures (SystemError on import of a native wheel built for a different interpreter build) from plain missing packages."""
from __future__ import annotations

import importlib
import platform
import sys
from importlib import metadata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # make `vehicleiq` importable when run as scripts/verify_environment.py

CORE = [("vehicleiq.domain.resolver", "core (stdlib only)"), ("vehicleiq.services.pipeline", "pipeline")]
FULL = [("PIL.Image", "Pillow"), ("numpy", "numpy (via Streamlit)"), ("pandas", "pandas (via Streamlit)"), ("pyarrow", "pyarrow (via Streamlit)"),
        ("plotly.graph_objects", "plotly"), ("reportlab.platypus", "reportlab"), ("streamlit", "streamlit")]
OPTIONAL = [("onnxruntime", "onnxruntime (optional detector)")]


def check(mod: str) -> tuple[str, str]:
    try:
        m = importlib.import_module(mod)
        top = mod.split(".")[0]
        dist = {"PIL": "pillow"}.get(top, top)
        try:
            ver = metadata.version(dist)       # distribution version, not a sub-module's own __version__
        except metadata.PackageNotFoundError:
            ver = getattr(m, "__version__", "")
        return "OK", ver
    except ModuleNotFoundError as e:
        return "MISSING", str(e)[:90]
    except Exception as e:  # noqa: BLE001 - classify any import-time failure (e.g. SystemError ABI mismatch)
        return "BROKEN", f"{type(e).__name__}: {str(e)[:90]}"


def main() -> int:
    print(f"Python {sys.version.split()[0]} ({platform.python_implementation()}) {platform.platform()}")
    release = sys.version_info.releaselevel
    if release != "final":
        print(f"NOTE: pre-release interpreter ({release}); native wheels built for other builds may fail to import.")
    bad = 0
    for title, group, required in (("Core", CORE, True), ("Application stack", FULL, True), ("Optional", OPTIONAL, False)):
        print(f"\n[{title}]")
        for mod, label in group:
            status, detail = check(mod)
            print(f"  {status:8} {label:34} {detail}")
            bad += required and status != "OK"
    print("\nRESULT:", "all required imports OK" if not bad else f"{bad} required import(s) failed")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
