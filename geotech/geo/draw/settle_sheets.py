"""Drawings: settlement contours of several footings, consolidation with drains and settlement curve. No Streamlit."""
from __future__ import annotations

import numpy as np

from geo.calc import consolidation, group
from geo.calc.trace import Soil
from geo.draw.calc_sheets import CONC, RED, _arrow, _dim, _ground
from geo.draw.plot import TEAL, curve, frame, isolines, ticks
from geo.draw.scene import BLUE, GREY, INK, Scene
from geo.i18n import num, t


def plan(footings: list[group.Footing], r: group.Result | None = None) -> Scene:
    """Plan of the footings with contours and the section through the one that settles most."""
    if r and r.grid:
        xs, ys, z = r.grid
        xr, yr = (xs[0], xs[-1]), (ys[0], ys[-1])
    else:
        xr = min(f.x - f.b for f in footings) - 1, max(f.x + f.b for f in footings) + 1
        yr = min(f.y - f.a for f in footings) - 1, max(f.y + f.a for f in footings) + 1
    k = min(165 / (xr[1] - xr[0]), 95 / (yr[1] - yr[0]))
    w, h = (xr[1] - xr[0]) * k, (yr[1] - yr[0]) * k
    x0 = 18 + (165 - w) / 2
    s = Scene(190, 26 + h + (56 if r and r.grid else 6))
    s.text(8, 7, t("Setzung mehrerer Fundamente"), 2.8, bold=True)
    px, py = frame(s, x0, 18, w, h, xr, yr, t("Setzungsisolinien [cm], schlaffe Lasten") if r else t("Grundriss"), "x [m]", "y [m]",
                   xt=ticks(*xr, max(2, round(w / 16))), yt=ticks(*yr, max(2, round(h / 14))))
    for f in footings:
        s.rect(px(f.x - f.b / 2), py(f.y + f.a / 2), f.b * k, f.a * k, fill=CONC, width=.4)
    if r and r.grid:
        top = float(z.max())
        if top > 0:
            levels = [v for v in ticks(0, top, 8) if v > 0]
            low = [levels[0] / 5, levels[0] / 2.5] if levels else []
            isolines(s, px, py, xs, ys, z, low + levels, RED, 2, .62, 1, (x0, 18, x0 + w, 18 + h))
    half = {f.name: q for f, q in ((q.footing, q) for q in r.rows)} if r else {}
    for f in footings:
        q = half.get(f.name)
        label = f"{f.name}: {num(q.total)} cm" if q else f.name
        wide = len(label) * 1.35 + 1.5
        s.rect(px(f.x) - wide / 2, py(f.y) - 1.8, wide, 3.2, fill="#ffffff", colour=None)
        s.text(px(f.x), py(f.y) + .7, label, 2.1, anchor="middle", bold=True)
    if r and r.grid:
        worst = max(r.rows, key=lambda q: q.total).footing
        i = int(np.argmin(abs(ys - worst.y)))
        y0 = 18 + h + 17
        px, py = frame(s, x0, y0, w, 26, xr, (0, max(top, .01) * 1.12), t("Setzungsmulde bei y = {y} m [cm]", y=num(ys[i])), "x [m]", "", down=True,
                       xt=ticks(*xr, max(2, round(w / 16))))
        curve(s, px, py, xs, z[i], RED)
        s.text(182, 7, f"max s = {num(max(q.total for q in r.rows))} cm", 3.4, bold=True, anchor="end", colour=RED)
    return s


def consolidation_sheet(layers: list[Soil], water: float | None, strata: list, load: float, base: float, width: float | None, top: bool, bottom: bool,
                        drains: consolidation.Drains | None, r: consolidation.Result | None = None) -> Scene:
    s = Scene(190, 128)
    end = min(strata[-1].bottom * 1.25 + .3, max(layers[-1].bottom, strata[-1].bottom + .3))
    k = 78 / end

    def py(z):
        return 27 + z * k
    _ground(s, layers, 8, 66, py, end, water, 69)
    y0, y1 = py(strata[0].top), py(strata[-1].bottom)
    s.rect(8, y0, 58, y1 - y0, width=.6)
    if base:
        s.rect(16, py(0) - .4, 42, base * k + .4, fill="#ffffff", colour=None), s.line(16, py(base), 58, py(base), .4)
    for i in range(7):
        x = 16 + i * 7
        _arrow(s, x, py(base) - 7, x, py(base) - .4, width=.3)
    s.text(37, py(base) - 9, f"Δσ = {num(load, 1)} kN/m²" + (f", b = {num(width)} m" if width else ""), 2.3, bold=True, anchor="middle", colour=RED)
    if drains:
        tip = min(drains.depth, end)
        for i in range(6):
            x = 13 + i * 9.6
            s.line(x, py(base), x, py(tip), .7, BLUE)
        _dim(s, 13, 22.6, py(end) + 4, f"s = {num(drains.spacing)} m")
    for on, y, way in ((top, y0, -1), (bottom, y1, 1)):
        for x in (60, 63.5):
            if on:
                _arrow(s, x, y - way * 3.5, x, y + way * 2.5, BLUE, .4)
        if not on:
            s.rect(8, y - .7, 58, 1.4, fill="#334155", colour=None)
    s.text(8, 7, t("Setzung über die Zeit"), 2.8, bold=True)
    s.text(8, 11.5, t("Pfeile: Entwässerung, schwarzer Balken: undurchlässiger Rand"), 2, colour=GREY)
    if not r:
        return s
    s.text(182, 7, f"μ = {num(r.checks[0].mu)}", 3.4, bold=True, anchor="end", colour=RED)
    last = r.rows[-1][0]
    px, py = frame(s, 108, 22, 72, 44, (0, last), (0, r.final * 1.05), t("Setzung [cm]"), t("Zeit [d]"), "", down=True, xt=ticks(0, last, 5))
    if r.plain:
        curve(s, px, py, [d for d, *_ in r.rows], [v for *_, v in r.rows], GREY, .4, (2, 1))
        s.text(178, py(r.rows[-1][2]) - 1.2, t("ohne Dräns"), 2, anchor="end", colour=GREY)
    curve(s, px, py, [d for d, *_ in r.rows], [v for _, v, _ in r.rows], TEAL)
    s.line(px(r.wait), 22, px(r.wait), 66, .25, INK, dash=(2, 1))
    at = r.final * r.reached
    s.circle(px(r.wait), py(at), .9, fill=TEAL, colour=None)
    s.line(108, py(r.final), 180, py(r.final), .2, RED, dash=(1, 1))
    z = r.solver.z
    peak = float(r.solver.sigma.max())
    px, py = frame(s, 108, 80, 72, 34, (0, peak * 1.05), (z[0], z[-1]), t("Porenwasserüberdruck über die Tiefe"), "Δu [kN/m²]", "z [m]", down=True)
    curve(s, px, py, r.solver.sigma, z, GREY, .3, (2, 1))
    for days, colour in ((r.t50, "#7dd3c0"), (r.wait, TEAL)):
        if days < 1e7:
            curve(s, px, py, r.solver.excess(days, r.build), z, colour, .5)
    s.text(108, 126.8, t("gestrichelt: Last; hell: nach t50; dunkel: nach {d:.0f} d", d=r.wait), 2, colour=GREY)
    return s
