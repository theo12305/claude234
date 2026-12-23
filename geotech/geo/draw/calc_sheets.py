"""System drawings of the calculations: footing, slope, retaining wall and bored pile in their ground. No Streamlit."""
from __future__ import annotations

import math

from geo.calc import footing, pile, slope, wall
from geo.calc.trace import Soil
from geo.draw.scene import BLUE, GREY, INK, Scene
from geo.draw.sheets import lighten
from geo.i18n import num, t

RED, CONC = "#c2410c", "#cfd4da"


WALLS = {"winkel": "Winkelstützwand", "gewicht": "Schwergewichtswand", "gabione": "Gabionenwand", "unterfangung": "Unterfangung"}


def _arrow(s: Scene, x0, y0, x1, y1, colour=RED, width=.45) -> None:
    s.line(x0, y0, x1, y1, width, colour)
    a = math.atan2(y1 - y0, x1 - x0)
    s.poly([(x1, y1)] + [(x1 - 2.4 * math.cos(a + v), y1 - 2.4 * math.sin(a + v)) for v in (.38, -.38)], fill=colour, colour=None)


def _values(la: Soil) -> str:
    out = [f"γ/γ' {num(la.gamma, 1)}/{num(la.gamma_sub, 1)}"]
    if la.phi is not None:
        out.append(f"φ' {num(la.phi, 1)}°")
    if la.c:
        out.append(f"c' {num(la.c, 1)}")
    if la.cohesive and la.cu is not None:
        out.append(f"cu {num(la.cu, 0)}")
    return " · ".join(out)


def _ground(s: Scene, layers: list[Soil], x0: float, x1: float, py, z1: float, water: float | None, label_x: float) -> None:
    """Horizontal layers from ground level down to the depth z1 with their names and values."""
    last = -9.0
    for la in layers:
        if la.top >= z1:
            break
        y0, y1 = py(la.top), py(min(la.bottom, z1))
        s.rect(x0, y0, x1 - x0, y1 - y0, fill=lighten(la.colour, .55), colour=None)
        s.line(x0, y1, x1, y1, .15, GREY, dash=(2, 1))
        y = max((y0 + y1) / 2 - 1, last + 6.4, y0 + 2.4)
        last = y
        s.text(label_x, y, la.name, 2.3, bold=True)
        s.text(label_x, y + 2.9, _values(la), 1.9, colour=GREY)
    s.line(x0, py(0), x1, py(0), .5)
    if water is not None and water < z1:
        s.line(x0, py(water), x1, py(water), .3, BLUE, dash=(3, 1))
        s.poly([(x0 + 4, py(water) - 2.1), (x0 + 6.4, py(water) - 2.1), (x0 + 5.2, py(water))], fill=BLUE, colour=None)
        s.text(x0 + 7.4, py(water) - .6, f"GW {num(water)} m", 1.9, colour=BLUE)


def _dim(s: Scene, x0, x1, y, text) -> None:
    s.line(x0, y, x1, y, .15)
    for x in (x0, x1):
        s.line(x - .8, y + .8, x + .8, y - .8, .25)
    s.text((x0 + x1) / 2, y - .8, text, 2.1, anchor="middle")


