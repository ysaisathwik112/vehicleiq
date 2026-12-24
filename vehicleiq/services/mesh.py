"""Pure-Python parametric mesh generation (boxes/cylinders) for the 3D viewer. No numpy required."""
from __future__ import annotations

import math

Vec = tuple[float, float, float]
Mesh = tuple[list[Vec], list[tuple[int, int, int]]]


def _rot(p: Vec, r: Vec) -> Vec:
    x, y, z = p; rx, ry, rz = r
    y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
    x, z = x * math.cos(ry) + z * math.sin(ry), -x * math.sin(ry) + z * math.cos(ry)
    x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
    return x, y, z


def box(center: Vec, size: Vec, rot: Vec = (0, 0, 0)) -> Mesh:
    hx, hy, hz = (s / 2 for s in size)
    corners = [(sx * hx, sy * hy, sz * hz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    verts = [tuple(a + b for a, b in zip(_rot(c, rot), center, strict=True)) for c in corners]
    faces = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return verts, faces  # type: ignore[return-value]


def cylinder(center: Vec, radius: float, height: float, rot: Vec = (0, 0, 0), segments: int = 20) -> Mesh:
    """Axis along +Y before rotation (matches three.js CylinderGeometry)."""
    ring = [(radius * math.cos(2 * math.pi * k / segments), radius * math.sin(2 * math.pi * k / segments)) for k in range(segments)]
    pts = [(x, -height / 2, z) for x, z in ring] + [(x, height / 2, z) for x, z in ring] + [(0, -height / 2, 0), (0, height / 2, 0)]
    verts = [tuple(a + b for a, b in zip(_rot(p, rot), center, strict=True)) for p in pts]
    n, faces = segments, []
    for k in range(n):
        k2 = (k + 1) % n
        faces += [(k, k2, n + k2), (k, n + k2, n + k), (2 * n, k2, k), (2 * n + 1, n + k, n + k2)]
    return verts, faces  # type: ignore[return-value]


def edges(mesh_kind: str, verts: list[Vec], segments: int = 20) -> list[tuple[int, int]]:
    if mesh_kind == "box":
        return [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count("1") == 1]
    n = segments
    return [(k, (k + 1) % n) for k in range(n)] + [(n + k, n + (k + 1) % n) for k in range(n)] + [(k, n + k) for k in range(0, n, max(1, n // 4))]


# ---------------------------------------------------------------- generic mesh toolkit (used by bodygen) ----------------
def _sub(a: Vec, b: Vec) -> Vec: return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def _add(a: Vec, b: Vec) -> Vec: return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def _mul(a: Vec, s: float) -> Vec: return (a[0] * s, a[1] * s, a[2] * s)
def _cross(a: Vec, b: Vec) -> Vec: return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def _norm(a: Vec) -> Vec:
    n = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)


def merge(*meshes: Mesh) -> Mesh:
    verts: list[Vec] = []; faces: list[tuple[int, int, int]] = []
    for v, f in meshes:
        o = len(verts); verts += v; faces += [(a + o, b + o, c + o) for a, b, c in f]
    return verts, faces


def translate(m: Mesh, d: Vec) -> Mesh:
    return [_add(p, d) for p in m[0]], m[1]


def mirror_z(m: Mesh) -> Mesh:
    """Mirror across the XY plane (z -> -z) and flip winding."""
    return [(x, y, -z) for x, y, z in m[0]], [(a, c, b) for a, b, c in m[1]]


def loft(rings: list[list[Vec]], cap: bool = True) -> Mesh:
    """Skin consecutive closed rings (equal point counts) with quads; optional fan caps."""
    n = len(rings[0]); verts = [p for r in rings for p in r]; faces: list[tuple[int, int, int]] = []
    for i in range(len(rings) - 1):
        for k in range(n):
            a, b, c, d = i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k
            faces += [(a, b, c), (a, c, d)]
    if cap:
        for ring_i, flip in ((0, True), (len(rings) - 1, False)):
            c = tuple(sum(p[j] for p in rings[ring_i]) / n for j in range(3)); ci = len(verts); verts.append(c)  # type: ignore[arg-type]
            for k in range(n):
                a, b = ring_i * n + k, ring_i * n + (k + 1) % n
                faces.append((ci, b, a) if flip else (ci, a, b))
    return verts, faces


def section(x: float, y0: float, y1: float, w0: float, w1: float, c: float = 0.05) -> list[Vec]:
    """Chamfered, tapered cross-section ring at station x (y0 bottom, y1 top, half-widths w0 bottom / w1 top)."""
    c = max(0.004, min(c, (y1 - y0) / 3, w0 / 2, w1 / 2))
    return [(x, y0, -(w0 - c)), (x, y0, w0 - c), (x, y0 + c, w0), (x, y1 - c, w1), (x, y1, w1 - c), (x, y1, -(w1 - c)), (x, y1 - c, -w1), (x, y0 + c, -w0)]


def interp(poly: list[tuple[float, float]], x: float) -> float:
    """Piecewise-linear y at x for a polyline sorted by x (clamped at the ends)."""
    if x <= poly[0][0]: return poly[0][1]
    for (x0, y0), (x1, y1) in zip(poly, poly[1:], strict=False):
        if x <= x1: return y0 + (y1 - y0) * ((x - x0) / (x1 - x0) if x1 > x0 else 0)
    return poly[-1][1]


def sweep(path: list[Vec], ring2d: list[tuple[float, float]], scales: list[tuple[float, float]] | None = None, cap: bool = True) -> Mesh:
    """Sweep a 2D ring (a = in-plane normal, b = z-ish) along a 3D path; `scales` gives (sa, sb) per path point."""
    rings = []
    for i, p in enumerate(path):
        t = _norm(_sub(path[min(i + 1, len(path) - 1)], path[max(i - 1, 0)]))
        ref = (0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (0.0, 1.0, 0.0)
        a = _norm(_cross(ref, t)); b = _cross(t, a); sa, sb = scales[i] if scales else (1.0, 1.0)
        rings.append([_add(p, _add(_mul(a, ra * sa), _mul(b, rb * sb))) for ra, rb in ring2d])
    return loft(rings, cap)


def circle(r: float, n: int = 8) -> list[tuple[float, float]]:
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def tube(points: list[Vec], r: float, sides: int = 8) -> Mesh:
    return sweep(points, circle(r, sides))


def torus(center: Vec, big_r: float, small_r: float, seg: int = 28, sides: int = 8, zs: float = 1.0) -> Mesh:
    """Torus in the XY plane (axis along Z): wheel tyre."""
    rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg; ca, sa = math.cos(a), math.sin(a)
        rings.append([(center[0] + (big_r + small_r * math.cos(b)) * ca, center[1] + (big_r + small_r * math.cos(b)) * sa, center[2] + small_r * zs * math.sin(b)) for b in (2 * math.pi * j / sides for j in range(sides))])
    rings.append(rings[0]); v, f = loft(rings, cap=False)
    return v[: seg * sides], [(a % (seg * sides), b % (seg * sides), c % (seg * sides)) for a, b, c in f]


def ellipsoid(center: Vec, rx: float, ry: float, rz: float, seg: int = 14, rings_n: int = 8) -> Mesh:
    rings = []
    for i in range(1, rings_n):
        phi = math.pi * i / rings_n
        rings.append([(center[0] + rx * math.cos(phi), center[1] + ry * math.sin(phi) * math.cos(2 * math.pi * k / seg), center[2] + rz * math.sin(phi) * math.sin(2 * math.pi * k / seg)) for k in range(seg)])
    return loft(rings, cap=True)


def extrude(poly_xy: list[tuple[float, float]], z0: float, z1: float) -> Mesh:
    """Extrude a convex XY polygon between z0 and z1 (doors, glass, light lenses)."""
    n = len(poly_xy); verts = [(x, y, z0) for x, y in poly_xy] + [(x, y, z1) for x, y in poly_xy]; faces = []
    for k in range(n):
        k2 = (k + 1) % n; faces += [(k, k2, n + k2), (k, n + k2, n + k)]
    for k in range(1, n - 1):
        faces += [(0, k + 1, k), (n, n + k, n + k + 1)]
    return verts, faces


def arc_path(cx: float, cy: float, z: float, r: float, a0: float, a1: float, n: int = 10) -> list[Vec]:
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1))), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1))), z) for i in range(n)]


def bbox(m: Mesh) -> tuple[Vec, Vec]:
    v = m[0]
    return (min(p[0] for p in v), min(p[1] for p in v), min(p[2] for p in v)), (max(p[0] for p in v), max(p[1] for p in v), max(p[2] for p in v))


def feature_edges(m: Mesh, angle_deg: float = 28.0) -> list[tuple[int, int]]:
    """Edges where adjacent faces meet at more than `angle_deg` (crisp wireframe), plus boundary edges."""
    verts, faces = m; thr = math.cos(math.radians(angle_deg)); owners: dict[tuple[int, int], list[Vec]] = {}
    for a, b, c in faces:
        nrm = _norm(_cross(_sub(verts[b], verts[a]), _sub(verts[c], verts[a])))
        for e in ((a, b), (b, c), (c, a)): owners.setdefault((min(e), max(e)), []).append(nrm)
    out = []
    for e, ns in owners.items():
        if len(ns) == 1 or (len(ns) >= 2 and ns[0][0] * ns[1][0] + ns[0][1] * ns[1][1] + ns[0][2] * ns[1][2] < thr): out.append(e)
    return out
