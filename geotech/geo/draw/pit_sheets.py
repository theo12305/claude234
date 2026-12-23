"""System drawings for excavations: uplift, hydraulic heave, dewatering. No Streamlit."""
from __future__ import annotations

from geo.calc import dewatering as dewatering_calc
from geo.calc import heave as heave_calc
from geo.calc import uplift
from geo.calc.trace import Soil
from geo.draw.calc_sheets import CONC, RED, _arrow, _dim, _ground
from geo.draw.scene import BLUE, INK, Scene
from geo.i18n import num, t


def _level(s: Scene, x0: float, x1: float, y: float, text: str, anchor: str = "start") -> None:
    s.line(x0, y, x1, y, .35, BLUE)
    s.poly([(x0 + 2, y - 2.1), (x0 + 4.4, y - 2.1), (x0 + 3.2, y)], fill=BLUE, colour=None)
    s.text(x0 + 6 if anchor == "start" else x1, y - .8, text, 2, colour=BLUE, anchor=anchor)


def _pressure(s: Scene, x0: float, x1: float, y: float, text: str, n: int = 9) -> None:
    for i in range(n):
        x = x0 + (x1 - x0) * (i + .5) / n
        _arrow(s, x, y + 7, x, y + .3, BLUE, .3)
    s.text((x0 + x1) / 2, y + 10, text, 2.3, anchor="middle", colour=BLUE, bold=True)


def uplift_layer(layers: list[Soil], pit: float, base: float, head: float, flood: float = 0.0, r: uplift.Result | None = None) -> Scene:
    s = Scene(190, 120)
    top = min(0.0, head) - .6
    depth = min(max(base * 1.3, base + 1.5), max(layers[-1].bottom, base + .5))
    k = 92 / (depth - top)

    def py(z):
        return 16 + (z - top) * k
    _ground(s, layers, 8, 118, py, depth, None, 122)
    s.poly([(30, py(0) - .4), (30, py(pit)), (88, py(pit)), (88, py(0) - .4)], fill="#ffffff", colour=None)
    s.poly([(30, py(0)), (30, py(pit)), (88, py(pit)), (88, py(0))], closed=False, width=.5)
    if flood:
        s.rect(30.3, py(pit - flood), 57.4, flood * k - .3, fill="#cfe5f7", colour=None), _level(s, 30, 88, py(pit - flood), "")
    s.line(8, py(base), 118, py(base), .5, INK)
    s.rect(101, py(head) - 1.5, 3, py(base) - py(head) + 5, fill="#ffffff", width=.25)
    s.rect(101.2, py(head), 2.6, py(base) - py(head) + 3.3, fill="#9cc8ec", colour=None)
    s.text(105, py(head) + .8, t("Druckspiegel"), 2, colour=BLUE), s.text(105, py(head) + 3.6, f"{num(head)} m", 2, colour=BLUE)
    s.text(59, py(pit) - 1.2 - flood * k, f"{t('Baugrubensohle')} {num(pit)} m", 2.2, anchor="middle")
    _pressure(s, 32, 86, py(base), f"u = {num(r.figure['u'], 1)} kN/m²" if r else "u")
    if r:
        s.text(59, (py(pit) + py(base)) / 2 + 1, f"G = {num(r.figure['g'], 1)} kN/m²", 2.4, bold=True, anchor="middle")
        s.text(182, 7, f"μ = {num(r.checks[0].mu)}", 3.4, bold=True, anchor="end", colour=RED)
    s.text(8, 7, t("Auftrieb der Baugrubensohle"), 2.8, bold=True)
    return s


