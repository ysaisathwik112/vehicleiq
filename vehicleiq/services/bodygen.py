"""Style-driven vehicle geometry. Each vehicle type (sedan, SUV, sports, pickup, cruiser, scooter ...) has its own design
parameters in data/styles.json; this module lofts real meshes from them (body shell, hood, roof, glass, fenders, tanks, frames ...).
Which parts exist is decided by the capability resolver (`wanted`), so an EV gets no engine and a scooter no clutch."""
from __future__ import annotations

import json
import math
from collections.abc import Callable
from functools import lru_cache

from ..config import DATA_DIR
from ..domain.models import Vehicle
from .mesh import Mesh, arc_path, box, circle, cylinder, ellipsoid, extrude, interp, loft, merge, mirror_z, section, sweep, torus, tube
from .parts import Part

HP = math.pi / 2
GLASS, TIRE, RIM, DARK, METAL, ENGINE, BATT, ELEC, WARN, LIGHT, TAIL, SEAT, FUEL = ("#4a6a8a", "#14171c", "#9aa7b8", "#3b4350", "#c9d3e0", "#d28a5a", "#4cc38a",
                                                                                    "#5ab0ff", "#e5b34d", "#f2e7b8", "#c4474d", "#2a2f38", "#b7a45a")
RECT = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]


@lru_cache(maxsize=1)
def load_styles() -> dict:
    return json.loads((DATA_DIR / "styles.json").read_text(encoding="utf-8"))


def style_key(v: Vehicle) -> str:
    """Vehicle.style -> body_type -> generic_<category>. New vehicles need only metadata."""
    table = load_styles()[v.category.value]
    for k in (v.style, v.body_type):
        if k and k in table:
            return k
    return f"generic_{v.category.value}"


def build_parts(v: Vehicle, wanted: frozenset[str] | None = None) -> tuple[Part, ...]:
    return _build(v.category.value, style_key(v), wanted)


@lru_cache(maxsize=96)
def _build(category: str, key: str, wanted: frozenset[str] | None) -> tuple[Part, ...]:
    s = load_styles()[category][key]; out: list[Part] = []

    def w(cid: str) -> bool:
        return wanted is None or cid in wanted

    def add(cid: str, m: Mesh, color: str, wire: bool = False) -> None:
        if w(cid):
            out.append(Part(cid, color, tuple((round(x, 4), round(y, 4), round(z, 4)) for x, y, z in m[0]), tuple(m[1]), wire))

    (_car if category == "car" else _bike)(s, w, add)
    return tuple(out)


def panel(path: list[tuple[float, float]], half_widths: list[float], thick: float) -> Mesh:
    """Thin curved panel following a side-view path, spanning +-half_width in z."""
    return sweep([(x, y, 0.0) for x, y in path], RECT, [(thick / 2, hw) for hw in half_widths])


def _lin(a: float, b: float, n: int) -> list[float]:
    return [a + (b - a) * i / (n - 1) for i in range(n)]


