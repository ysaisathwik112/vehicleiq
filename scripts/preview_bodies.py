"""Dev tool: render orthographic side/top views of every vehicle type to docs/screenshots/body_designs.png (Pillow only).
Usage: python scripts/preview_bodies.py [view=side|top|front]"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image, ImageDraw  # noqa: E402

from vehicleiq.domain.models import Applicability as A  # noqa: E402
from vehicleiq.domain.registry import load_registry  # noqa: E402
from vehicleiq.domain.resolver import generic_vehicle, resolve_components  # noqa: E402
from vehicleiq.services.bodygen import build_parts  # noqa: E402


def shade(hexc: str, k: float) -> tuple[int, int, int]:
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5)); k = max(0.25, min(1.25, k)); return int(min(255, r * k)), int(min(255, g * k)), int(min(255, b * k))


def render(parts, size=(520, 300), view="side", scale=None):
    # side: look along -z (x right, y up); top: look down -y (x right, z up); front: look along -x
    ax = {"side": (0, 1, 2), "top": (0, 2, 1), "front": (2, 1, 0)}[view]
    tris = []
    for p in parts:
        for a, b, c in p.faces:
            va, vb, vc = p.verts[a], p.verts[b], p.verts[c]
            u = (vb[0] - va[0], vb[1] - va[1], vb[2] - va[2]); w = (vc[0] - va[0], vc[1] - va[1], vc[2] - va[2])
            n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]); ln = math.sqrt(sum(t * t for t in n)) or 1
            nn = tuple(t / ln for t in n); depth = (va[ax[2]] + vb[ax[2]] + vc[ax[2]]) / 3
            if view == "top": depth = -depth
            light = 0.55 + 0.45 * abs(nn[ax[2]]) * 0.6 + 0.3 * nn[ax[1]]
            tris.append((depth, [(v[ax[0]], v[ax[1]]) for v in (va, vb, vc)], shade(p.color, light)))
    xs = [q[0] for t in tris for q in t[1]]; ys = [q[1] for t in tris for q in t[1]]
    s = scale or min((size[0] - 20) / (max(xs) - min(xs)), (size[1] - 20) / (max(ys) - min(ys)))
    img = Image.new("RGB", size, (10, 13, 19)); d = ImageDraw.Draw(img)
    ox = size[0] / 2 - (max(xs) + min(xs)) / 2 * s; oy = size[1] - 14 + min(ys) * s if view != "top" else size[1] / 2 + (max(ys) + min(ys)) / 2 * s
    for _, pts, col in sorted(tris, key=lambda t: t[0]):
        d.polygon([(ox + x * s, (oy - y * s) if view != "top" else (oy - y * s)) for x, y in pts], fill=col)
    return img, s


def main(view: str = "side") -> None:
    reg = load_registry(); reg["generic_car"] = generic_vehicle("car"); reg["generic_bike"] = generic_vehicle("bike")
    order = ["generic_hatchback", "generic_sedan", "generic_suv", "generic_sports", "generic_ev", "generic_pickup", "generic_car",
             "generic_commuter", "generic_sport_bike", "generic_cruiser", "generic_scooter", "generic_adventure", "generic_electric_motorcycle", "generic_bike"]
    cell = (520, 300); cols = 4; rows = math.ceil(len(order) / cols); sheet = Image.new("RGB", (cell[0] * cols, cell[1] * rows), (10, 13, 19))
    for i, vid in enumerate(order):
        v = reg[vid]; st = frozenset(c.component_id for c in resolve_components(v) if c.status in (A.applicable, A.optional))
        img, _ = render(build_parts(v, st), cell, view, scale=105 if v.category.value == "car" else 175)
        ImageDraw.Draw(img).text((10, 8), vid.replace("generic_", ""), fill=(200, 210, 225)); sheet.paste(img, ((i % cols) * cell[0], (i // cols) * cell[1]))
    out = ROOT / "docs" / "screenshots" / f"body_designs_{view}.png"; out.parent.mkdir(parents=True, exist_ok=True); sheet.save(out); print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "side")
