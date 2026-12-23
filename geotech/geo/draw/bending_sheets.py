"""Laterally loaded pile and beam on elastic ground: system and lines of the results. No Streamlit."""
from __future__ import annotations

import numpy as np

from geo.calc import beam
from geo.draw.calc_sheets import CONC, RED, _arrow, _dim, _ground
from geo.draw.plot import GREEN, TEAL, curve, frame, ticks
from geo.draw.scene import GREY, INK, Scene
from geo.i18n import num, t


def _range(*lines, zero=True) -> tuple[float, float]:
    lo, hi = min(float(np.min(v)) for v in lines), max(float(np.max(v)) for v in lines)
    if zero:
        lo, hi = min(lo, 0.0), max(hi, 0.0)
    gap = .06 * (hi - lo) or 1.0
    return lo - gap, hi + gap


def lateral_sheet(layers, water, head: float, length: float, dia: float, h: float, m: float, r: beam.PileResult | None = None) -> Scene:
    s = Scene(190, 128)
    s.text(8, 6, f"{t('Pfahl quer belastet')}  D = {num(dia)} m, L = {num(length)} m", 2.8, bold=True)
    depth = max(min(layers[-1].bottom, (head + length) * 1.08), head + length)
    top, k = 22.0, 92 / depth

    def py(z):
        return top + z * k
    _ground(s, layers, 8, 40, py, depth, water, 42)
    w = max(2.5, min(9.0, dia * k))
    s.rect(24 - w / 2, py(head), w, length * k, fill=CONC, width=.4)
    if h:
        _arrow(s, 11, py(head) + .6, 24 - w / 2 - .4, py(head) + .6)
        s.text(8, py(0) - 1.6, f"H = {num(h, 0)} kN", 2, colour=RED)
    if m:
        s.text(27, py(0) - 1.6, f"M = {num(m, 0)} kNm", 2, colour=RED)
    if not r:
        return s
    a, b = r.line, r.stiff
    y0, x = py(head), a.x - head
    for i, (title, one, two, extra) in enumerate(((t("Verschiebung w [mm]"), a.w * 1000, b.w * 1000, None), (t("Moment M_k [kNm]"), a.m, b.m, None),
                                                  (t("Bodenreaktion [kN/m]"), a.p, b.p, r.limit))):
        big = _range(one, two)
        left = 95 + i * 32
        px, qy = frame(s, left, y0, 26, length * k, big, (0, length), "", title, t("Tiefe unter Pfahlkopf [m]") if i == 0 else "", down=True, xt=ticks(*big, 3), yt=None if i == 0 else [])
        s.line(px(0), y0, px(0), y0 + length * k, .2, GREY)
        if extra is not None:
            sign = np.where(one < 0, -1, 1) * extra
            keep = (sign > big[0]) & (sign < big[1])
            for j in range(len(x) - 1):
                if keep[j] and keep[j + 1] and sign[j] * sign[j + 1] > 0:
                    s.line(px(sign[j]), qy(x[j]), px(sign[j + 1]), qy(x[j + 1]), .25, RED)
        curve(s, px, qy, two, x, GREEN, .4)
        curve(s, px, qy, one, x, TEAL, .55)
    y = 14
    for j, (colour, text) in enumerate(((TEAL, t("weiche Bettung")), (GREEN, t("steife Bettung")), (RED, t("Grenze: Erdwiderstand e_ph · D")))):
        s.line(84 + j * 30, y - .7, 88 + j * 30, y - .7, .55, colour)
        s.text(89 + j * 30, y, text, 2)
    return s


def beam_sheet(length: float, width: float, height: float, loads, q: float, r: beam.BeamResult | None = None) -> Scene:
    s = Scene(190, 172 if r else 50)
    s.text(8, 6, f"{t('Balken auf Boden')}  L = {num(length)} m, b = {num(width)} m, h = {num(height)} m", 2.8, bold=True)
    x0, w = 24.0, 156.0

    def px(v):
        return x0 + v / length * w
    s.rect(x0, 34, w, 4, fill=CONC, width=.4)
    s.rect(x0 - 6, 38, w + 12, 3, fill="#e9dcc6", colour=None)
    if q:
        s.rect(x0, 30.5, w, 3.5, fill="#fde4d3", width=.15, colour=RED)
        s.text(x0 + w, 29.6, f"q = {num(q, 1)} kN/m", 1.9, anchor="end", colour=RED)
    for x, v, m in loads:
        _arrow(s, px(x), 18, px(x), 33.6)
        s.text(px(x), 16.6, f"{num(v, 0)} kN" + (f"; {num(m, 0)} kNm" if m else ""), 2, anchor="middle", colour=RED)
    _dim(s, x0, x0 + w, 46, f"{num(length)} m")
    if not r:
        return s
    a, b = r.line, r.second
    for i, (name, one, two, down) in enumerate(((t("Setzung [cm]"), a.w * 100, b.w * 100, True), (t("Sohlspannung [kN/m²]"), a.p / width, b.p / width, True),
                                                (t("Moment M_k [kNm], unten Zug positiv"), a.m, b.m, True))):
        yr = _range(one, two)
        y0 = 58 + i * 38
        fx, fy = frame(s, x0, y0, w, 26, (0, length), yr, name, "", "", down=down)
        s.line(x0, fy(0), x0 + w, fy(0), .2, INK)
        curve(s, fx, fy, a.x, two, GREEN, .4)
        curve(s, fx, fy, a.x, one, TEAL, .55)
    s.line(110, 53.3, 114, 53.3, .55, TEAL), s.text(115, 54, t("mit k_s"), 2)
    s.line(132, 53.3, 136, 53.3, .4, GREEN), s.text(137, 54, t("ungünstigere Grenze von k_s"), 2)
    return s