def footing_sheet(layers: list[Soil], water: float | None, a: float | None, b: float, d: float, height: float,
                  g: footing.Loads, q: footing.Loads, r: footing.Result | None = None) -> Scene:
    s = Scene(190, 120)
    fig = r.figure if r else []
    reach = max((x for x, _ in fig), default=2.5 * b)
    depth = max([d + max((z for _, z in fig), default=2 * b), d + 1.5 * b]
                + ([min(r.settlement.limit, d + 4 * b)] if r and r.settlement else []))
    depth = min(depth * 1.08, max(layers[-1].bottom, d + b))
    k = min(84 / depth, 125 / (reach + 1.6 * b))
    cx, top = 12 + b * 1.1 * k, 28.0

    def py(z):
        return top + z * k
    right = min(150.0, max(cx + (reach + .3 * b) * k, 105.0))
    _ground(s, layers, 8, right, py, depth, water, right + 3)
    x0, x1 = cx - b / 2 * k, cx + b / 2 * k
    if d > height:  # open above the footing
        s.rect(x0, py(0) - .3, x1 - x0, (d - height) * k + .3, fill="#ffffff", colour=None)
        s.poly([(x0, py(0)), (x0, py(d)), (x1, py(d)), (x1, py(0))], closed=False, width=.15, colour=GREY)
    s.rect(x0, py(d - height), x1 - x0, height * k, fill=CONC, width=.4)
    if fig:
        be = r.b_eff
        s.poly([(cx - be / 2 * k + x * k, py(d + z)) for x, z in fig], closed=False, width=.35, colour=RED, dash=(2, 1))
    if r and r.settlement and r.settlement.rows:
        peak = r.settlement.sigma1
        pts = [(cx, py(d))]
        n = 40
        for i in range(n + 1):
            z = (r.settlement.limit - d) * i / n
            add = peak * footing.point_stress(100 * b if a is None else a, b, z)
            if d + z <= depth:
                pts.append((cx - add / peak * min(b * k * .9, 26), py(d + z)))
        pts.append((cx, pts[-1][1]))
        s.poly(pts, fill="#dbeafe", width=.15, colour=BLUE)
        s.text(cx + 1, min(py(r.settlement.limit), py(depth)) - .8, f"Δσz, z_g = {num(r.settlement.limit)} m", 1.9, colour=BLUE)
    _arrow(s, cx, py(d - height) - 15, cx, py(d - height) - .4)
    s.text(cx + 1.8, py(d - height) - 9, f"V = {num(g.v, 0)} + {num(q.v, 0)}", 2.2, colour=RED)
    if g.hx or q.hx:
        _arrow(s, x0 - 12, py(d - height), x0 - .5, py(d - height))
        s.text(x0 - 1, py(d - height) - 1.4, f"Hx = {num(g.hx, 0)} + {num(q.hx, 0)}", 2, anchor="end", colour=RED)
    _dim(s, x0, x1, py(d) + 4.4, f"b = {num(b)} m")
    s.text(8, 6, f"{t('Streifenfundament') if a is None else t('Einzelfundament')}  "
                 f"{'' if a is None else 'a = ' + num(a) + ' m, '}b = {num(b)} m, d = {num(d)} m", 2.8, bold=True)
    s.text(8, 10, t("Lasten ständig + veränderlich, charakteristisch"), 2, colour=GREY)
    return s