def uplift_box(layers: list[Soil], water: float, a: float, b: float, depth: float, weight: float, r: uplift.Result | None = None) -> Scene:
    s = Scene(190, 120)
    end = min(depth * 1.35 + .5, max(layers[-1].bottom, depth + .3))
    k = min(88 / (end + .8), 70 / b)

    def py(z):
        return 20 + (z + .8) * k
    _ground(s, layers, 8, 118, py, end, water, 122)
    x0, x1 = 63 - b / 2 * k, 63 + b / 2 * k
    wall = max(1.4, min(.35 * k, 4))
    s.rect(x0, py(-.3), x1 - x0, py(depth) - py(-.3), fill=CONC, width=.45)
    s.rect(x0 + wall, py(-.3) - .3, x1 - x0 - 2 * wall, py(depth) - py(-.3) - wall + .3, fill="#ffffff", colour=None)
    s.poly([(x0 + wall, py(-.3)), (x0 + wall, py(depth) - wall), (x1 - wall, py(depth) - wall), (x1 - wall, py(-.3))], closed=False, width=.3)
    _arrow(s, 63, py(depth * .3), 63, py(depth * .3) + 9)
    s.text(65, py(depth * .3) + 5, f"G = {num(weight, 0)} kN", 2.3, bold=True, colour=RED)
    if depth > water:
        _pressure(s, x0, x1, py(depth), f"A = {num(r.figure['force'], 0)} kN" if r else "A")
    if r and r.figure["shear"]:
        for x in (x0 - 1.6, x1 + 1.6):
            _arrow(s, x, py(depth * .35), x, py(depth * .75))
        s.text(x1 + 3, py(depth * .6), f"T = {num(r.figure['shear'], 0)} kN", 2, colour=RED)
    _dim(s, x0, x1, 14, f"b = {num(b)} m, a = {num(a)} m")
    if r:
        s.text(182, 7, f"μ = {num(r.checks[0].mu)}", 3.4, bold=True, anchor="end", colour=RED)
    s.text(8, 7, t("Auftrieb des Bauwerks"), 2.8, bold=True)
    return s


def heave(layers: list[Soil], outside: float, pit: float, inside: float, toe: float, width: float | None, base: float | None = None,
          r: heave_calc.Result | None = None) -> Scene:
    s = Scene(190, 128)
    t_in = toe - pit
    half = width / 2 if width else 2.2 * t_in
    end = min(toe + 1.1 * t_in, base if base is not None else 1e9)
    show = min(half, 2.6 * t_in)
    out = max(1.6 * t_in, .8 * toe)
    k = min(100 / (end + .5), 110 / (out + show))
    x_wall = 8 + out * k

    def px(x):
        return x_wall + x * k

    def py(z):
        return 18 + z * k
    _ground(s, layers, 8, px(show), py, end, None, 126)
    s.rect(px(0), py(0) - .4, show * k + .3, pit * k + .4, fill="#ffffff", colour=None)
    s.line(px(0), py(pit), px(show), py(pit), .5)
    if r:
        z, wide, *_ = r.figure["body"]
        s.rect(px(0), py(pit), wide * k, (z - pit) * k, fill="#f7b267", width=.25)
        f, dh = r.flow, inside - outside
        import numpy as np
        ys = f.y + outside
        n = 10
        levels = [dh * i / n for i in range(1, n)]
        for name, mask, rows, at in (("out", f.x < 0, ys <= toe + 1e-6, .5), ("in", f.x > 0, (ys >= inside - 1e-6) & (ys <= toe + 1e-6), .85),
                                     ("below", np.ones(len(f.x), bool), ys >= toe - 1e-6, .7)):
            cols = mask & (f.x > -out * 1.6) & (f.x < show * 1.6)
            rr = rows & (ys < end * 1.6 + 1)
            if cols.sum() < 2 or rr.sum() < 2:
                continue
            _clipped(s, px, py, f.x[cols], ys[rr], f.head[cols][:, rr].T, levels, at, (8, py(0), px(show), py(end)), name != "below")
    s.rect(px(0) - .7, py(0) - 3, 1.4, toe * k + 3, fill="#475569", colour=None)
    if width and show >= half - 1e-9:
        s.line(px(half), py(pit) - 10, px(half), py(end), .2, INK, dash=(3, 1))
        s.text(px(half) - 1, py(pit) - 7, t("Achse"), 2, anchor="end")
    _level(s, 8, px(0) - .7, py(outside), f"{num(outside)} m"), _level(s, px(0) + .7, px(show), py(inside), "")
    s.text(px(show) - 1, py(pit) - 2.8, f"{t('Baugrubensohle')} {num(pit)} m", 2, anchor="end")
    s.text(px(0) + 2, py(toe) + 3, f"{t('Wandfuß')} {num(toe)} m", 2, bold=True)
    if base is not None:
        s.rect(8, py(base), px(show) - 8, 2, fill="#334155", colour=None), s.text(126, py(base) + 1.6, t("dichte Schicht"), 2)
    s.text(8, 7, t("Hydraulischer Grundbruch"), 2.8, bold=True)
    s.text(8, 11.5, t("Potentiallinien: Standrohrspiegelhöhe über dem Innenwasserstand [m]"), 2, colour=BLUE)
    if r:
        s.text(182, 7, f"μ = {num(max(c.mu for c in r.checks))}", 3.4, bold=True, anchor="end", colour=RED)
    return s


