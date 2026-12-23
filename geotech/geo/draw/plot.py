"""A plain chart on a sheet: frame, ticks, grid, titles. Returns the functions from values to sheet mm. No Streamlit."""
from __future__ import annotations

import math

from geo.draw.scene import INK, Scene
from geo.i18n import num

TEAL, RED, GREEN, GRID = "#0e7490", "#c2410c", "#15803d", "#cbd5e1"


def ticks(lo: float, hi: float, n: int = 6) -> list[float]:
    """Round tick values inside lo..hi, about n of them."""
    raw = (hi - lo) / max(n, 1)
    if raw <= 0:
        return [lo]
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw * .999)
    first = math.ceil(lo / step - 1e-9)
    return [round(i * step, 10) for i in range(first, math.floor(hi / step + 1e-9) + 1)]


def _digits(values) -> int:
    return next((d for d in range(5) if all(abs(round(v, d) - v) < 1e-9 for v in values)), 4)


def frame(s: Scene, x: float, y: float, w: float, h: float, xr, yr, title: str = "", xl: str = "", yl: str = "", down: bool = False,
          xt=None, yt=None, log: bool = False):
    """``down``: the y axis points downwards. ``log``: logarithmic x axis."""
    a, b = (math.log10(v) for v in xr) if log else xr

    def px(v):
        return x + ((math.log10(v) if log else v) - a) / (b - a) * w

    def py(v):
        u = (v - yr[0]) / (yr[1] - yr[0])
        return y + (u if down else 1 - u) * h
    if xt is None:
        xt = [m * 10.0 ** d for d in range(math.floor(a), math.ceil(b) + 1) for m in (1, 2, 5) if xr[0] <= m * 10.0 ** d <= xr[1]] \
            if log else ticks(*xr, max(2, round(w / 14)))
    yt = ticks(*yr, max(2, round(h / 9))) if yt is None else yt
    dx, dy = _digits(xt), _digits(yt)
    for v in xt:
        s.line(px(v), y, px(v), y + h, .08, GRID)
        s.text(px(v), y + h + 3.4, num(v, _digits([v]) if log else dx), 2, anchor="middle")
    for v in yt:
        s.line(x, py(v), x + w, py(v), .08, GRID)
        s.text(x - 1.2, py(v) + .7, num(v, dy), 2, anchor="end")
    s.rect(x, y, w, h, width=.3)
    s.text(x, y - 2, title, 2.6, bold=True)
    s.text(x + w / 2, y + h + 7.2, xl, 2.2, anchor="middle")
    s.text(x - 9.5, y + h / 2, yl, 2.2, anchor="middle", rotate=90)
    return px, py


def log_y(s: Scene, x: float, y: float, w: float, h: float, xr, yr, title: str = "", xl: str = "", yl: str = ""):
    """A frame with a logarithmic y axis upwards; returns the functions for values."""
    a, b = math.log10(yr[0]), math.log10(yr[1])
    px, py = frame(s, x, y, w, h, xr, (a, b), title, xl, yl, yt=[])
    marks = [m * 10.0 ** d for d in range(math.floor(a), math.ceil(b) + 1) for m in ((1, 2, 5) if b - a > .7 else (1, 2, 3, 4, 5, 6, 8))]
    for v in marks:
        if yr[0] <= v <= yr[1]:
            s.line(x, py(math.log10(v)), x + w, py(math.log10(v)), .08, GRID)
            s.text(x - 1.2, py(math.log10(v)) + .7, num(v, _digits([v])), 2, anchor="end")
    return px, lambda v: py(math.log10(v))


def curve(s: Scene, px, py, xs, ys, colour: str = TEAL, width: float = .55, dash=None) -> None:
    s.poly([(px(a), py(b)) for a, b in zip(xs, ys)], closed=False, width=width, colour=colour, dash=dash)


def dots(s: Scene, px, py, pts, colour: str = INK, r: float = .9) -> None:
    for a, b in pts:
        s.circle(px(a), py(b), r, fill=colour, colour=None)


def isolines(s: Scene, px, py, xs, ys, z, levels, colour: str, digits: int = 1, at: float = .5, label_every: int = 1, box=None) -> None:
    """Contour lines of z (rows = ys) with their value on the longest piece. ``box``: x0, y0, x1, y1 on the sheet that the lines must not leave."""
    import contourpy
    import numpy as np
    gen = contourpy.contour_generator(np.asarray(xs), np.asarray(ys), np.ma.masked_invalid(z))
    placed: list[tuple[float, float]] = []
    for i, level in enumerate(levels):
        pieces = [[(px(a), py(b)) for a, b in line] for line in gen.lines(level) if len(line) > 4]
        for line in pieces:
            s.poly(line, closed=False, width=.28, colour=colour)
        if pieces and label_every and i % label_every == 0:
            line = max(pieces, key=len)
            a, b = line[min(len(line) - 1, int(len(line) * at))]
            text = num(level, digits)
            half = len(text) * .68 + .5
            if any(abs(a - c) < 2 * half and abs(b - d) < 2.6 for c, d in placed):
                continue
            if box is None or box[0] + half < a < box[2] - half and box[1] + 1.5 < b < box[3] - 1.5:
                s.rect(a - half, b - 1.4, 2 * half, 2.5, fill="#ffffff", colour=None)
                placed.append((a, b))
                s.text(a, b + .65, text, 1.8, anchor="middle", colour=colour)
