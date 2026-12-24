"""Interactive WebGL 3D viewer built with Plotly Mesh3d (rotate / zoom / pan in the browser).
Uses the same style-driven meshes as AR Studio (services/bodygen) so every vehicle type looks like itself."""
from __future__ import annotations

from ..domain.models import Applicability, ComponentState, Vehicle
from ..services.bodygen import build_parts
from ..services.mesh import feature_edges
from ..services.parts import LAYER_ORDER, VIEWS, layer_of

SELECT_COLOR = "#ffd166"


def visible_parts(vehicle: Vehicle, comps: list[ComponentState]):
    """Parts to draw: only components that resolve to applicable/optional for this vehicle. Returns (parts, state_by_id, layers)."""
    by = {c.component_id: c for c in comps}
    wanted = frozenset(cid for cid, c in by.items() if c.status in (Applicability.applicable, Applicability.optional))
    parts = [p for p in build_parts(vehicle, wanted) if p.component_id in by]
    layers = [lay for lay in LAYER_ORDER if any(layer_of(by[p.component_id].system) == lay for p in parts)]
    return parts, by, layers


def build_figure(vehicle: Vehicle, comps: tuple[ComponentState, ...], mode: str = "Solid", view: str = "All systems", explode: float = 0.0,
                 show_body: bool = True, selected: str | None = None):
    import plotly.graph_objects as go
    parts, by, layers = visible_parts(vehicle, list(comps))
    sys_filter = VIEWS[view]; fig = go.Figure()
    for p in parts:
        c = by[p.component_id]; layer = layer_of(c.system)
        if not show_body and layer == "Body":
            continue
        in_view = sys_filter is None or c.system in sys_filter; sel = selected == p.component_id
        lift = layers.index(layer) * explode * 0.45
        X, Y, Z = [v[0] for v in p.verts], [v[2] for v in p.verts], [v[1] + lift for v in p.verts]    # plotly z is "up"
        color = SELECT_COLOR if sel else p.color
        hover = f"{c.name}<br>{c.system} · {c.status.value}" + ("<br>safety critical" if c.safety_critical else "")
        if mode == "Wireframe":
            ex, ey, ez = [], [], []
            for a, b in feature_edges((list(p.verts), list(p.faces)), 90 if p.wire else 28):
                ex += [X[a], X[b], None]; ey += [Y[a], Y[b], None]; ez += [Z[a], Z[b], None]
            fig.add_trace(go.Scatter3d(x=ex, y=ey, z=ez, mode="lines", line=dict(color=color, width=4 if sel else 2), opacity=1 if in_view else 0.08,
                                       hoverinfo="text", hovertext=hover, name=c.name, showlegend=False))
        else:
            opacity = 0.06 if not in_view else (0.9 if sel else 0.28) if mode == "X-ray" else 1.0
            fig.add_trace(go.Mesh3d(x=X, y=Y, z=Z, i=[f[0] for f in p.faces], j=[f[1] for f in p.faces], k=[f[2] for f in p.faces], color=color, opacity=opacity,
                                    flatshading=True, hoverinfo="text", hovertext=hover, name=c.name, showlegend=False,
                                    lighting=dict(ambient=0.55, diffuse=0.8, specular=0.25, roughness=0.6)))
    axis = dict(visible=False, showbackground=False)
    fig.update_layout(scene=dict(xaxis=axis, yaxis=axis, zaxis=axis, aspectmode="data", bgcolor="rgba(0,0,0,0)", camera=dict(eye=dict(x=1.6, y=1.5, z=0.9))),
                      margin=dict(l=0, r=0, t=0, b=0), height=520, paper_bgcolor="rgba(0,0,0,0)", uirevision="keep")
    return fig
