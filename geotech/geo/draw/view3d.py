"""The 3D ground model as a Plotly figure: every unit is a closed body between the triangulated surfaces, the
boreholes are coloured columns. No Streamlit."""
from __future__ import annotations

import numpy as np

from geo.ground import Ground
from geo.i18n import num, t


def figure(g: Ground, exaggeration: float = 3.0, hidden: set[str] = frozenset(), opacity: float = .85,
           explode: float = 0.0, dark: bool = False):
    """``explode`` pulls the units apart by that many metres each, to look between them."""
    import plotly.graph_objects as go
    fig = go.Figure()
    xy = g.xy
    x0, y0 = xy.min(axis=0)
    x, y = xy[:, 0] - x0, xy[:, 1] - y0  # large coordinates lose precision on the graphics card
    if g.triangles is not None:
        hull = _border(g.triangles)
        for k, u in enumerate(g.units):
            if u.id in hidden:
                continue
            top = g.bases[:, k - 1] if k else g.z
            low = g.bases[:, k]
            n, shift = len(x), -explode * k
            faces = []
            for tri in g.triangles:
                if (top[tri] - low[tri]).max() <= 1e-6:
                    continue
                faces += [tuple(tri), tuple(tri + n)]
            for a, b in hull:
                if max(top[a] - low[a], top[b] - low[b]) > 1e-6:
                    faces += [(a, b, b + n), (a, b + n, a + n)]
            if not faces:
                continue
            i, j, m = np.array(faces).T
            fig.add_trace(go.Mesh3d(x=np.r_[x, x], y=np.r_[y, y], z=np.r_[top, low] + shift, i=i, j=j, k=m,
                                    color=u.colour, opacity=opacity, flatshading=True, name=u.name, showlegend=True,
                                    hovertemplate=f"{u.name}<br>%{{z:.2f}} m NHN<extra></extra>",
                                    lighting=dict(ambient=.75, diffuse=.5, specular=.05)))
    colour = {u.id: u.colour for u in g.units}
    name = {u.id: u.name for u in g.units}
    for h, hx, hy in zip(g.holes, x, y):
        for la, top in zip(h.layers, h.tops()):
            fig.add_trace(go.Scatter3d(x=[hx, hx], y=[hy, hy], z=[h.z - top, h.z - la.bottom], mode="lines",
                                       line=dict(color=colour[la.unit], width=12), showlegend=False,
                                       hovertemplate=f"{h.name}<br>{name[la.unit]}<br>{num(top)}–{num(la.bottom)} m"
                                                     "<extra></extra>"))
    ink = "#e2e8f0" if dark else "#1c2430"
    fig.add_trace(go.Scatter3d(x=x, y=y, z=g.z, mode="markers+text", text=[h.name for h in g.holes],
                               textposition="top center", marker=dict(size=3, color=ink), textfont=dict(color=ink),
                               showlegend=False, hoverinfo="skip"))
    wet = [(hx, hy, h.z - h.water_level) for h, hx, hy in zip(g.holes, x, y) if h.water_level is not None]
    if wet:
        fig.add_trace(go.Scatter3d(x=[w[0] for w in wet], y=[w[1] for w in wet], z=[w[2] for w in wet], mode="markers",
                                   marker=dict(size=5, color="#1f6fb5", symbol="diamond"), name=t("Grundwasser"),
                                   hovertemplate="%{z:.2f} m NHN<extra></extra>"))
    span = [max(np.ptp(x), 1.0), max(np.ptp(y), 1.0), max(float(g.z.max() - g.bases.min()), .5) * exaggeration]
    big = max(span[:2])
    far = max(1.0, (span[2] / big * 1.4 / .75) ** .55)  # a tall model needs more distance
    grid = dict(gridcolor="#475569" if dark else "#cbd5e1", backgroundcolor="rgba(0,0,0,0)", color=ink)
    fig.update_layout(height=640, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=ink), legend=dict(x=0, y=1, bgcolor="rgba(0,0,0,0)"), uirevision="model",
                      scene=dict(xaxis=dict(title=f"x − {x0:.0f} [m]", **grid), yaxis=dict(title=f"y − {y0:.0f} [m]", **grid),
                                 zaxis=dict(title="m NHN", **grid), aspectmode="manual",
                                 aspectratio=dict(x=span[0] / big * 1.4, y=span[1] / big * 1.4,
                                                  z=max(.08, span[2] / big * 1.4)),
                                 camera=dict(eye=dict(x=1.35 * far, y=-1.7 * far, z=.95 * far))))
    return fig


def exaggeration(g: Ground) -> float:
    """A start value that makes the model about half as high as it is wide."""
    wide, high = max(np.ptp(g.xy, axis=0).max(), 1.0), max(float(g.z.max() - g.bases.min()), .5)
    return float(min(20.0, max(1.0, round(wide / high))))


def _border(triangles) -> list[tuple[int, int]]:
    """Edges that belong to one triangle only."""
    count: dict[tuple[int, int], int] = {}
    for tri in triangles:
        for i in range(3):
            e = tuple(sorted((int(tri[i]), int(tri[i - 1]))))
            count[e] = count.get(e, 0) + 1
    return [e for e, n in count.items() if n == 1]
