"""Cone penetration test with its evaluation, and readings over time. No Streamlit."""
from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np

from geo import cpt, series
from geo.draw.plot import GRID, RED, TEAL, curve, dots, frame, ticks
from geo.draw.scene import BLUE, GREY, INK, Scene
from geo.i18n import num, t


def cpt_sheet(name: str, r: cpt.Result, water: float | None) -> Scene:
    depth = float(r.z[-1])
    high = min(max(depth * 9, 110.0), 220.0)
    s = Scene(200, high + 48)
    s.text(8, 7, f"{t('Drucksondierung')} {name}", 3, bold=True)
    y0, tracks = 24.0, [("qc [MN/m²]", r.qc, 38, None), ("Rf [%]", np.minimum(r.rf, 12), 28, None), ("u2 [kN/m²]", r.u2, 28, None), ("Ic", np.clip(r.ic, 1, 4), 34, (1.0, 4.0))]
    tracks = [v for v in tracks if v[1] is not None]
    x = 18.0
    marks = ticks(0, depth, 12)
    for i, (label, values, wide, limit) in enumerate(tracks):
        lo, hi = limit or (min(0.0, float(values.min())), float(np.quantile(values, .998)) * 1.05 or 1)
        px, py = frame(s, x, y0, wide, high, (lo, hi), (0, depth), "", label, t("Tiefe [m]") if i == 0 else "", down=True, xt=ticks(lo, hi, 3), yt=marks if i == 0 else [])
        for v in marks if i else []:
            s.line(x, py(v), x + wide, py(v), .08, GRID)
        if label == "Ic":
            low = 1.0
            for zone, top, _, colour in cpt.ZONES:
                s.rect(px(low), y0 + high + 9.5, px(min(top, 4)) - px(low), 2.6, fill=colour, colour=None)
                low = min(top, 4)
        if label.startswith("u2") and water is not None and water < depth:
            curve(s, px, py, (0, min((depth - water) * 10, hi)), (water, water + min((depth - water) * 10, hi) / 10), BLUE, .3, (2, 1))
        curve(s, px, py, np.minimum(values, hi), r.z, TEAL, .35)
        x += wide + 4
    px, py = frame(s, x, y0, 18, high, (0, 1), (0, depth), "", t("Schichten"), "", down=True, xt=[], yt=[])
    last = -9.0
    for i, la in enumerate(r.layers, 1):
        s.rect(x, py(la.top), 18, py(la.bottom) - py(la.top), fill=cpt.COLOURS[la.zone], width=.15)
        at = max((py(la.top) + py(la.bottom)) / 2 + .8, last + 3)
        s.text(x + 9, at, str(i), 2.2, bold=True, anchor="middle")
        last = at
    if water is not None and water < depth:
        s.line(18, py(water), x + 18, py(water), .3, BLUE, dash=(3, 1)), s.text(x + 19, py(water) + .7, "GW", 2, colour=BLUE)
    for i, (zone, _, text, colour) in enumerate(cpt.ZONES):
        lx, ly = 18 + (i % 3) * 60, y0 + high + 14.5 + (i // 3) * 4.4
        s.rect(lx, ly, 4, 2.8, fill=colour, colour=None), s.text(lx + 5.5, ly + 2.2, t(text), 2)
    s.text(8, 12, t("Bodenverhaltenstyp nach Robertson, Ic aus Spitzenwiderstand und Reibung"), 2.1, colour=GREY)
    return s


def _dates(a: datetime, b: datetime) -> list[tuple[datetime, str]]:
    """Round dates for the axis: years, months or days."""
    days = max((b - a).total_seconds() / 86400, .01)
    if days < 3:
        step = next(h for h in (1, 2, 3, 6, 12) if days * 24 / h <= 9 or h == 12)
        first = a.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        out = [first + timedelta(hours=i) for i in range(int(days * 24) + 2)]
        return [(d, f"{d:%d.%m. %H}:00") for d in out if a <= d <= b and d.hour % step == 0]
    if days < 100:
        step = next(v for v in (1, 2, 5, 7, 14) if days / v <= 9 or v == 14)
        first = a.replace(hour=0, minute=0, second=0, microsecond=0)
        out = [first + timedelta(days=i * step) for i in range(int(days / step) + 2)]
        return [(d, f"{d:%d.%m.%y}") for d in out if a <= d <= b]
    step = next((m for m in (1, 2, 3, 6, 12) if days / 30.4 / m <= 9), 24)
    out = [datetime(y, m, 1) for y in range(a.year, b.year + 1) for m in range(1, 13) if (y * 12 + m - 1) % step == 0]
    return [(d, f"{d:%m/%Y}") for d in out if a <= d <= b]


def series_sheet(items: list[tuple[str, str, series.Evaluation]], limits: tuple[float | None, float | None] = (None, None), title: str = "") -> Scene:
    """Series of one kind over the same time axis; limits and forecast only with a single series."""
    s = Scene(190, 112 + 5 * ((len(items) - 1) // 3))
    kind = items[0][1]
    name, unit, digits = series.KINDS[kind]
    s.text(8, 7, title or t(name), 3, bold=True)
    one = items[0][2] if len(items) == 1 else None
    a, b = min(e.points[0][0] for *_, e in items), max(e.points[-1][0] for *_, e in items)
    values = [v for *_, e in items for _, v in e.points] + [v for v in limits if v is not None]
    if one and one.forecast:
        b = max(b, a + timedelta(days=one.forecast[0][-1]))
        values += one.forecast[1]
    lo, hi = min(values), max(values)
    gap = .06 * (hi - lo) or max(abs(hi) * .05, .1)
    lo, hi = lo - gap, hi + gap
    span = (b - a).total_seconds()
    marks = _dates(a, b)
    px, py = frame(s, 22, 16, 160, 78, (0, span), (lo, hi), "", "", f"{t(name)} [{unit}]" if unit else t(name), down=kind in series.DOWN, xt=[])
    for d, text in marks:
        gx = px((d - a).total_seconds())
        s.line(gx, 16, gx, 94, .08, GRID), s.text(gx, 97.6, text, 2, anchor="middle")
    for i, (label, _, e) in enumerate(items):
        from geo.draw.curves import COLOURS
        colour = COLOURS[i % len(COLOURS)]
        pts = [((d - a).total_seconds(), v) for d, v in series.thin(e.points)]
        curve(s, px, py, *zip(*pts), colour, .45)
        if len(pts) < 80:
            dots(s, px, py, pts, colour, .7)
        lx, ly = 22 + (i % 3) * 54, 104 + (i // 3) * 5
        s.line(lx, ly - .8, lx + 6, ly - .8, .6, colour), s.text(lx + 7.5, ly, label, 2.2)
    if one and one.forecast:
        curve(s, px, py, [v * 86400 for v in one.forecast[0]], one.forecast[1], GREY, .35, (2, 1))
        s.line(100, 103.2, 106, 103.2, .35, GREY, dash=(2, 1)), s.text(107.5, 104, t("Prognose, Hyperbel"), 2.2)
    if one:
        for v, text, colour in ((limits[0], t("Warnwert"), "#b45309"), (limits[1], t("Alarmwert"), RED)):
            if v is not None:
                s.line(22, py(v), 182, py(v), .35, colour, dash=(3, 1)), s.text(181, py(v) - .9, f"{text} {num(v, digits)}", 2.1, anchor="end", colour=colour)
    return s
