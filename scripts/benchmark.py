"""Repeatable benchmark of the core operations. Writes docs/performance.md with MEASURED values and the environment they came from.
Usage: python scripts/benchmark.py"""
from __future__ import annotations

import os
import platform
import resource
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def timed(fn, n=5):
    xs = []
    for _ in range(n):
        t = time.perf_counter(); fn(); xs.append((time.perf_counter() - t) * 1000)
    return statistics.median(xs), min(xs), max(xs)


def main() -> None:
    rows: list[tuple[str, str, str]] = []
    cold = subprocess.run([sys.executable, "-X", "importtime", "-c", "import vehicleiq.domain.resolver, vehicleiq.services.pipeline"], capture_output=True, text=True, cwd=ROOT)
    t0 = time.perf_counter(); subprocess.run([sys.executable, "-c", "import vehicleiq.domain.resolver, vehicleiq.services.pipeline, vehicleiq.services.copilot"], cwd=ROOT, check=True)
    rows.append(("Cold interpreter + import core (process wall time)", f"{(time.perf_counter() - t0) * 1000:.0f} ms", "includes interpreter startup"))
    del cold
    from vehicleiq.domain.registry import load_registry
    from vehicleiq.domain.resolver import load_ontology, resolve_components
    m = timed(lambda: (load_ontology.cache_clear(), load_registry(), load_ontology()), 5)
    rows.append(("Load ontology (41 components) + registry (12 vehicles), uncached", f"{m[0]:.1f} ms median", f"min {m[1]:.1f} / max {m[2]:.1f}"))
    reg = load_registry(); ont = load_ontology()
    m = timed(lambda: [resolve_components(v, ont) for v in reg.values()], 20)
    rows.append(("Resolve components for all 12 vehicles", f"{m[0]:.2f} ms median", f"min {m[1]:.2f} / max {m[2]:.2f}"))
    from vehicleiq.config import DATA_DIR
    from vehicleiq.services.copilot import Context, answer
    from vehicleiq.services.rag import RagIndex
    t = time.perf_counter(); r = RagIndex(); n = r.ingest_dir(DATA_DIR / "docs"); rows.append(("Index knowledge base (hashing embedder)", f"{(time.perf_counter() - t) * 1000:.1f} ms", f"{n} chunks"))
    ids = [c.component_id for c in ont]
    m = timed(lambda: answer("motorcycle chain clicking noise accelerating", Context(), r, ids), 20)
    rows.append(("Copilot answer (retrieval + graph, no LLM)", f"{m[0]:.2f} ms median", f"min {m[1]:.2f} / max {m[2]:.2f}"))
    try:
        from vehicleiq.services import bodygen
        from vehicleiq.services.ar_scene import build_payload
        from vehicleiq.ui.viewer3d import build_figure
        bodygen._build.cache_clear()
        t = time.perf_counter(); payload = build_payload(); rows.append(("Generate all 14 vehicle meshes + AR payload (cold)", f"{(time.perf_counter() - t) * 1000:.0f} ms", f"{len(payload['models'])} models, cached afterwards"))
        for vid in ("generic_sedan", "generic_cruiser"):
            comps = tuple(resolve_components(reg[vid], ont))
            m = timed(lambda vid=vid, comps=comps: build_figure(reg[vid], comps), 5)
            rows.append((f"Build Plotly 3D figure from cached meshes ({vid}, {len(build_figure(reg[vid], comps).data)} traces)", f"{m[0]:.0f} ms median", f"min {m[1]:.0f} / max {m[2]:.0f}; cached reruns skip this via st.cache_data"))
        import io
        import random

        from PIL import Image

        from vehicleiq.config import Settings
        from vehicleiq.services.imaging import assess_quality, decode_image
        from vehicleiq.services.pipeline import analyze
        rnd = random.Random(0); img = Image.new("RGB", (1280, 960)); img.putdata([(rnd.randrange(256),) * 3 for _ in range(1280 * 960)])
        buf = io.BytesIO(); img.save(buf, "JPEG", quality=90); data = buf.getvalue(); s = Settings()
        m = timed(lambda: decode_image(data, s), 5); rows.append((f"Validate + decode image (1280x960 JPEG, {len(data) // 1024} KB)", f"{m[0]:.0f} ms median", f"min {m[1]:.0f} / max {m[2]:.0f}"))
        im = decode_image(data, s); m = timed(lambda: assess_quality(im), 5); rows.append(("Quality assessment (Pillow only)", f"{m[0]:.0f} ms median", f"min {m[1]:.0f} / max {m[2]:.0f}"))
        m = timed(lambda: analyze(im, None, None, "car"), 5); rows.append(("Full pipeline, no detector (generic mode)", f"{m[0]:.0f} ms median", f"min {m[1]:.0f} / max {m[2]:.0f}"))
    except Exception as exc:  # noqa: BLE001 - report what could not be measured
        rows.append(("Image/3D benchmarks", "NOT MEASURED", f"{type(exc).__name__}: {str(exc)[:80]}"))
    rows.append(("Peak RSS of this benchmark process", f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB", "ru_maxrss"))
    rows.append(("Detector inference latency / FPS", "NOT MEASURED", "no model weights bundled; use Research Lab → benchmark with your model"))
    rows.append(("Streamlit time-to-first-page / cache hit rate", "NOT MEASURED", "needs a browser session; not automated here"))
    env = f"Python {sys.version.split()[0]} · {platform.platform()} · {os.cpu_count()} logical CPUs · sandbox (shared, not a tuned benchmark host)"
    md = ["# Performance (measured)", "", f"Environment: {env}", "", "| Operation | Result | Notes |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in rows]
    md += ["", "Regenerate with `python scripts/benchmark.py`. Numbers vary by host; treat them as relative, not as guarantees."]
    out = ROOT / "docs" / "performance.md"; keep = ""
    if out.exists() and "## AR Studio" in out.read_text(encoding="utf-8"):
        keep = "\n" + out.read_text(encoding="utf-8")[out.read_text(encoding="utf-8").index("## AR Studio"):]    # AR numbers come from frontend_ar/e2e/perf.mjs
    out.write_text("\n".join(md) + "\n" + keep, encoding="utf-8"); print("\n".join(md))


if __name__ == "__main__":
    main()
