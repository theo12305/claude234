"""Signatures of the soil types in a borehole column, following the style of DIN 4023: colour of the main component and
small signs for every component. Drawn as vector marks in paper millimetres, so they look the same at every scale."""
from __future__ import annotations

from geo.draw.scene import INK, Scene
from geo.soils import KINDS, Soil

CELL_W, CELL_H = 3.4, 3.0


def _mark(s: Scene, code: str, x: float, y: float, w: float, h: float, odd: bool) -> None:
    """One sign in the cell with its top left corner at x, y."""
    cx, cy = x + w / 2, y + h / 2
    k = min(1.0, h / CELL_H)
    cls = KINDS[code].cls
    if cls == "X" and code != "Lx":
        r = (1.25 if code == "Y" else .95) * k
        s.poly([(cx - r, cy + .1 * k), (cx - .5 * r, cy - .8 * r), (cx + .6 * r, cy - .7 * r), (cx + r, cy + .2 * r),
                (cx + .3 * r, cy + .8 * r), (cx - .6 * r, cy + .7 * r)], width=.2, layer="SIGNATUR")
    elif cls == "G":
        s.circle(cx, cy, {"gG": .95, "mG": .7, "fG": .45}.get(code, .7) * k)
    elif cls == "S":
        r = {"gS": .26, "mS": .19, "fS": .12}.get(code, .19) * max(k, .7)
        spots = ((-.9, -.6), (.7, -.3), (-.2, .7)) if code != "fS" else ((-1., -.7), (.2, -.8), (1., .1), (-.5, .3), (.5, .9))
        for dx, dy in spots:
            s.circle(cx + dx, cy + dy * k, r, fill=INK, colour=None)
    elif cls == "U":
        for dx in (-.85, .85):
            s.line(cx + dx, cy - .85 * k, cx + dx, cy + .85 * k, layer="SIGNATUR")
    elif cls == "T":
        for dy in (-.7, .7):
            s.line(x + .15, cy + dy * k, x + w - .15, cy + dy * k, layer="SIGNATUR")
    elif cls == "H":
        for dx in (-.6, .6):
            s.poly([(cx + dx - .55, cy - .5 * k), (cx + dx, cy + .5 * k), (cx + dx + .55, cy - .5 * k)], closed=False,
                   width=.25, layer="SIGNATUR")
    elif cls == "F":
        s.poly([(cx - 1.3, cy), (cx - .65, cy - .5 * k), (cx, cy), (cx + .65, cy + .5 * k), (cx + 1.3, cy)],
               closed=False, width=.22, layer="SIGNATUR")
    elif cls == "A":
        if odd:
            s.text(cx, cy + .8 * k, "A", 2.2 * k, anchor="middle", layer="SIGNATUR")
    elif cls == "Mu":
        s.line(cx - .9, cy + .7 * k, cx - .9, cy - .7 * k, .22, layer="SIGNATUR")
        s.poly([(cx - .1, cy - .4 * k), (cx + .4, cy + .5 * k), (cx + .9, cy - .4 * k)], closed=False, width=.22,
               layer="SIGNATUR")
    elif cls in ("L", "M"):
        s.line(cx - .9, cy + .9 * k, cx + .9, cy - .9 * k, layer="SIGNATUR")
        if cls == "M":
            s.line(cx - .9, cy - .9 * k, cx + .9, cy + .9 * k, layer="SIGNATUR")
    elif cls == "K":
        s.line(x + .15, cy + .5 * k, x + w - .15, cy + .5 * k, layer="SIGNATUR")
        s.line(cx, cy - .8 * k, cx, cy, layer="SIGNATUR")
    elif cls == "W":
        s.line(cx - 1, cy, cx + 1, cy, layer="SIGNATUR")
        s.line(cx, cy, cx, cy + .9 * k, layer="SIGNATUR")
    else:  # rock and Hangschutt: courses of stone
        s.line(x, y + h, x + w, y + h, .2, layer="SIGNATUR")
        if code in ("Kst", "Dst", "Gyst", "Ahst", "Sast"):
            s.line(cx if odd else x + .2, y, cx if odd else x + .2, y + h, .2, layer="SIGNATUR")
        elif code in ("Sst", "Q"):
            s.circle(cx, cy, .19, fill=INK, colour=None)
        elif code in ("Ko", "Br", "Lx"):
            s.circle(cx, cy, .6 * k)
        elif code in ("Tst", "Bl", "Mst"):
            s.line(x + .4, cy, x + w - .4, cy, layer="SIGNATUR")
        elif code == "Ust":
            s.line(cx, cy - .7 * k, cx, cy + .7 * k, layer="SIGNATUR")
        elif code in ("Pl", "Vu", "Ma", "Vst"):
            s.line(cx - .6, cy, cx + .6, cy, layer="SIGNATUR")
            s.line(cx, cy - .6 * k, cx, cy + .6 * k, layer="SIGNATUR")


