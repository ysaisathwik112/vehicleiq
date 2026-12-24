import math

import pytest

from vehicleiq.domain.resolver import load_ontology
from vehicleiq.services.mesh import bbox, box, cylinder, edges, ellipsoid, extrude, feature_edges, loft, merge, section, sweep, torus, tube
from vehicleiq.services.parts import LAYER_ORDER, VIEWS, layer_of

ONT = {c.component_id: c for c in load_ontology()}


def valid(m):
    v, f = m
    assert v and f and all(math.isfinite(c) for p in v for c in p)
    assert all(0 <= i < len(v) for t in f for i in t) and all(len(set(t)) == 3 for t in f)


def test_box_geometry():
    v, f = box((1, 2, 3), (2, 4, 6))
    assert len(v) == 8 and len(f) == 12 and (min(p[0] for p in v), max(p[0] for p in v)) == (0, 2)
    assert len(edges("box", v)) == 12


def test_cylinder_geometry_and_rotation():
    v, f = cylinder((0, 0, 0), 1, 2, segments=16)
    assert len(v) == 34 and len(f) == 64 and max(p[1] for p in v) == pytest.approx(1)
    vr, _ = cylinder((0, 0, 0), 1, 2, rot=(math.pi / 2, 0, 0), segments=16)
    assert max(abs(p[2]) for p in vr) == pytest.approx(1)


@pytest.mark.parametrize("mesh", [
    torus((0, 0.3, 0), 0.3, 0.06, zs=2.0), sweep([(0, 0, 0), (1, 0, 0), (2, .5, 0)], [(1, 0), (0, 1), (-1, 0), (0, -1)]), ellipsoid((0, 0, 0), 1, .5, .5),
    loft([section(x, 0, 1, .9, .8) for x in (0, 1, 2)]), extrude([(0, 0), (1, 0), (1, 1), (0, 1)], -.1, .1), tube([(0, 0, 0), (0, 1, 0)], .05, 6),
    merge(box((0, 0, 0), (1, 1, 1)), box((2, 0, 0), (1, 1, 1)))])
def test_every_primitive_yields_a_valid_mesh(mesh):
    valid(mesh)


def test_torus_zscale_and_bbox():
    lo, hi = bbox(torus((0, 0, 0), 1.0, 0.1, zs=2.0)); assert hi[2] == pytest.approx(0.2, abs=0.01) and hi[0] == pytest.approx(1.1, abs=0.01)


def test_feature_edges_find_box_edges_but_not_smooth_surface():
    assert len(feature_edges(box((0, 0, 0), (1, 1, 1)))) == 12
    assert len(feature_edges(ellipsoid((0, 0, 0), 1, 1, 1, 24, 14), 28)) < 60            # smooth surface: only boundary/cap seams


def test_layers_and_views_consistent_with_ontology():
    assert {layer_of(c.system) for c in ONT.values()} <= set(LAYER_ORDER)
    systems = {c.system for c in ONT.values()}
    for v in VIEWS.values():
        assert v is None or set(v) <= systems
