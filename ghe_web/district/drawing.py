"""Input drawings of the district heating network: the trench cross-section with flow and return pipe, and the
route from the heat plant to the house connections. No Streamlit."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402

from ghe_web.charts.palette import GROUND, INK, INK_MUTED, PIPE_DOWN, PIPE_UP  # noqa: E402
from ghe_web.district import network  # noqa: E402
from ghe_web.i18n import fmt, t  # noqa: E402

INSULATION = "#f4d35e"
JACKET = "#334155"


def trench(v: dict, net: network.Network) -> plt.Figure:
    """Cross-section of the trench at the network inlet, to scale."""
    p = net.inlet.pipe
    r_j, gap, cover = p.d_jacket / 2, v["dh_gap_m"], v["dh_cover_m"]
    width = 2 * p.d_jacket + gap + 0.9
    depth = cover + p.d_jacket + 0.25
    fig, ax = plt.subplots(figsize=(4.0, 3.2))
    ax.add_patch(Rectangle((-width / 2 - 0.4, -depth - 0.2), width + 0.8, depth + 0.2, facecolor=GROUND,
                           edgecolor="none"))
    ax.plot([-width / 2 - 0.4, width / 2 + 0.4], [0, 0], color=INK, linewidth=1.4)
    ax.plot([-width / 2, -width / 2, width / 2, width / 2], [0, -depth, -depth, 0], color=INK_MUTED, linewidth=0.8,
            linestyle="--")
    y = -cover - r_j
    for x, colour, name in ((-(r_j + gap / 2), PIPE_DOWN, t("Flow")), (r_j + gap / 2, PIPE_UP, t("Return"))):
        ax.add_patch(Circle((x, y), r_j, facecolor=JACKET, edgecolor="none"))
        ax.add_patch(Circle((x, y), r_j - 0.006, facecolor=INSULATION, edgecolor="none"))
        ax.add_patch(Circle((x, y), p.d_out / 2, facecolor=colour, edgecolor="none"))
        side = -1 if x < 0 else 1  # names on the outer side of each pipe, so long words never meet
        ax.text(x + side * (r_j + 0.03), y, name, ha="right" if side < 0 else "left", va="center", fontsize=8.5,
                color=colour)
    # depth of cover
    xd = width / 2 + 0.2
    ax.annotate("", (xd, 0), (xd, -cover), arrowprops=dict(arrowstyle="<->", color=INK, linewidth=0.8))
    ax.text(xd + 0.04, -cover / 2, fmt("{c:.2f} m", c=cover), va="center", fontsize=8.5)
    ax.text(0, 0.04, fmt(t("DN {dn} at the inlet, jacket {d:.0f} mm"), dn=p.dn, d=p.d_jacket * 1000), ha="center",
            va="bottom", fontsize=8.5)
    ax.text(-width / 2 - 0.35, -depth - 0.12, fmt(t("Soil {k:.1f} W/(m·K), {tg:.1f} °C"), k=v["dh_k_soil"],
                                                  tg=v["dh_T_ground"]), fontsize=8, color=INK_MUTED)
    ax.set_xlim(-width / 2 - 0.4, width / 2 + 0.75)
    ax.set_ylim(-depth - 0.2, 0.25)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig


def route(v: dict, net: network.Network) -> plt.Figure:
    """The route as a line from the heat plant, the house connections spread along it, labelled with the pipe size."""
    n = len(net.segments)
    shown = min(n, 12)  # at most 12 houses drawn; the label says how many there are
    fig, ax = plt.subplots(figsize=(6.4, 2.1))
    ax.add_patch(Rectangle((-1.3, -0.35), 1.2, 0.7, facecolor=PIPE_DOWN, edgecolor="none"))
    ax.text(-0.7, 0, t("Plant"), ha="center", va="center", color="white", fontsize=7, fontweight="bold")
    last, last_x = None, -9.0
    for i in range(shown):
        seg = net.segments[round(i * (n - 1) / max(shown - 1, 1))]
        x0, x1 = i, i + 1
        ax.plot([x0 - (0.1 if i == 0 else 0), x1], [0.05, 0.05], color=PIPE_DOWN, linewidth=1 + seg.pipe.dn / 40)
        ax.plot([x0 - (0.1 if i == 0 else 0), x1], [-0.05, -0.05], color=PIPE_UP, linewidth=1 + seg.pipe.dn / 40)
        if seg.pipe.dn != last and x0 - last_x >= 1.6:  # a label where the pipe changes, never two side by side
            ax.text(x0 + 0.05, 0.22, f"DN {seg.pipe.dn}", fontsize=8, color=INK)
            last, last_x = seg.pipe.dn, x0
        hx = x1 - 0.3
        ax.plot([hx, hx], [-0.05, -0.55], color=INK_MUTED, linewidth=0.9)
        ax.add_patch(Rectangle((hx - 0.17, -0.95), 0.34, 0.4, facecolor="#94a3b8", edgecolor="none"))
        ax.add_patch(plt.Polygon([(hx - 0.22, -0.55), (hx, -0.38), (hx + 0.22, -0.55)], facecolor="#64748b"))
    ax.text(shown / 2, -1.25, fmt(t("{n} house connections, {route:,.0f} m route + {service:,.0f} m connections"),
                                  n=n, route=net.route_m, service=net.trench_m - net.route_m), ha="center",
            fontsize=8.5, color=INK_MUTED)
    ax.set_xlim(-1.4, shown + 0.2)
    ax.set_ylim(-1.45, 0.5)
    ax.axis("off")
    return fig