# ----------------------------------------------------------------------------------------------------- cars
def _car(s: dict, w: Callable[[str], bool], add: Callable[..., None]) -> None:
    L, W, R, tw, paint = s["L"], s["W"], s["R"], s["tw"], s["paint"]; hw = W / 2
    X = lambda f: (f - 0.5) * L  # noqa: E731
    top = [tuple(p) for p in s["lower_top"]]; bot = [tuple(p) for p in s["bottom"]]; ws = [tuple(p) for p in s["wscale"]]
    ty = lambda f: interp(top, f)  # noqa: E731
    by = lambda f: interp(bot, f)  # noqa: E731
    wsc = lambda f: interp(ws, f)  # noqa: E731
    c = s["cabin"]; bf, rf, rr, br, roof = c["bf"], c["rf"], c["rr"], c["br"], c["roof"]; g0, g1 = c["gr"]; belt_f, belt_r = ty(bf), ty(br)
    xr, xf = X(s["axle"][0]), X(s["axle"][1]); wz = hw - tw / 2 + 0.02; gc = by(0.5); rear = s["rear"]
    # --- outer shell: every panel is lofted from this type's own silhouette
    if w("body"):
        add("body", loft([section(X(f), by(f), ty(f) - 0.04, hw * wsc(f) * 0.93, hw * wsc(f) * 0.99, 0.07) for f in _lin(0, 1, 19)]), paint)
    if w("hood"):
        fs = _lin(bf, 0.985, 7); add("hood", panel([(X(f), ty(f) + 0.012) for f in fs], [hw * wsc(f) * 0.9 for f in fs], 0.05), paint)
    if w("roof"):
        add("roof", panel([(X(rr), roof), (X(rf), roof)], [hw * g1 * 0.98] * 2, 0.05), paint)
    if w("trunk"):
        if rear == "notch":
            fs = _lin(0.02, br, 6); m = panel([(X(f), ty(f) + 0.012) for f in fs], [hw * wsc(f) * 0.9 for f in fs], 0.05)
        elif rear == "bed":
            b = s["bed"]; m = panel([(X(b["x0"] - 0.003), b["floor"]), (X(b["x0"] - 0.003), b["floor"] + b["wall"])], [hw * 0.92] * 2, 0.05)
        else:
            m = panel([(X(0.03), 0.60), (X(0.045 + br * 0.4), ty(br) + 0.03)], [hw * wsc(0.03) * 0.86] * 2, 0.05)
        add("trunk", m, paint)
    if w("windshield"):
        fs = _lin(0, 1, 5)
        add("windshield", panel([(X(bf + (rf - bf) * t), belt_f + 0.02 + (roof - 0.03 - belt_f - 0.02) * t) for t in fs], [hw * (g0 + (g1 - g0) * t) * wsc(bf) for t in fs], 0.03), GLASS)
        add("windshield", panel([(X(rr + (br - rr) * t), roof - 0.03 + (belt_r + 0.02 - roof + 0.03) * t) for t in fs], [hw * (g1 + (g0 - g1) * t) * 0.97 for t in fs], 0.03), GLASS)
        zc = hw * (g0 + g1) / 2 * wsc(0.5); poly = [(X(bf), belt_f + 0.03), (X(rf), roof - 0.06), (X(rr), roof - 0.06), (X(br), belt_r + 0.03)]
        side = extrude(poly, zc - 0.012, zc + 0.012); add("windshield", side, GLASS); add("windshield", mirror_z(side), GLASS)
    if w("door"):
        n = s["doors"]; xa, xb = X(bf) - 0.10, X(br) + 0.10; sill = by(0.5) + 0.12; seg = (xa - xb) / n
        for i in range(n):
            x1 = xa - i * seg - (0.02 if i else 0); x0 = xa - (i + 1) * seg + (0.02 if i < n - 1 else 0)
            d = extrude([(x0, sill), (x1, sill), (x1, belt_f - 0.03), (x0, belt_r - 0.03)], hw - 0.03, hw + 0.012); add("door", d, paint); add("door", mirror_z(d), paint)
    if w("fender"):
        for x in (xf, xr):
            for z in (wz, -wz):
                add("fender", sweep(arc_path(x, R, z, R + 0.06, 12, 168, 11), [(-0.03, -1.0), (0.03, -1.0), (0.03, 1.0), (-0.03, 1.0)], [(1.0, tw / 2 + 0.07)] * 11), paint)
    if w("bumper"):
        for f0, f1 in ((0.925, 1.0), (0.0, 0.075)):
            fs = _lin(f0, f1, 4); add("bumper", loft([section(X(f), by(f) + 0.02, max(by(f) + 0.14, min(ty(f) - 0.1, by(f) + 0.45)), hw * wsc(f) * 0.97, hw * wsc(f) * 0.97, 0.05) for f in fs]), DARK)
    if w("headlight") or w("tail_light"):
        yh = ty(0.975) - 0.07; yt = ty(0.03) - 0.08; sx = wsc(0.5)
        for cid, poly, col in (("headlight", [(X(0.952), yh - 0.05), (X(0.992), yh - 0.04), (X(0.992), yh + 0.03), (X(0.952), yh + 0.05)], LIGHT),
                               ("tail_light", [(X(0.008), yt - 0.05), (X(0.048), yt - 0.05), (X(0.048), yt + 0.05), (X(0.008), yt + 0.05)], TAIL)):
            m = extrude(poly, hw * sx * 0.42, hw * sx * 0.84); add(cid, m, col); add(cid, mirror_z(m), col)
    if w("mirror"):
        m = ellipsoid((X(bf) - 0.04, belt_f + 0.12, hw * g0 * wsc(bf) + 0.13), 0.07, 0.05, 0.09, 8, 5); add("mirror", m, paint); add("mirror", mirror_z(m), paint)
    if w("spoiler") and s.get("spoiler"):
        if s["spoiler"] == "wing":
            yb = ty(0.05) + 0.30
            add("spoiler", merge(box((X(0.045), yb, 0), (0.30, 0.035, hw * 1.5)), tube([(X(0.05), ty(0.05), hw * 0.55), (X(0.045), yb, hw * 0.55)], 0.022, 6), tube([(X(0.05), ty(0.05), -hw * 0.55), (X(0.045), yb, -hw * 0.55)], 0.022, 6)), DARK)
        else:
            add("spoiler", box((X(0.05), ty(0.05) + 0.045, 0), (0.18, 0.03, hw * 1.3)), DARK)
    for x in (xf, xr):
        for z in (wz, -wz):
            sg = 1 if z > 0 else -1
            add("wheel", cylinder((x, R, z), R - 0.1, tw * 0.62, (HP, 0, 0), 20), RIM)
            add("tire", torus((x, R, z), R - 0.075, 0.075, 26, 8, tw / 2 / 0.075), TIRE, True)
            add("brake_disc", cylinder((x, R, z - sg * 0.1), R * 0.6, 0.03, (HP, 0, 0), 18), METAL)
            add("brake_caliper", box((x, R * 1.45, z - sg * 0.1), (0.14, 0.12, 0.06)), WARN)
            add("suspension", tube([(x, R, z * 0.85), (x, belt_f - 0.15, z * 0.8)], 0.035, 6), METAL)
    # --- powertrain, laid out from this style's own space under the hood
    ex = xf + s.get("eng_dx", -0.15); fe = min(0.97, max(0.03, ex / L + 0.5)); y0 = gc + 0.05; space = max(0.2, ty(fe) - 0.08 - y0)
    add("engine", merge(box((ex, y0 + space * 0.31, 0), (0.95, space * 0.62, 0.78)), box((ex, y0 + space * 0.75, 0), (0.78, space * 0.28, 0.64))), ENGINE)
    add("turbocharger", cylinder((ex + 0.22, y0 + space * 0.55, hw * 0.38), 0.09, 0.22, (HP, 0, 0), 12), "#e0a36e")
    add("radiator", box((X(0.962), y0 + space * 0.5, 0), (0.07, space * 0.85, hw * 1.0)), "#5e6b7a")
    add("manual_gearbox", box((ex - 0.85, gc + 0.27, 0), (0.7, 0.32, 0.42)), "#c47b4c"); add("auto_gearbox", box((ex - 0.85, gc + 0.27, 0), (0.7, 0.32, 0.42)), "#c47b4c")
    add("clutch", cylinder((ex - 0.45, gc + 0.3, 0), 0.16, 0.12, (0, 0, HP), 14), "#b5683f")
    add("shaft_drive", tube([(ex - 1.25, gc + 0.22, 0), (xr, gc + 0.22, 0)], 0.045, 6), "#a0a8b3")
    add("exhaust", merge(tube([(ex - 0.2, gc + 0.1, -0.45), (xr + 0.2, gc + 0.1, -0.45), (X(0.04), gc + 0.12, -0.45)], 0.045, 8), ellipsoid((xr - 0.05, gc + 0.16, -0.45), 0.35, 0.12, 0.12, 10, 6)), "#7a7f87")
    add("fuel_system", box((xr + 0.5, gc + 0.2, 0), (0.75, 0.22, hw * 1.05)), FUEL)
    add("battery_12v", box((X(0.9), ty(0.9) - 0.22, hw * 0.62), (0.3, 0.2, 0.2)), WARN)
    add("traction_battery", box(((xf + xr) / 2, gc + 0.14, 0), (max(0.5, abs(xf - xr) - 0.35), 0.17, hw * 1.6)), BATT)
    add("electric_motor", cylinder((xr, R, 0), 0.17, 0.42, (HP, 0, 0), 16), ELEC); add("inverter", box((xr + 0.45, R + 0.1, 0), (0.36, 0.18, 0.42)), "#7fc1ff")
    add("charging_port", box((xf - 0.55, belt_f - 0.1, hw * wsc(0.7) * 0.995), (0.07, 0.1, 0.14)), WARN)
    add("adas_sensors", box((X(rf) + 0.06, roof - 0.14, 0), (0.1, 0.08, 0.3)), WARN)
    add("airbag", box((X(bf) - 0.35, belt_f + 0.02, 0), (0.28, 0.22, 0.46)), "#d95b5b")
    if rear == "bed" and w("cargo_bed"):
        b = s["bed"]; xa, xb = X(b["x0"] + 0.02), X(b["x1"]); mid = (xa + xb) / 2; ln = xb - xa; fl, wl = b["floor"], b["wall"]
        add("cargo_bed", merge(box((mid, fl + 0.02, 0), (ln, 0.05, hw * 1.7)), box((mid, fl + wl / 2, hw * 0.88), (ln, wl, 0.06)), box((mid, fl + wl / 2, -hw * 0.88), (ln, wl, 0.06)),
                               box((xb - 0.03, fl + wl / 2, 0), (0.06, wl, hw * 1.7))), "#6d7c92")