def slope_sheet(m: slope.Model, r=None, line=None) -> Scene:
    """``r``: result with a slip circle or a slip line. ``line``: given slip line before the calculation."""
    xs, zs = [p[0] for p in m.surface], [p[1] for p in m.surface]
    low = min(z for _, base in m.layers for _, z in base)
    line = getattr(r, "line", None) or line
    if r and not line:
        xc, zc, rad, x1, x2 = r.circle
        low_show = max(low, min(zc - rad - .15 * (max(zs) - min(zs)), min(zs)))
    else:
        low_show = max(low, min(zs) - max(1.5 * (max(zs) - min(zs)), .15 * (xs[-1] - xs[0])))
    if line:
        low_show = max(low, min(low_show, min(z for _, z in line) - .5))
    k = min(170 / (xs[-1] - xs[0]), 92 / (max(zs) - low_show))
    left = (190 - (xs[-1] - xs[0]) * k) / 2
    height = 26 + (max(zs) - low_show) * k + 8 + 6.4 * math.ceil(len(m.layers) / 2)
    s = Scene(190, height)

    def pt(x, z):
        return left + (x - xs[0]) * k, 24 + (max(zs) - z) * k

    def at(line, x):
        for (x0, z0), (x1_, z1) in zip(line, line[1:]):
            if x0 <= x <= x1_:
                return z0 + (z1 - z0) * (x - x0) / (x1_ - x0)
        return line[0][1] if x < line[0][0] else line[-1][1]
    grid = sorted({xs[0] + (xs[-1] - xs[0]) * i / 240 for i in range(241)} | set(xs)
                  | {x for _, base in m.layers for x, _ in base if xs[0] <= x <= xs[-1]})
    upper = [at(m.surface, x) for x in grid]
    for la, base in m.layers:
        lower = [max(min(at(sorted(base), x), u), low_show) for x, u in zip(grid, upper)]
        s.poly([pt(x, max(z, low_show)) for x, z in zip(grid, upper)] + [pt(x, z) for x, z in zip(grid[::-1], lower[::-1])],
               fill=lighten(la.colour, .5), colour=None)
        s.poly([pt(x, z) for x, z in zip(grid, lower)], closed=False, width=.15, colour=GREY, dash=(2, 1))
        upper = lower
    s.poly([pt(x, z) for x, z in m.surface], closed=False, width=.5)
    way = -1 if m.flip else 1
    if m.lake is not None:
        wet = [x for x in grid if way * x < m.shore]
        if m.shore < math.inf:
            wet = sorted([*wet, way * m.shore])
        s.poly([pt(x, m.lake) for x in (wet[0], wet[-1])] + [pt(x, at(m.surface, x)) for x in wet[::-1]], fill="#cfe5f5", colour=None)
        s.line(*pt(wet[0], m.lake), *pt(wet[-1], m.lake), .4, BLUE)
        s.text(pt(wet[0], 0)[0] + 2 if way > 0 else pt(wet[-1], 0)[0] - 2, pt(0, m.lake)[1] - 1.2, t("Freies Wasser") + f" {num(m.lake)} m", 2,
               anchor="start" if way > 0 else "end", colour=BLUE)
        s.poly([pt(x, z) for x, z in m.surface], closed=False, width=.5)
    if m.water or m.lake is not None:
        level = {x: max(at(sorted(m.water), x) if m.water else -math.inf, -math.inf if m.lake is None else m.lake) for x in grid}
        s.poly([pt(x, max(low_show, min(level[x], at(m.surface, x)))) for x in grid if way * x >= m.shore], closed=False, width=.3, colour=BLUE, dash=(3, 1))
    for o in m.loads:
        n = max(2, round((o.x1 - o.x0) * k / 5))
        for i in range(n + 1):
            x = o.x0 + (o.x1 - o.x0) * i / n
            if xs[0] <= x <= xs[-1]:
                px, py = pt(x, at(m.surface, x))
                _arrow(s, px, py - 6, px, py - .3, width=.25)
        px, py = pt((o.x0 + o.x1) / 2, at(m.surface, (o.x0 + o.x1) / 2))
        s.text(px, py - 7.2, f"{num(o.p, 1)} kN/m² ({'g' if o.permanent else 'q'})", 2, anchor="middle", colour=RED)
    for hx, hz, tx, tz, *_ in m.bars:
        s.line(*pt(way * hx, hz), *pt(way * tx, tz), .55, INK)
        s.circle(*pt(way * hx, hz), .8, fill=INK, colour=None)
    if line:
        s.poly([pt(x, z) for x, z in line], closed=False, width=.55, colour=RED)
    if r and not line:
        a0, a1 = (math.asin(max(-1, min(1, (v - xc) / rad))) for v in (x1, x2))
        s.poly([pt(xc + rad * math.sin(a0 + (a1 - a0) * i / 60), zc - rad * math.cos(a0 + (a1 - a0) * i / 60)) for i in range(61)],
               closed=False, width=.55, colour=RED)
    if r:
        s.text(182, 6, f"μ = {num(r.checks[0].mu, 3)}", 3.4, bold=True, anchor="end", colour=RED)
    s.text(8, 6, t("Böschung, Gleitlinie") if line else t("Böschung, maßgebender Gleitkreis") if r else t("Böschung"), 2.8, bold=True)
    y = 24 + (max(zs) - low_show) * k + 6
    for i, (la, _) in enumerate(m.layers):
        lx, ly = 8 + (i % 2) * 90, y + (i // 2) * 6.4
        s.rect(lx, ly, 6, 4, fill=lighten(la.colour, .5))
        s.text(lx + 8, ly + 1.8, la.name, 2.1, bold=True)
        s.text(lx + 8, ly + 4.4, _values(la), 1.8, colour=GREY)
    return s


def wall_sheet(w: wall.Wall, front: float, p: float, water_back: float, water_front: float, r: wall.Result | None = None,
               names: tuple[str, str] = ("", "")) -> Scene:
    s = Scene(190, 125)
    behind = max(w.height * .9, 2.0)
    rise = math.tan(math.radians(w.beta)) * (w.heel + behind)
    k = min((70 if w.kind == "unterfangung" else 88) / (w.height + rise + .8), 105 / (w.width + behind + 1.4))
    left, foot = 14 + 1.4 * k, 112 - .8 * k

    def pt(x, y):  # x from the front edge, y down from the top of the wall
        return left + x * k, foot - (w.height - y) * k
    slope_ = math.tan(math.radians(w.beta))
    back_x = w.width - w.heel
    end = w.width + behind
    s.poly([pt(back_x, 0), pt(end, -(end - back_x) * slope_), pt(end, w.height), pt(back_x, w.height)], fill="#f3e3c3", colour=None)
    s.poly([pt(-1.4, w.height - front), pt(back_x, w.height - front), pt(back_x, w.height), pt(end, w.height),
            pt(end, w.height + .8), pt(-1.4, w.height + .8)], fill="#e9dcc6", colour=None)
    s.poly([pt(x, y) for x, y in w.outline()], fill=CONC, width=.45)
    s.poly([pt(back_x, 0), pt(end, -(end - back_x) * slope_)], closed=False, width=.5)
    out = w.outline()
    face = min(x0 + (x1 - x0) * (w.height - front - y0) / (y1 - y0) for (x0, y0), (x1, y1) in zip(out, out[1:] + out[:1])
               if min(y0, y1) <= w.height - front <= max(y0, y1) and y0 != y1) if w.kind != "winkel" else w.toe
    for i, wide in enumerate(w.courses[:-1]):
        x0, y = (w.width - w.courses[i + 1], (i + 1) * w.course) if w.stepped == "front" else (0.0, (i + 1) * w.course)
        s.line(*pt(x0, y), *pt(x0 + w.courses[i + 1], y), .25)
    if w.kind == "unterfangung":      # the old foundation and wall
        s.rect(pt(0, 0)[0], pt(0, 0)[1] - 6, w.width * k, 6, fill="#e2e8f0", width=.3)
        s.rect(pt(w.width * .25, 0)[0], pt(0, 0)[1] - 13, w.width * .5 * k, 7, fill="#e2e8f0", width=.3)
        _arrow(s, pt(w.top[2], 0)[0], pt(0, 0)[1] - 22, pt(w.top[2], 0)[0], pt(0, 0)[1] - 13.4)
        s.text(pt(w.top[2], 0)[0] + 1.6, pt(0, 0)[1] - 18, f"V = {num(w.top[0], 0)} + {num(w.top[1], 0)} kN/m", 2.1, colour=RED)
    s.poly([pt(-1.4, w.height - front), pt(face, w.height - front)],
           closed=False, width=.5)
    if water_back > 0:
        s.line(*pt(back_x, w.height - water_back), *pt(end, w.height - water_back), .3, BLUE, dash=(3, 1))
        s.text(pt(end, 0)[0] - 1, pt(0, w.height - water_back)[1] - .8, "GW", 1.9, anchor="end", colour=BLUE)
    if water_front > 0:
        s.line(*pt(-1.4, w.height - water_front), *pt(0, w.height - water_front), .3, BLUE, dash=(3, 1))
    if p:
        for i in range(8):
            x = back_x + (end - back_x) * (i + .5) / 8
            px, py = pt(x, -(x - back_x) * slope_)
            _arrow(s, px, py - 6, px, py - .3, width=.25)
        px, py = pt((back_x + end) / 2, -(end - back_x) / 2 * slope_)
        s.text(px, py - 7.4, f"p = {num(p, 1)} kN/m²", 2.1, anchor="middle", colour=RED)
    if r:  # pressure diagram on the plane through the heel
        full = w.height + w.heel * slope_
        peak = max((max(e0 + q0, e1 + q1) for _, _, _, e0, e1, q0, q1 in r.pressure.rows), default=0) or 1
        f = min(behind * k * .75, 34) / peak
        x = pt(w.width, 0)[0]
        for part, colour in ((0, "#fbd5b5"), (1, "#f4a261")):
            for y0, y1, _, e0, e1, q0, q1 in r.pressure.rows:
                ya, yb = pt(0, y0 - (full - w.height))[1], pt(0, y1 - (full - w.height))[1]
                a0, a1 = (0, 0) if part == 0 else (e0 * f, e1 * f)
                b0, b1 = (e0 * f, e1 * f) if part == 0 else ((e0 + q0) * f, (e1 + q1) * f)
                s.poly([(x + a0, ya), (x + b0, ya), (x + b1, yb), (x + a1, yb)], fill=colour, width=.15, colour=RED)
        last = r.pressure.rows[-1]
        s.text(x + (last[4] + last[6]) * f + 1.4, pt(0, w.height)[1] - .6, f"{num(last[4] + last[6], 1)} kN/m²", 2, colour=RED)
        s.line(x, pt(0, -w.heel * slope_)[1], x, pt(0, w.height)[1], .2, RED, dash=(1.5, .8))
    _dim(s, *(pt(v, 0)[0] for v in (0, w.width)), foot + 4.6, f"b = {num(w.width)} m")
    s.text(8, 6, f"{t(WALLS[w.kind])}  h = {num(w.height)} m, "
                 f"b = {num(w.width)} m", 2.8, bold=True)
    x = 134
    s.text(x, 26, t("hinter der Wand"), 2, colour=GREY), s.text(x, 29.6, names[0], 2.3, bold=True)
    s.text(x, 36, t("unter der Sohle"), 2, colour=GREY), s.text(x, 39.6, names[1], 2.3, bold=True)
    if r:
        s.rect(x, 45, 4, 3, fill="#fbd5b5"), s.text(x + 6, 47.6, t("Erddruck aus Bodeneigengewicht"), 1.9)
        s.rect(x, 50, 4, 3, fill="#f4a261"), s.text(x + 6, 52.6, t("Erddruck aus Auflast"), 1.9)
    return s


def pile_sheet(layers: list[Soil], water: float | None, head: float, length: float, dia: float, r: pile.Result | None = None
               ) -> Scene:
    s = Scene(190, 130)
    depth = min(layers[-1].bottom, max(head + length + 6 * dia, head + length * 1.25))
    depth = max(depth, head + length)
    k = 104 / depth

    def py(z):
        return 18 + z * k
    _ground(s, layers, 8, 66, py, depth, water, 69)
    w = max(3.0, min(12.0, dia * k))
    s.rect(30 - w / 2, py(head), w, length * k, fill=CONC, width=.4)
    _arrow(s, 30, py(head) - 9, 30, py(head) - .4)
    s.text(8, 6, f"{t('Bohrpfahl')}  D = {num(dia)} m, L = {num(length)} m", 2.8, bold=True)
    if not r:
        return s
    # settlement line
    x0, y0, cw, ch = 124.0, 22.0, 58.0, 44.0
    big = max(p[1] for p in r.curve) or 1
    s_max = r.curve[-1][0]
    s.rect(x0, y0, cw, ch, width=.2)
    for idx, colour, name in ((2, "#7aa6d6", "Rs"), (3, "#8fb996", "Rb"), (1, INK, "R")):
        s.poly([(x0 + p[idx] / big * cw * .92, y0 + p[0] / s_max * ch) for p in r.curve], closed=False, width=.45, colour=colour)
        end = r.curve[-1]
        s.text(x0 + end[idx] / big * cw * .92 - 1, y0 + ch - 1.4, name, 2, anchor="end", colour=colour)
    s.text(x0, y0 - 1.6, t("Widerstand [kN] und Setzung [cm]"), 2.1, bold=True)
    s.text(x0 + cw * .92, y0 + ch + 3, num(big, 0), 1.9, anchor="middle")
    s.text(x0 - 1, y0 + ch, num(s_max, 1), 1.9, anchor="end"), s.text(x0 - 1, y0 + 1.6, "0", 1.9, anchor="end")
    # resistance over length
    y0 = 82.0
    ch = 38.0
    top_r = max(v for _, v in r.lengths) or 1
    top_l = r.lengths[-1][0]
    s.rect(x0, y0, cw, ch, width=.2)
    s.poly([(x0 + v / top_r * cw * .92, y0 + le / top_l * ch) for le, v in r.lengths], closed=False, width=.45, colour=INK)
    e_d = r.checks[0].mu * r.capacity.total / 1.4
    if 0 < e_d <= top_r * 1.05:
        x = x0 + e_d / top_r * cw * .92
        s.line(x, y0, x, y0 + ch, .3, RED, dash=(2, 1))
        s.text(x + 1, y0 + 3, "F_c,d", 1.9, colour=RED)
    s.line(x0, y0 + length / top_l * ch, x0 + cw, y0 + length / top_l * ch, .2, GREY, dash=(1, 1))
    s.text(x0, y0 - 1.6, t("R_c,d [kN] und Pfahllänge [m]"), 2.1, bold=True)
    s.text(x0 + cw * .92, y0 + ch + 3, num(top_r, 0), 1.9, anchor="middle"), s.text(x0 - 1, y0 + ch, num(top_l, 1), 1.9, anchor="end")
    return s