def _pick(soil: Soil, index: int) -> str:
    """Which component the cell shows: the admixtures appear the more often the larger their share is."""
    every = {-1: 7, 0: 4, 1: 3}
    for n, (code, grade) in enumerate(soil.seconds):
        if index % every[grade] == (n + 1) % every[grade]:
            return code
    return soil.mains[index % len(soil.mains)]


def column(s: Scene, soil: Soil, x: float, y: float, w: float, h: float, colour: str = "", outline: bool = True) -> None:
    """The column of one layer: colour, signs and outline."""
    fill = colour or (soil.fill.colour if soil.fill and soil.fill.mains else soil.colour)
    s.rect(x, y, w, h, fill=fill, colour=None, layer="FLAECHEN")
    show = soil.fill if soil.fill and soil.fill.mains else soil
    if show.mains and h > 1.2:
        cols, rows = max(1, round(w / CELL_W)), max(1, round(h / CELL_H))
        cw, ch = w / cols, h / rows
        for r in range(rows):
            for c in range(cols):
                shift = cw / 2 if r % 2 and cols > 1 and show.cls not in ("T", "R", "K") else 0
                if shift and c == cols - 1:
                    continue
                index = r * (cols + 1) + c * 2 + r // 2
                _mark(s, _pick(show, index), x + c * cw + shift, y + r * ch, cw, ch, (r + c) % 2 == 0)
        if soil.fill:
            s.text(x + w / 2, y + h / 2 + 1, "A", min(3.2, h * .8), bold=True, anchor="middle", layer="SIGNATUR")
    if outline:
        s.rect(x, y, w, h, width=.25, layer="PROFIL")


def consistency(s: Scene, state: str, x: float, y0: float, y1: float) -> None:
    """The line right of the column: breiig two waves, weich one wave, steif dashed, halbfest solid, fest double."""
    def wave(cx):
        n = max(2, round((y1 - y0) / 1.2))
        pts = [(cx + (.45 if i % 2 else -.45), y0 + (y1 - y0) * i / n) for i in range(n + 1)]
        s.poly(pts, closed=False, width=.25, layer="KONSISTENZ")
    if state == "breiig":
        wave(x - .5), wave(x + .9)
    elif state == "weich":
        wave(x)
    elif state == "steif":
        s.line(x, y0, x, y1, .3, dash=(1.6, .8), layer="KONSISTENZ")
    elif state == "halbfest":
        s.line(x, y0, x, y1, .3, layer="KONSISTENZ")
    elif state == "fest":
        s.line(x - .35, y0, x - .35, y1, .3, layer="KONSISTENZ")
        s.line(x + .35, y0, x + .35, y1, .3, layer="KONSISTENZ")
    elif state:  # density of coarse soils: circles as in the usual legends, filled from "dicht" on
        full = state in ("dicht", "sehr dicht")
        step = {"sehr locker": 3.2, "locker": 2.4, "mitteldicht": 1.5, "dicht": 1.5, "sehr dicht": 1.0}[state]
        y = y0 + step / 2
        while y < y1:
            s.circle(x, y, .3, fill=INK if full else None, width=.15, layer="KONSISTENZ")
            y += step


def water(s: Scene, kind: str, x: float, y: float, size: float = 2.4) -> None:
    """Triangle with its tip at the level: open = struck, filled = static, half filled = after drilling; seepage "SW"."""
    from geo.draw.scene import BLUE
    a = size / 2
    tri = [(x - a, y - size * .87), (x + a, y - size * .87), (x, y)]
    s.poly(tri, fill=BLUE if kind == "ruhe" else "#ffffff", colour=BLUE, width=.25, layer="WASSER")
    if kind == "bohrende":
        s.poly([(x - a, y - size * .87), (x, y - size * .87), (x, y)], fill=BLUE, colour=None, layer="WASSER")
    s.line(x - a, y, x + a, y, .25, BLUE, layer="WASSER")
    if kind == "sicker":
        s.text(x - a - .4, y - .4, "SW", 1.8, anchor="end", colour=BLUE, layer="WASSER")


def sample(s: Scene, kind: str, x: float, y0: float, y1: float) -> None:
    """Sample sign left of the column: open square disturbed, filled undisturbed, crossed core, triangle water."""
    c, a = (y0 + y1) / 2, 1.1
    if y1 - y0 > 2.4:
        s.line(x, y0, x, y1, .2, layer="PROBEN")
    if kind == "w":
        s.poly([(x - a, c - a), (x + a, c - a), (x, c + a)], fill="#ffffff", width=.2, layer="PROBEN")
        return
    s.rect(x - a, c - a, 2 * a, 2 * a, fill=INK if kind == "u" else "#ffffff", width=.2, layer="PROBEN")
    if kind == "k":
        s.line(x - a, c - a, x + a, c + a, .2, layer="PROBEN")
        s.line(x - a, c + a, x + a, c - a, .2, layer="PROBEN")
