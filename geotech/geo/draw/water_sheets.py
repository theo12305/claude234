"""Drawings of the infiltration plants. No Streamlit."""
from __future__ import annotations

from geo.draw.calc_sheets import CONC, RED, _dim
from geo.draw.plot import TEAL
from geo.draw.scene import BLUE, GREY, Scene
from geo.i18n import num, t

GRAVEL, WATER = "#d9c29a", "#9cc8ec"


def infiltration(kind: str, dims: dict, bottom: float, gw: float | None, figure: dict | None = None) -> Scene:
    """``dims``: what the user entered, for the drawing before there is a result."""
    s = Scene(190, 112)
    s.text(8, 7, t({"trough": "Mulde", "trench": "Rigole", "shaft": "Schacht", "area": "Fläche"}[kind]), 2.8, bold=True)
    top, x0, x1 = 26.0, 8.0, 84.0
    s.rect(x0, top, x1 - x0, 66, fill="#f1e6d2", colour=None), s.line(x0, top, x1, top, .5)
    cx, low = (x0 + x1) / 2, top + 26
    if kind == "trough":
        s.poly([(x0 + 10, top), (x0 + 24, low - 8), (x1 - 24, low - 8), (x1 - 10, top)], fill="#ffffff", width=.4)
        s.poly([(x0 + 16, top + 8), (x0 + 24, low - 8), (x1 - 24, low - 8), (x1 - 16, top + 8)], fill=WATER, colour=None)
        low -= 8
        s.text(cx, low - 3, f"z = {num(figure['size'][1])} m" if figure else "z", 2.3, bold=True, anchor="middle")
        s.text(cx, top - 3, f"A_S = {num(dims.get('area'), 0)} m²", 2.3, anchor="middle")
    elif kind == "trench":
        s.rect(cx - 15, top + 6, 30, 20, fill=GRAVEL, width=.4)
        for i in range(5):
            for j in range(3):
                s.circle(cx - 12 + i * 6, top + 9.5 + j * 6.3, 1.3, fill="#eadfc4", width=.1, colour=GREY)
        if dims.get("pipes"):
            s.circle(cx, top + 11, 3, fill="#ffffff", width=.4)
        _dim(s, cx - 15, cx + 15, top + 3.5, f"b = {num(dims.get('b'))} m")
        s.text(cx + 17, top + 17, f"h = {num(dims.get('h'))} m", 2.1)
        if figure:
            s.text(cx, top - 3, f"L = {num(figure['size'][2], 1)} m", 2.6, bold=True, anchor="middle")
    elif kind == "shaft":
        s.rect(cx - 9, top - 2, 18, 28, fill="#ffffff", colour=None)
        s.rect(cx - 9, top + 12, 18, 14, fill=WATER, colour=None)
        for x in (cx - 11, cx + 9):
            s.rect(x, top - 2, 2, 28, fill=CONC, width=.25)
        _dim(s, cx - 9, cx + 9, top - 4, f"d_i = {num(dims.get('di'))} m")
        s.text(cx, top + 20, f"z = {num(figure['size'][2])} m" if figure else "z", 2.3, bold=True, anchor="middle")
    else:
        low = top + 3
        for i in range(12):
            s.rect(x0 + 6 + i * 5.4, top, 4.4, 3, fill=CONC, width=.2)
        if figure:
            s.text(cx, top - 3, f"A_S = {num(figure['size'][0], 0)} m²", 2.6, bold=True, anchor="middle")
    for i in range(5):  # infiltration
        x = cx - 12 + i * 6
        s.line(x, low + 1, x, low + 6, .3, BLUE), s.poly([(x - 1, low + 5), (x + 1, low + 5), (x, low + 7)], fill=BLUE, colour=None)
    if gw is not None:
        y = min(top + 62, max(low + 8, low + 12 * max(gw - bottom, 0) + 6))
        s.line(x0, y, x1, y, .35, BLUE, dash=(3, 1)), s.text(x0 + 1, y - 1, f"MHGW {num(gw)} m", 2, colour=BLUE)
        s.line(x1 - 6, low, x1 - 6, y, .2), s.text(x1 - 7, (low + y) / 2 + 3, f"{num(gw - bottom)} m", 2.1, anchor="end")
    if figure:
        rows = figure["rows"]
        gx, gy, gw_, gh = 104.0, 22.0, 78.0, 66.0
        top_v = max(max(v for *_, v in rows if v != float("inf")), 1e-9)
        s.text(gx, gy - 3, figure["unit"], 2.6, bold=True), s.rect(gx, gy, gw_, gh, width=.25)
        w = gw_ / len(rows)
        for i, (d, _, v) in enumerate(rows):
            h = max(0.0, min(v, top_v)) / top_v * (gh - 6)
            s.rect(gx + (i + .15) * w, gy + gh - h, w * .7, h, fill=TEAL if d == figure["top"] else "#a5cdd6", colour=None)
            if len(rows) <= 12 or d == figure["top"]:
                s.text(gx + (i + .5) * w, gy + gh - h - .8, num(max(v, 0), 1), 1.6 if len(rows) > 9 else 1.9, anchor="middle", colour=RED if d == figure["top"] else GREY)
            s.text(gx + (i + .5) * w + .6, gy + gh + 2.6, num(d, 0), 1.7, anchor="end", rotate=50)
        s.text(gx + gw_ / 2, gy + gh + 11, t("Regendauer D [min]"), 2.2, anchor="middle")
    return s
