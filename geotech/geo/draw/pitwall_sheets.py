"""Drawing of the excavation wall: ground, wall, anchor, deep sliding plane, pressures, shear and moment. No Streamlit."""
from __future__ import annotations

import math

import numpy as np

from geo.calc import pitwall
from geo.calc.trace import Soil
from geo.draw.calc_sheets import RED, _arrow, _ground
from geo.draw.plot import TEAL, curve, frame, ticks
from geo.draw.scene import BLUE, GREY, INK, Scene
from geo.i18n import num, t


def wall(layers: list[Soil], pit: pitwall.Pit, r: pitwall.Result | None = None) -> Scene:
    """Section to scale on top, the diagrams below it."""
    h = pit.depth
    embed = r.embed if r else (pit.embed or .5 * h)
    toe = h + embed
    a = math.radians(pit.incline)
    length = r.plane.length if r and r.plane else (pit.length or (h if pit.anchor is not None else 0))
    back = max(length * math.cos(a) + 1.0, .9 * h) if pit.anchor is not None else 1.2 * h
    deep = max(toe, (pit.anchor or 0) + length * math.sin(a)) + .4
    deep = min(deep, max(layers[-1].bottom, toe + .1))
    front = max(.5 * h, 2.0)
    k = min(136 / (back + front), 86 / deep)
    top = 26.0
    s = Scene(190, top + deep * k + 10 + (74 if r else 0))
    x_wall = 8 + back * k

    def px(x):               # x: distance behind the wall
        return x_wall - x * k

    def py(z):
        return top + z * k
    _ground(s, layers, 8, px(-front), py, deep, None, px(-front) + 4)
    s.rect(px(0), py(0) - .4, front * k + .3, h * k + .4, fill="#ffffff", colour=None), s.line(px(0), py(h), px(-front), py(h), .5)
    if pit.p:
        for i in range(int(back * k / 7)):
            _arrow(s, 11 + i * 7, py(0) - 5, 11 + i * 7, py(0) - .3, width=.25)
        s.text(8, py(0) - 6.2, f"p = {num(pit.p, 1)} kN/m²", 2.1, colour=RED)
    if pit.water_out is not None and pit.water_out < deep:
        y = py(pit.water_out)
        s.line(8, y, px(0), y, .35, BLUE), s.poly([(12, y - 2.1), (14.4, y - 2.1), (13.2, y)], fill=BLUE, colour=None), s.text(16, y - .6, f"{num(pit.water_out)} m", 2, colour=BLUE)
        inner = max(pit.water_out, h) if pit.water_in is None else pit.water_in
        if inner < deep:
            s.line(px(0), py(inner), px(-front), py(inner), .35, BLUE)
    if r and r.plane:
        x, y, foot = r.plane.point
        s.poly([(px(0), py(foot)), (px(x), py(y)), (px(x), py(0))], closed=False, width=.35, colour=RED, dash=(2, 1))
        s.text(px(x * .5) + 1, py(foot - (foot - y) * .5) + 4, f"ϑ = {num(r.plane.theta, 1)}°", 2, colour=RED)
    if pit.anchor is not None:
        x, y = length * math.cos(a), pit.anchor + length * math.sin(a)
        g = max(length - pit.grout, 0)
        s.line(px(0), py(pit.anchor), px(x), py(y), .5, TEAL)
        s.line(px(g * math.cos(a)), py(pit.anchor + g * math.sin(a)), px(x), py(y), 1.6, TEAL)
        if r:
            s.text(px(x * .3), py(pit.anchor + .3 * length * math.sin(a)) - 2, f"l = {num(length)} m, {num(pit.incline, 0)}°", 2.1, colour=TEAL, anchor="middle")
    s.rect(px(0) - .8, py(0) - 1.5, 1.6, toe * k + 1.5, fill="#475569" if pit.kind == "sheet" else "#7c5a3a", width=.1)
    s.line(px(-front * .45), py(0), px(-front * .45), py(h), .15), s.text(px(-front * .45) + 1, py(h * .5), f"H = {num(h)} m", 2.2)
    if r:
        s.text(px(0) + 2, py(h + embed * .55), f"t = {num(embed)} m", 2.3, bold=True)
    s.text(8, 7, t("Trägerbohlwand") if pit.kind == "soldier" else t("Spundwand, Ortbetonwand"), 2.8, bold=True)
    if not r:
        return s
    s.text(182, 7, f"μ = {num(max(c.mu for c in r.checks))}", 3.4, bold=True, anchor="end", colour=RED)
    y0, end = top + deep * k + 18, float(r.z[-1])
    pr, st = r.state.pr, r.state
    push = st.load_g + st.load_q
    zt = ticks(0, end, 6)
    lim = float(max(push.max(), (pr.eg + pr.w).max(), 1)) * 1.1
    px1, py1 = frame(s, 18, y0, 46, 46, (0, lim), (0, end), t("Erd- und Wasserdruck"), "kN/m²", "z [m]", down=True, yt=zt)
    s.poly([(px1(0), py1(0))] + [(px1(v), py1(z)) for z, v in zip(r.z, push)] + [(px1(0), py1(end))], fill="#fbd5b5", colour=RED, width=.25)
    if pr.w.any():
        curve(s, px1, py1, pr.w, r.z, BLUE, .4)
    if not np.allclose(st.load_g, pr.eg + pr.w):
        curve(s, px1, py1, pr.eg + pr.w, r.z, GREY, .3, (2, 1))
    s.line(18, py1(h), 64, py1(h), .2, INK, dash=(2, 1))
    for x0, name, unit, val, c in ((78, t("Querkraft V_d"), "kN/m", r.shear, TEAL), (136, t("Biegemoment M_d"), "kNm/m", r.moment, INK)):
        reach = float(np.abs(val).max()) * 1.12 or 1
        lo = -reach if val.min() < -.02 * reach else -.08 * reach
        hi = reach if val.max() > .02 * reach else .08 * reach
        px2, py2 = frame(s, x0, y0, 46, 46, (lo, hi), (0, end), name, unit, "", down=True, yt=zt, xt=ticks(lo, hi, 4))
        s.line(px2(0), py2(0), px2(0), py2(end), .25), curve(s, px2, py2, val, r.z, c)
        i = int(np.argmax(np.abs(val)))
        right = val[i] > 0
        s.text(px2(val[i]) + (-1 if right else 1), py2(r.z[i]) - 1, num(abs(float(val[i])), 1), 2, bold=True, colour=c, anchor="end" if right else "start")
    s.text(18, y0 + 56, t("Erddruck charakteristisch; grau gestrichelt: vor der Umlagerung; blau: Wasserüberdruck. Schnittgrößen als Bemessungswerte."), 2, colour=GREY)
    return s
