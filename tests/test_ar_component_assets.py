"""Guards the shipped (pre-built) AR component: all runtime files must exist, be non-trivial, and reference each other correctly."""
from pathlib import Path

import pytest

D = Path(__file__).resolve().parents[1] / "vehicleiq" / "ui" / "ar_component"
MEDIAPIPE = ["hands.js", "hands_solution_packed_assets_loader.js", "hands_solution_packed_assets.data", "hands_solution_simd_wasm_bin.js", "hands_solution_simd_wasm_bin.wasm",
             "hands_solution_wasm_bin.js", "hands_solution_wasm_bin.wasm", "hands.binarypb", "hand_landmark_lite.tflite", "hand_landmark_full.tflite"]


def test_component_entry_files():
    html = (D / "index.html").read_text(encoding="utf-8")
    assert '<script src="ar.js">' in html and 'id="stage"' in html and "cdn" not in html.lower() and "http://" not in html and "https://" not in html   # no remote assets
    assert (D / "ar.js").stat().st_size > 200_000


@pytest.mark.parametrize("name", MEDIAPIPE)
def test_mediapipe_runtime_is_bundled_offline(name):
    assert (D / "mediapipe" / name).stat().st_size > (50 if name.endswith(".binarypb") else 1000)   # the graph file is tiny by design


def test_bundle_has_no_remote_urls_except_license_comments():
    js = (D / "ar.js").read_text(encoding="utf-8", errors="ignore")
    assert "cdn.jsdelivr" not in js and "unpkg.com" not in js and "storage.googleapis" not in js


def test_declared_component_points_at_the_directory():
    pytest.importorskip("streamlit")
    from vehicleiq.ui import ar_component
    assert ar_component._DIR == D and D.is_dir()
