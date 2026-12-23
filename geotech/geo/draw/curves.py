"""Grading curves on the usual logarithmic sheet and the plasticity chart. No Streamlit."""
from __future__ import annotations

import math

from geo.draw.scene import GREY, INK, Scene
from geo.i18n import num, t
from geo.lab import Limits

COLOURS = ("#0e7490", "#c2410c", "#6d28d9", "#15803d", "#b45309", "#be185d", "#1d4ed8", "#4b5563")
FRACTIONS = ((.002, .063, "Schluff"), (.063, 2, "Sand"), (2, 63, "Kies"))


def grading_sheet(curves: list[tuple[str, list[tuple[float, float]]]], band: tuple[float, float, str] | None = None) -> Scene:
    """``band``: permitted diameters at 15 % passing (from, to, name)."""
    s = Scene(200, 118 + 5 * math.ceil(len(curves) / 3))
    x0, y0, w, h = 16.0, 18.0, 176.0, 84.0
    lo, hi = math.log10(.001), math.log10(100)

    def px(d):
        return x0 + (math.log10(d) - lo) / (hi - lo) * w

    def py(p):
        return y0 + (1 - p / 100) * h
    for a, b, name in ((.001, .002, "Ton"),) + FRACTIONS + ((63, 100, "X"),):
        s.rect(px(a), y0 - 8, px(b) - px(a), 8, fill="#eef2f7", width=.2)
        s.text((px(a) + px(b)) / 2, y0 - 2.8, t(name) if name != "X" else "X", 2.3, bold=True, anchor="middle")
    for dec in range(-3, 2):
        for m in range(1, 10):
            d = m * 10.0 ** dec
            s.line(px(d), y0, px(d), y0 + h, .22 if m == 1 else .06, "#94a3b8" if m == 1 else "#cbd5e1")
        s.text(px(10.0 ** dec), y0 + h + 3.6, f"{10.0 ** dec:g}".replace(".", num(.5, 1)[1]), 2.1, anchor="middle")
    for p in range(0, 101, 10):
        s.line(x0, py(p), x0 + w, py(p), .1, "#cbd5e1")
        s.text(x0 - 1.4, py(p) + .8, str(p), 2.1, anchor="end")
    s.rect(x0, y0, w, h, width=.35)
    s.text(x0 + w / 2, y0 + h + 7.4, t("Korndurchmesser d [mm]"), 2.3, anchor="middle")
    s.text(5, y0 + h / 2, t("Massenanteil < d [%]"), 2.3, anchor="middle", rotate=90)
    if band:
        a, b, text = band
        if a <= b:
            s.rect(px(a), py(15) - 1.6, px(b) - px(a), 3.2, fill="#bbe5c8", colour="#15803d", width=.25)
        s.text(px(max(a, b)) + 1.5, py(15) + .8, text, 2.2, bold=True, colour="#15803d")
    for i, (name, pts) in enumerate(curves):
        colour = COLOURS[i % len(COLOURS)]
        pts = sorted((min(max(d, .001), 100), p) for d, p in pts if d > 0)
        s.poly([(px(d), py(p)) for d, p in pts], closed=False, width=.6, colour=colour)
        for d, p in pts:
            s.circle(px(d), py(p), .7, fill=colour, colour=None)
        lx, ly = x0 + (i % 3) * 58, y0 + h + 12.5 + (i // 3) * 5
        s.line(lx, ly - .8, lx + 7, ly - .8, .6, colour)
        s.text(lx + 9, ly, name, 2.3)
    return s


def plasticity_sheet(points: list[tuple[str, Limits]]) -> Scene:
    s = Scene(200, 112)
    x0, y0, w, h = 16.0, 8.0, 150.0, 90.0

    def px(v):
        return x0 + v / 100 * w

    def py(v):
        return y0 + (1 - v / 60) * h
    for v in range(0, 101, 10):
        s.line(px(v), y0, px(v), y0 + h, .08, "#cbd5e1")
        s.text(px(v), y0 + h + 3.6, str(v), 2.1, anchor="middle")
    for v in range(0, 61, 10):
        s.line(x0, py(v), x0 + w, py(v), .08, "#cbd5e1")
        s.text(x0 - 1.4, py(v) + .8, str(v), 2.1, anchor="end")
    s.rect(x0, y0, w, h, width=.35)
    a7, a4 = 20 + 7 / .73, 20 + 4 / .73
    s.line(px(a7), py(7), px(100), py(.73 * 80), .45)
    s.line(px(0), py(7), px(a7), py(7), .25, INK, dash=(2, 1))
    s.line(px(0), py(4), px(a4), py(4), .25, INK, dash=(2, 1))
    s.line(px(a4), py(4), px(a7), py(7), .45)
    s.text(px(84), py(.73 * 64) - 5, t("A-Linie: Ip = {k:.2f} · (wL − 20)", k=.73), 2.1, anchor="end")
    for v in (35, 50):
        s.line(px(v), y0, px(v), y0 + h, .3, INK, dash=(2, 1))
    for text, x, y in (("TL", 28, 13), ("TM", 42, 24), ("TA", 70, 48), ("UL", 27, 2), ("UM", 42, 7), ("UA", 70, 20)):
        s.text(px(x), py(y), text, 3, bold=True, anchor="middle", colour=GREY)
    s.text(x0 + w / 2, y0 + h + 7.6, t("Fließgrenze wL [%]"), 2.3, anchor="middle")
    s.text(5, y0 + h / 2, t("Plastizitätszahl Ip [%]"), 2.3, anchor="middle", rotate=90)
    for i, (name, lim) in enumerate(points):
        if 0 <= lim.wl <= 100 and 0 <= lim.ip <= 60:
            s.circle(px(lim.wl), py(lim.ip), 1.1, fill=COLOURS[i % len(COLOURS)], colour=None)
            s.text(px(lim.wl) + 1.8, py(lim.ip) - .8, name, 2.1, colour=COLOURS[i % len(COLOURS)])
    return s