# ----------------------------------------------------------------------------------------------------- bikes
def _bike(s: dict, w: Callable[[str], bool], add: Callable[..., None]) -> None:
    wb, Rf, Rr, twf, twr = s["wb"], s["Rf"], s["Rr"], s["twf"], s["twr"]; xr, xf = -wb / 2, wb / 2; r = math.radians(s["rake"]); fl = s["fork"]; paint = s["paint"]
    d = (-math.sin(r), math.cos(r)); hx, hy = xf + d[0] * fl, Rf + d[1] * fl
    px, py = xr + s["swing"], s["pivot_y"]; ex, ey = (xr + xf) / 2 - 0.03, 0.46; kind = s["frame"]
    sx0, sx1, sy, sw = s["seat"]; tx, ty = sx0 - 0.04, sy + (0.08 if s["fairing"] == "full" else 0.0)
    for x, Rw, tww in ((xf, Rf, twf), (xr, Rr, twr)):
        mi = max(0.045, tww / 2)
        add("tire", torus((x, Rw, 0), Rw - mi, mi, 26, 8), TIRE, True)
        add("wheel", cylinder((x, Rw, 0), Rw - 2 * mi * 0.9, max(0.04, tww * 0.5), (HP, 0, 0), 20), RIM)
        add("brake_disc", cylinder((x, Rw, 0.075), (Rw - 2 * mi) * 0.8, 0.012, (HP, 0, 0), 18), METAL)
        add("brake_caliper", box((x + 0.03, Rw * 1.5, 0.08), (0.08, 0.07, 0.04)), WARN)
    add("abs_sensor", box((xf - 0.02, Rf * 0.55, 0.09), (0.04, 0.04, 0.04)), WARN)
    # fork (inverted look), triple clamp, bars
    low = (xf + d[0] * fl * 0.55, Rf + d[1] * fl * 0.55)
    for z in (0.085, -0.085):
        add("fork", merge(tube([(xf, Rf, z), (low[0], low[1], z)], 0.017, 6), tube([(low[0], low[1], z), (hx, hy, z)], 0.026, 6)), METAL)
    add("fork", box((hx, hy, 0), (0.07, 0.04, 0.22)), DARK)
    bx, by_ = hx + d[0] * 0.07, hy + d[1] * 0.07; bars = s["bars"]
    half = {"clipon": [[(bx, by_ - 0.02, 0.07), (bx + 0.03, by_ - 0.03, 0.30)]], "flat": [[(bx, by_ + 0.08, 0.02), (bx - 0.02, by_ + 0.11, 0.37)]],
            "pullback": [[(bx, by_ + 0.06, 0.04), (bx - 0.03, by_ + 0.18, 0.22), (bx - 0.15, by_ + 0.27, 0.38)]], "wide_high": [[(bx, by_ + 0.10, 0.04), (bx - 0.01, by_ + 0.15, 0.34), (bx - 0.09, by_ + 0.21, 0.47)]]}[bars]
    for pts in half:
        m = tube(pts, 0.014, 6); add("handlebar", m, METAL); add("handlebar", mirror_z(m), METAL)
    # lights, cluster, mirrors
    lk = s["light"]; lx, ly = hx + 0.10, hy - 0.02
    if lk == "angular":
        m = extrude([(lx - 0.05, ly - 0.05), (lx + 0.07, ly - 0.02), (lx + 0.07, ly + 0.07), (lx - 0.05, ly + 0.09)], 0.03, 0.15); add("headlight", m, LIGHT); add("headlight", mirror_z(m), LIGHT)
    elif lk == "tall":
        add("headlight", ellipsoid((lx, ly + 0.05, 0), 0.07, 0.15, 0.12, 10, 6), LIGHT)
    elif lk == "cowl":
        add("headlight", ellipsoid((lx - 0.02, hy + 0.1, 0), 0.10, 0.09, 0.15, 10, 6), LIGHT)
    else:
        add("headlight", ellipsoid((lx, ly, 0), 0.10, 0.10, 0.10, 10, 6), LIGHT)
    add("instrument_cluster", box((hx - 0.03, hy + 0.15, 0), (0.08, 0.07, 0.16)), "#4a6a8a")
    mm = ellipsoid((bx - 0.03, by_ + (0.16 if bars != "clipon" else 0.14), 0.36), 0.04, 0.03, 0.06, 8, 5); add("mirror", mm, METAL); add("mirror", mirror_z(mm), METAL)
    # tank / seat / fairing / fenders
    if w("fuel_tank") or w("traction_battery"):
        x0, x1, ytop, h, wd = s["tank"]; ns = 8; xs = _lin(x0, x1, ns)
        prof = [max(0.12, math.sin(math.pi * (i + 0.5) / ns) ** 0.55) for i in range(ns)]
        tank = sweep([(x, ytop - h / 2, 0.0) for x in xs], circle(1.0, 10), [(h / 2 * p, wd * p) for p in prof])
        if w("fuel_tank"):
            add("fuel_tank", tank, paint)
        if w("traction_battery"):
            add("traction_battery", merge(box(((x0 + x1) / 2, ytop - h / 2 - 0.02, 0), (x1 - x0 - 0.04, h * 0.9, wd * 1.5)), box((ex, 0.32, 0), (0.5, 0.2, 0.2))), BATT)
    if w("seat"):
        xs = _lin(sx0, sx1, 6); sag = 0.05 if s["engine"] == "v_twin" else 0.0
        add("seat", sweep([(x, sy - sag * math.sin(math.pi * i / 5), 0.0) for i, x in enumerate(xs)], RECT, [(0.035, sw * (0.7 + 0.3 * i / 5)) for i in range(6)]), SEAT)
    fk = s["fairing"]
    if w("fairing") and fk != "none":
        parts: list[Mesh] = []
        if fk == "full":
            parts += [sweep([(hx + 0.20, hy - 0.22, 0.0), (hx - 0.02, hy - 0.16, 0.0), (hx - 0.36, hy - 0.10, 0.0)], circle(1.0, 10), [(0.07, 0.10), (0.20, 0.28), (0.17, 0.30)]),
                      panel([(hx - 0.05, hy + 0.05), (hx - 0.24, hy + 0.32)], [0.17, 0.12], 0.015),
                      sweep([(ex + 0.25, 0.30, 0.0), (ex - 0.30, 0.33, 0.0)], circle(1.0, 8), [(0.10, 0.23), (0.10, 0.20)]),
                      sweep([(sx1 - 0.2, sy + 0.04, 0.0), (tx - 0.02, ty + 0.1, 0.0)], circle(1.0, 8), [(0.07, 0.11), (0.03, 0.06)])]
        elif fk == "beak":
            parts += [sweep([(hx + 0.28, hy - 0.30, 0.0), (hx + 0.06, hy - 0.12, 0.0)], RECT, [(0.012, 0.07), (0.012, 0.11)]), panel([(hx - 0.05, hy + 0.04), (hx - 0.20, hy + 0.38)], [0.19, 0.14], 0.015),
                      sweep([(hx - 0.12, hy - 0.08, 0.0), (ex - 0.1, ey + 0.22, 0.0)], circle(1.0, 8), [(0.05, 0.17), (0.07, 0.13)])]
        elif fk == "scooter":
            parts += [panel([(hx - 0.03, hy - 0.02), (hx - 0.10, hy - 0.22), (hx - 0.20, 0.30)], [0.20, 0.22, 0.18], 0.03), box((hx - 0.55, 0.24, 0), (0.60, 0.05, 0.34)),
                      sweep([(xr + 0.75, 0.58, 0.0), (xr + 0.25, 0.60, 0.0), (xr - 0.08, 0.64, 0.0)], circle(1.0, 10), [(0.14, 0.17), (0.17, 0.19), (0.09, 0.12)]),
                      ellipsoid((hx + 0.0, hy + 0.10, 0), 0.10, 0.09, 0.19, 10, 6)]
        for m in parts:
            add("fairing", m, paint)
    if w("fender"):
        fa = {"short": (68, 118), "medium": (50, 130), "deep": (28, 152), "high": (60, 112)}[s["fender"]]
        add("fender", sweep(arc_path(xf, Rf, 0.0, Rf + 0.04 + (0.05 if s["fender"] == "high" else 0), fa[0], fa[1], 9), RECT, [(0.012, twf / 2 + 0.045)] * 9), paint)
        add("fender", sweep(arc_path(xr, Rr, 0.0, Rr + 0.05, 65, 145 if s["fender"] != "deep" else 170, 9), RECT, [(0.012, twr / 2 + 0.05)] * 9), paint)
    # --- frame, swingarm, suspension
    fr: list[list[tuple[float, float, float]]] = []
    if kind in ("twin_spar", "perimeter"):
        for z in (0.12, -0.12):
            fr += [[(hx, hy - 0.02, z * 0.6), (px + 0.35, py + 0.36, z), (px + 0.02, py + 0.06, z)], [(px + 0.10, py + 0.40, z), (tx, sy - 0.07, z * 0.8)]]
    elif kind == "backbone":
        fr += [[(hx, hy - 0.04, 0), (hx - 0.55, hy - 0.12, 0), (px + 0.25, py + 0.38, 0), (px, py + 0.04, 0)], [(hx, hy - 0.08, 0), (ex + 0.1, ey - 0.20, 0), (px, py, 0)]]
        fr += [[(px + 0.2, py + 0.38, z), (tx, sy - 0.07, z * 0.8)] for z in (0.1, -0.1)]
    elif kind == "cradle":
        for z in (0.10, -0.10):
            fr += [[(hx, hy - 0.04, z * 0.5), (px + 0.3, py + 0.40, z), (px, py + 0.06, z)], [(hx, hy - 0.10, z * 0.5), (ex + 0.05, ey - 0.26, z), (px, py, z)], [(px + 0.25, py + 0.38, z), (tx, sy - 0.08, z)]]
    elif kind == "trellis":
        for z in (0.12, -0.12):
            fr += [[(hx, hy - 0.02, z * 0.6), (ex + 0.15, ey + 0.28, z), (px + 0.1, py + 0.40, z)], [(hx, hy - 0.10, z * 0.6), (ex, ey - 0.12, z), (px, py, z)], [(ex + 0.15, ey + 0.28, z), (ex, ey - 0.12, z)], [(px + 0.1, py + 0.40, z), (tx, sy - 0.08, z * 0.8)]]
    else:   # underbone (scooter)
        fr += [[(hx, hy - 0.04, 0), (hx - 0.10, 0.34, 0), (hx - 0.40, 0.26, 0), (xr + 0.55, 0.30, 0)]] + [[(xr + 0.55, 0.30, z), (xr + 0.22, 0.62, z * 1.2)] for z in (0.1, -0.1)]
    if w("frame"):
        add("frame", merge(*[tube(p, 0.018, 6) for p in fr]), "#8fa3bd")
    if w("swingarm"):
        add("swingarm", merge(*[tube([(px, py, z), (xr, Rr, z)], 0.02, 6) for z in ((0.1, -0.1) if kind != "underbone" else (0.1,))]), "#7b8da6")
    if w("suspension"):
        if s["engine"] == "v_twin":
            add("suspension", merge(*[tube([(xr + 0.12, Rr + 0.05, z), (xr + 0.25, Rr + 0.40, z)], 0.022, 6) for z in (0.17, -0.17)]), "#e0a36e")
        else:
            add("suspension", tube([(px + 0.15, py + 0.10, 0), (px + 0.20, py + 0.42, 0)], 0.026, 6), "#e0a36e")
    # --- powertrain
    ek = s["engine"]
    if ek != "none" and w("engine"):
        if ek == "inline4":
            m = [box((ex, ey, 0), (0.46, 0.22, 0.30)), box((ex + 0.05, ey + 0.22, 0), (0.34, 0.2, 0.28), (0, 0, -0.26))]
        elif ek == "v_twin":
            m = [ellipsoid((ex, ey, 0), 0.2, 0.15, 0.15, 10, 6)] + [cylinder((ex + dx, ey + 0.2, 0), 0.085, 0.27, (0, 0, a), 12) for dx, a in ((0.1, -0.55), (-0.1, 0.55))]
        elif ek == "parallel_twin":
            m = [box((ex, ey, 0), (0.42, 0.22, 0.24))] + [cylinder((ex + 0.06, ey + 0.2, z), 0.075, 0.26, (0, 0, -0.25), 12) for z in (0.07, -0.07)]
        elif ek == "cvt":
            m = [box((xr + 0.34, 0.32, 0), (0.36, 0.2, 0.26)), cylinder((xr + 0.55, 0.42, 0), 0.075, 0.24, (0, 0, -1.1), 10)]
        else:   # single
            m = [box((ex, ey, 0), (0.34, 0.2, 0.22)), cylinder((ex + 0.04, ey + 0.2, 0), 0.09, 0.26, (0, 0, -0.2), 12)]
        add("engine", merge(*m), ENGINE)
    add("radiator", box((ex + 0.28, ey + 0.1, 0), (0.05, 0.26, 0.24)) if ek in ("inline4", "parallel_twin") else box((ex + 0.3, ey + 0.1, 0), (0.05, 0.2, 0.2)), "#5e6b7a")
    if ek != "cvt":
        add("manual_gearbox", box((ex - 0.30, ey - 0.02, 0), (0.26, 0.2, 0.26)), "#c47b4c"); add("clutch", cylinder((ex - 0.2, ey, 0.17), 0.09, 0.05, (HP, 0, 0), 12), "#b5683f")
    add("auto_gearbox", cylinder((xr + 0.22, 0.30, 0.14), 0.13, 0.06, (HP, 0, 0), 14), "#c47b4c")
    sprock = (ex - 0.38, ey - 0.12) if ek != "cvt" else (xr + 0.3, 0.30)
    if s["drive"] == "chain":
        add("chain_drive", merge(tube([(sprock[0], sprock[1] + 0.05, 0.12), (xr, Rr + 0.07, 0.12)], 0.008, 4), tube([(sprock[0], sprock[1] - 0.05, 0.12), (xr, Rr - 0.07, 0.12)], 0.008, 4),
                                 cylinder((sprock[0], sprock[1], 0.12), 0.05, 0.015, (HP, 0, 0), 12), cylinder((xr, Rr, 0.12), 0.11, 0.015, (HP, 0, 0), 16)), METAL)
    else:
        add("belt_drive", merge(sweep([(sprock[0], sprock[1] + 0.06, 0.12), (xr, Rr + 0.09, 0.12)], RECT, [(0.006, 0.02)] * 2), sweep([(sprock[0], sprock[1] - 0.06, 0.12), (xr, Rr - 0.09, 0.12)], RECT, [(0.006, 0.02)] * 2)), "#3b4350")
    exk = s["exhaust"]
    if exk != "none":
        z = 0.14; pipes = {"dual": [(ex + 0.12, ey - 0.12, z), (ex + 0.05, 0.22, z * 1.5), (xr + 0.55, 0.26, z * 1.7), (xr + 0.05, 0.34, z * 1.7)],
                           "underseat": [(ex + 0.10, ey - 0.12, 0.08), (ex - 0.20, 0.22, 0.10), (xr + 0.45, 0.40, 0.14)], "side": [(ex + 0.05, ey - 0.12, 0.12), (ex - 0.2, 0.24, 0.18), (xr + 0.15, 0.30, 0.18)],
                           "high": [(ex + 0.10, ey - 0.12, 0.12), (ex - 0.25, 0.28, 0.2), (xr + 0.45, 0.62, 0.2)], "small": [(xr + 0.55, 0.28, 0.14), (xr + 0.1, 0.30, 0.17)]}[exk]
        parts_e = [tube(pipes[:], 0.03, 8)] + [ellipsoid((pipes[-1][0] + 0.12, pipes[-1][1] + (0.08 if exk in ("underseat", "high") else 0.02), pipes[-1][2]), 0.26 if exk != "small" else 0.17, 0.06, 0.06, 10, 6)]
        if exk == "dual":
            parts_e += [mirror_z(parts_e[0]), mirror_z(parts_e[1])]
        add("exhaust", merge(*parts_e), "#7a7f87")
    if s["engine"] == "none":
        add("electric_motor", cylinder((px + 0.10, py + 0.02, 0), 0.13, 0.22, (HP, 0, 0), 14), ELEC); add("inverter", box((px + 0.30, py + 0.28, 0), (0.26, 0.12, 0.2)), "#7fc1ff")
        add("charging_port", box((s["tank"][1] - 0.05, s["tank"][2] - 0.12, 0.17), (0.07, 0.06, 0.03)), WARN)
    add("battery_12v", box((px + 0.25, py + 0.32, 0), (0.2, 0.12, 0.15)), WARN)
    # --- rear end
    add("tail_light", box((tx, ty - 0.02, 0), (0.05, 0.05, 0.14)), TAIL)
    for z in (0.13, -0.13):
        add("indicator", box((tx - 0.02, ty - 0.06, z), (0.05, 0.04, 0.05)), WARN)
    add("license_plate", box((tx - 0.03, ty - 0.17, 0), (0.02, 0.12, 0.2)), "#d9dee6")