def _clipped(s: Scene, px, py, xs, ys, z, levels, at, box, labels) -> None:
    """Isolines cut at a box: drawn on a scene of their own, pieces outside are dropped."""
    from geo.draw.plot import isolines
    own = Scene(s.w, s.h)
    isolines(own, px, py, xs, ys, z, levels, BLUE, 2, at, 1 if labels else 0, box)
    x0, y0, x1, y1 = box
    for op in own.ops:
        if op[0] != "poly" or op[6]:
            s.ops.append(op)
            continue
        piece: list = []
        for x, y in op[1] + [(-1e9, 0)]:
            if x0 <= x <= x1 and y0 <= y <= y1:
                piece.append((x, y))
            else:
                if len(piece) > 1:
                    s.poly(piece, closed=False, width=op[3], colour=op[4])
                piece = []


def dewatering(length: float, width: float, target: float, n: int, offset: float, r: dewatering_calc.Result | None = None) -> Scene:
    from geo.draw.plot import frame, isolines
    s = Scene(190, 128)
    wells = r.wells if r else dewatering_calc.well_positions(length, width, n, offset)
    half = max(length, width) / 2 + offset + 10
    if r and r.grid:
        half = float(r.grid[0][-1])
    px, py = frame(s, 20, 18, 98, 98, (-half, half), (-half, half), t("Grundriss mit Absenkung [m]"), "x [m]", "y [m]")
    s.rect(px(-length / 2), py(width / 2), length * 98 / (2 * half), width * 98 / (2 * half), fill="#e8eef5", width=.45)
    if r and r.grid:
        from geo.draw.plot import ticks
        import numpy as np
        xs, ys, z = r.grid
        top = float(np.nanpercentile(z, 99))
        low = float(np.nanmin(z))
        isolines(s, px, py, xs, ys, z, [v for v in ticks(low, top, 9) if v > 0], BLUE, 2, .62, 1, (20, 18, 118, 116))
    for x, y in wells:
        s.circle(px(x), py(y), .9, fill=BLUE, colour=None)
    s.text(8, 7, f"{t('Wasserhaltung')}: {num(length)} × {num(width)} m, {n} {t('Brunnen')}, {t('Absenkziel')} {num(target)} m", 2.8, bold=True)
    if not r:
        return s
    s.text(182, 7, f"Q = {num(r.q, 1)} l/s", 3.4, bold=True, anchor="end", colour=RED)
    if r.settlement:
        x1 = max(x for x, *_ in r.settlement)
        sd = [v for _, v, _ in r.settlement]
        px, py = frame(s, 136, 22, 46, 34, (0, x1), (0, max(sd) * 1.1 or 1), t("Absenkung [m]"), t("Abstand vom Brunnenring [m]"), "", down=True)
        s.poly([(px(x), py(v)) for x, v, _ in r.settlement], closed=False, width=.5, colour=BLUE)
        if r.settlement[0][2] is not None:
            sets = [c for *_, c in r.settlement]
            px, py = frame(s, 136, 76, 46, 34, (0, x1), (0, max(sets) * 1.1 or 1), t("Setzung [cm]"), t("Abstand vom Brunnenring [m]"), "", down=True)
            s.poly([(px(x), py(v)) for x, _, v in r.settlement], closed=False, width=.5, colour=RED)
    return s
