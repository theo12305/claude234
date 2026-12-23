"""The sheets: borehole profile (Bohrprofil), cross-section (Schnitt), site plan (Lageplan) and legend. No Streamlit."""
from __future__ import annotations

import math

from geo import ground, soils
from geo.draw import signature
from geo.draw.scene import BLUE, GREY, INK, Scene, nice_scale, spread, text_width, wrap
from geo.i18n import num, t
from geo.model import HOLE_KINDS, SAMPLE_KINDS, WATER_KINDS, Hole, Project, Section

STANDARD = "in Anlehnung an DIN 4023:2023-02"
RED = "#b3261e"


def title_block(s: Scene, p: Project, heading: str, items: list[tuple[str, str]], x: float, y: float, w: float) -> None:
    """The box at the foot of a sheet: project, drawing and its data."""
    s.rect(x, y, w, 24, width=.35)
    s.line(x, y + 8, x + w, y + 8, .2)
    s.text(x + 2, y + 5.6, heading, 3.6, bold=True)
    s.text(x + w - 2, y + 5.4, t(STANDARD), 2, anchor="end", colour=GREY)
    fields = [(t("Projekt"), " ".join(v for v in (p.number, p.name) if v) or "–"), (t("Auftraggeber"), p.client or "–"),
              (t("Bearbeiter"), p.author or "–")] + items
    per_row = 4 if w > 220 else 3
    cw = w / per_row
    for i, (label, value) in enumerate(fields[:3 * per_row]):
        cx, cy = x + 2 + (i % per_row) * cw, y + 12.4 + (i // per_row) * 5
        s.text(cx, cy, f"{label}:", 2, colour=GREY)
        off = text_width(f"{label}: ", 2)
        line = value
        while line and off + text_width(line, 2.2) > cw - 4:
            line = line[:-2].rstrip("…") + "…" if len(line) > 2 else ""
        s.text(cx + off, cy, line, 2.2)


def _axis(s: Scene, x: float, y0: float, y1: float, top_value: float, per_mm: float, up: bool, side: int = -1) -> None:
    """A vertical metre scale. ``top_value`` is the value at y0, ``per_mm`` metres per millimetre, ``up`` = heights."""
    s.line(x, y0, x, y1, .25)
    step = next(v for v in (.25, .5, 1, 2, 5, 10, 20, 50, 100, 200, 500) if v / per_mm >= 5)
    end_value = top_value + (-1 if up else 1) * (y1 - y0) * per_mm
    lo, hi = sorted((top_value, end_value))
    n = math.ceil(lo / step - 1e-9)
    while n * step <= hi + 1e-9:
        v = n * step
        y = y0 + abs(v - top_value) / per_mm
        s.line(x, y, x + side * 1.5, y, .2)
        s.text(x + side * 2.2, y + .75, num(v, 2 if step < .5 else 1), 2, anchor="end" if side < 0 else "start")
        n += 1


def _layer_text(la, compact: bool = False) -> tuple[str, str]:
    """Description and the line with the data of a layer. The words of the log come first, as DIN 4023 allows."""
    soil = la.soil
    words = la.text if la.text and la.text != la.code else soils.describe(soil) or la.code
    code = la.code or soils.to_code(soil)
    lime = {"o": t("kalkfrei"), "+": t("kalkhaltig"), "++": t("stark kalkhaltig")}.get(la.lime, la.lime)
    facts = [code, t(la.state) if la.state else "", la.soil_group + ("" if la.group else "?") if la.soil_group else "",
             "" if compact else la.colour, "" if compact else lime]
    return words, " · ".join(f for f in facts if f)


def profile(p: Project, h: Hole, scale: int | None = None, sheet: bool = True, soundings: Hole | None = None) -> Scene:
    """The profile of one exploration on A4. ``scale`` 1:n, None = the largest usual one that fits on the sheet.
    ``soundings`` draws a probing beside the column at the same height."""
    w, height = 210.0, 297.0
    top, x_axis, x_col, col_w = 30.0, 30.0, 70.0, 20.0
    bottom = 252.0
    probe = h if h.is_probe else soundings
    depth = max(h.depth, probe.depth if probe else 0, .5)
    n = scale or nice_scale(depth, bottom - top)
    m = 1000 / n  # paper mm per metre
    if depth * m > bottom - top + .01:  # a longer sheet instead of a cut-off profile
        bottom = top + depth * m
        height = bottom + 45
    probe_w = 45.0 if probe and probe.probe else 0.0
    big, small = 2.6, 2.2
    if not sheet:  # the view on the page: no title block, no empty margin, larger texts
        height, big, small = top + depth * m + 8, 3.3, 2.7
        w = 184.0 if not h.layers else 178.0 + (probe_w + 6 if probe_w else 0)
    s = Scene(w, height)
    z = h.z
    s.text(x_col + col_w / 2, 12, h.name, 4.4, bold=True, anchor="middle")
    s.text(x_col + col_w / 2, 17, (t("Ansatzpunkt {z:.2f} m NHN", z=z) if z is not None else t("Ansatzhöhe fehlt")), 2.4,
           anchor="middle", colour=INK if z is not None else RED)
    s.text(x_col + col_w / 2, 21, f"{t('Endteufe')} {num(h.depth)} m", 2.2, anchor="middle", colour=GREY)
    y_end = top + depth * m
    if z is not None:
        s.text(x_axis - .6, top - 4, "m NHN", 1.8, anchor="end")
        _axis(s, x_axis, top, y_end, z, n / 1000, True)
    s.text(x_axis + 10, top - 4, t("m u. GOK"), 1.8, anchor="end")
    _axis(s, x_axis + 10, top, y_end, 0.0, n / 1000, False)

    text_x = x_col + col_w + 12
    if probe_w and h.layers:
        text_w = w - text_x - 10 - probe_w - 6
    else:
        text_w = w - text_x - 10
    # layers
    if h.layers:
        blocks = []
        for la, a in zip(h.layers, h.tops()):
            y0, y1 = top + a * m, top + la.bottom * m
            if y1 <= y0:
                continue
            signature.column(s, la.soil, x_col, y0, col_w, y1 - y0)
            signature.consistency(s, la.state, x_col + col_w + 2, y0, y1)
            words, facts = _layer_text(la)
            lines = wrap(words, big, text_w) or ["–"]
            fact_lines = wrap(facts, small, text_w)
            blocks.append((la, y0, y1, lines, fact_lines, len(lines) * big * 1.3 + len(fact_lines) * small * 1.35 + 1.6))
        heights = [b[5] for b in blocks]
        wanted = [(b[1] + b[2]) / 2 - b[5] / 2 for b in blocks]
        starts = spread(wanted, heights, top - 2, max(y_end + 4, top - 2 + sum(heights)))
        for (la, y0, y1, lines, fact_lines, bh), start in zip(blocks, starts):
            mid, tm = (y0 + y1) / 2, start + bh / 2
            s.poly([(x_col + col_w + 4, mid), (x_col + col_w + 6, mid), (text_x - 2, tm), (text_x - 1, tm)], closed=False,
                   width=.1, colour=GREY)
            y = start + big
            for line in lines:
                s.text(text_x, y, line, big)
                y += big * 1.3
            for line in fact_lines:
                s.text(text_x, y - .2, line, small, colour=GREY)
                y += small * 1.35
        # base of every layer: depth and height, left of the column
        ys = [b[2] for b in blocks]
        for (la, *_), y, ly in zip(blocks, ys, spread([v - 1.6 for v in ys], [2.6] * len(ys), top - 2, y_end + 6)):
            label = num(la.bottom) + (f" ({num(z - la.bottom)})" if z is not None else "")
            s.text(x_col - 1.6, ly + 2.2, label, 2, anchor="end", colour=INK)
            s.line(x_col - 1.2, ly + 1.5, x_col, y, .1, GREY)
    # water and samples
    used: list[float] = []
    for wt in sorted(h.water, key=lambda v: v.depth):
        y = top + wt.depth * m
        signature.water(s, wt.kind, x_axis - 14, y)
        ly = y - 2.6
        while any(abs(ly - u) < 2.4 for u in used):
            ly += 2.4
        used.append(ly)
        s.text(x_axis - 16, ly, num(wt.depth), 2, anchor="end", colour=BLUE, layer="WASSER")
        if wt.date:
            s.text(x_axis - 16, ly + 2.3, wt.date, 1.6, anchor="end", colour=BLUE, layer="WASSER")
            used.append(ly + 2.3)
    if h.water_status == "kein" and not h.water:
        s.text(x_col + col_w / 2, y_end + 4.4, t("kein Grundwasser angetroffen"), 2, anchor="middle", colour=BLUE)
    for sm in h.samples:
        y0, y1 = top + sm.top * m, top + sm.bottom * m
        signature.sample(s, sm.kind, x_axis + 14, y0, y1)
        s.text(x_axis + 15.8, (y0 + y1) / 2 + .6, sm.name[:8], 1.7, layer="PROBEN")
    # probing
    if probe_w:
        px = (w - 10 - probe_w) if h.layers else x_col + 8
        pw = probe_w if h.layers else 100.0
        off = (h.z - probe.z) if (probe is not h and h.z is not None and probe.z is not None) else 0.0
        _probe(s, probe, px, pw, top, m, off, y_end)
    if sheet:
        y = height - 34
        title_block(s, p, f"{t(HOLE_KINDS[h.kind])} {h.name}", [
            (t("Rechtswert"), num(h.x)), (t("Hochwert"), num(h.y)), (t("Lagesystem"), p.crs), (t("Höhensystem"), p.height_system),
            (t("Datum"), h.date or "–"), (t("Maßstab"), f"1 : {n}")], 10, y, w - 20)
    return s


def _probe(s: Scene, h: Hole, x: float, w: float, top: float, m: float, off: float, y_end: float) -> None:
    """Step diagram of blow counts (DPH, DPL) or the cone resistance curve (CPT)."""
    if not h.probe:
        return
    cpt = h.kind == "CPT"
    biggest = max(v for _, v in h.probe)
    limit = next((v for v in (5, 10, 20, 30, 40, 50, 60, 80, 100, 150, 200) if v >= biggest), biggest)
    label = "qc [MN/m²]" if cpt else "N10"
    s.text(x + w, top - 6, f"{h.name}  {label}", 2.2, bold=True, anchor="end")
    for i in range(6):
        gx = x + w * i / 5
        s.line(gx, top, gx, y_end, .08, "#b8c0ca")
        s.text(gx, top - 1.6, num(limit * i / 5, 0 if limit >= 10 else 1), 1.8, anchor="middle")
    s.rect(x, top, w, y_end - top, width=.2)
    pts, last = [], 0.0
    if cpt:
        pts = [(x + w * v / limit, top + (d + off) * m) for d, v in h.probe]
        s.poly(pts, closed=False, width=.3, colour=BLUE, layer="SONDIERUNG")
    else:
        pts = [(x, top + off * m)]
        for d, v in h.probe:
            pts += [(x + w * v / limit, top + (last + off) * m), (x + w * v / limit, top + (d + off) * m)]
            last = d
        pts.append((x, top + (last + off) * m))
        s.poly(pts, fill="#cfe2f3", width=.2, colour=BLUE, layer="SONDIERUNG")


# ---------------------------------------------------------------- cross-section

def lighten(colour: str, share: float) -> str:
    rgb = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(c + (255 - c) * share):02x}" for c in rgb)


def section(p: Project, g: ground.Ground, sec: Section, width: float = 420.0) -> Scene:
    """The cross-section through the chosen boreholes: columns at true position, units between them. Boundaries are
    dashed, because between boreholes they are interpolated."""
    cut = ground.cut(p, g, [p.hole(i) for i in sec.holes if p.hole(i)])
    margin, x0 = 10.0, 38.0
    usable = width - 2 * x0
    n_len = nice_scale(max(cut.length, 1.0), usable)
    sx = 1000 / n_len
    x0 = (width - cut.length * sx) / 2
    z_top = max(cut.ground)
    z_bot = min([b for row in cut.bases for b in row] + [h.z - h.depth for h, _ in cut.holes])
    ex = max(1.0, sec.exaggeration)
    n_h = n_len / ex
    sy = 1000 / n_h
    span = max(z_top - z_bot, .5)
    top = 28.0
    y_end = top + span * sy
    units = [u for u in g.units]
    rows = math.ceil((len(units) + 2) / 3)
    height = y_end + 16 + rows * 7 + 34
    s = Scene(width, height)

    def px(d):
        return x0 + d * sx

    def py(z):
        return top + (z_top - z) * sy

    # units as areas between the surfaces
    upper = cut.ground
    for k, u in enumerate(units):
        lower = cut.bases[k]
        start = None
        for i in range(len(cut.dist) + 1):  # each stretch in which the unit exists is an area of its own
            thick = i < len(cut.dist) and upper[i] - lower[i] > 1e-6
            if thick and start is None:
                start = max(i - 1, 0)
            if not thick and start is not None:
                end = min(i, len(cut.dist) - 1)
                pts = [(px(cut.dist[j]), py(upper[j])) for j in range(start, end + 1)]
                pts += [(px(cut.dist[j]), py(lower[j])) for j in range(end, start - 1, -1)]
                s.poly(pts, fill=lighten(u.colour, .45), colour=None, layer="FLAECHEN")
                edge = u.id in g.open_units  # not a boundary, only the depth to which the ground was explored
                s.poly([(px(cut.dist[j]), py(lower[j])) for j in range(start, end + 1)], closed=False,
                       width=.2 if edge else .3, colour=GREY if edge else INK, dash=(.4, 1) if edge else (2.2, 1.2),
                       layer="SCHICHTGRENZEN")
                start = None
        upper = lower
    s.poly([(px(d), py(z)) for d, z in zip(cut.dist, cut.ground)], closed=False, width=.5, layer="GELAENDE")
    if cut.water:
        s.poly([(px(d), py(z)) for d, z in cut.water], closed=False, width=.35, colour=BLUE, dash=(3, 1), layer="WASSER")
    # boreholes
    col_w = min(9.0, max(4.0, .5 * min([b[1] - a[1] for a, b in zip(cut.holes, cut.holes[1:])], default=30) * sx))
    last_label = {}
    for i, (h, d) in enumerate(cut.holes):
        cx = px(d)
        for la, a in zip(h.layers, h.tops()):
            y0, y1 = py(h.z - a), py(h.z - la.bottom)
            signature.column(s, la.soil, cx - col_w / 2, y0, col_w, y1 - y0)
            signature.consistency(s, la.state, cx + col_w / 2 + 1.4, y0, y1)
        y0 = py(h.z)
        s.line(cx, y0, cx, y0 - 3, .2)
        level = 0 if cx - last_label.get(0, -99) > 24 else 1
        last_label[level] = cx
        ly = top - 17 - 7 * (1 - level) if len(cut.holes) > 1 else top - 14
        s.line(cx, y0 - 3, cx, ly + 4, .1, GREY)
        s.text(cx, ly, h.name, 2.8, bold=True, anchor="middle")
        s.text(cx, ly + 2.8, f"{num(h.z)} m NHN", 1.9, anchor="middle")
        yb = py(h.z - h.depth)
        s.text(cx, yb + 2.8, f"{t('ET')} {num(h.depth)} m", 1.8, anchor="middle", colour=GREY)
        for wt in h.water:
            signature.water(s, wt.kind, cx - col_w / 2 - 2, py(h.z - wt.depth), 2.0)
        if h.id in g.estimated:  # unit bases below the final depth are estimated, not drilled
            s.text(cx + col_w / 2 + 2.4, yb + 3, "?", 3, bold=True, colour=RED)
    # axes
    _axis(s, x0 - 14, top, y_end, z_top, n_h / 1000, True)
    _axis(s, px(cut.length) + 14, top, y_end, z_top, n_h / 1000, True, side=1)
    s.text(x0 - 15, top - 3, "m NHN", 2, anchor="end")
    # chainage
    y = y_end + 6
    s.line(px(0), y, px(cut.length), y, .2)
    last_x = -99.0
    for h, d in cut.holes:
        s.line(px(d), y - 1, px(d), y + 1, .2)
        if px(d) - last_x > 11:
            s.text(px(d), y + 3.6, f"{num(d, 1)} m", 1.9, anchor="middle")
            last_x = px(d)
    # legend
    y += 9
    lw = (width - 2 * margin) / 3
    for i, u in enumerate(units):
        lx, ly = margin + (i % 3) * lw, y + (i // 3) * 7
        signature.column(s, soils.parse(u.code), lx, ly, 10, 5, colour=lighten(u.colour, .3))
        s.text(lx + 12, ly + 2.4, u.name, 2.3, bold=True)
        s.text(lx + 12, ly + 5, " · ".join(v for v in (soils.describe(soils.parse(u.code)), u.group) if v)[:62], 1.9,
               colour=GREY)
    i = len(units)
    lx, ly = margin + (i % 3) * lw, y + (i // 3) * 7
    s.line(lx, ly + 2.6, lx + 10, ly + 2.6, .3, dash=(2.2, 1.2))
    s.text(lx + 12, ly + 2.4, t("Schichtgrenze interpoliert"), 2.1)
    s.text(lx + 12, ly + 5, t("? = Unterkante unter der Endteufe, geschätzt"), 1.9, colour=GREY)
    i += 1
    lx, ly = margin + (i % 3) * lw, y + (i // 3) * 7
    s.line(lx, ly + 2.6, lx + 10, ly + 2.6, .2, colour=GREY, dash=(.4, 1))
    s.text(lx + 12, ly + 2.4, t("Ende der Erkundung"), 2.1)
    s.text(lx + 12, ly + 5, t("darunter keine Aussage"), 1.9, colour=GREY)
    ratio = num(ex, 0 if float(ex).is_integer() else 1)
    title_block(s, p, f"{t('Baugrundschnitt')} {sec.name}", [
        (t("Länge"), f"{num(cut.length, 1)} m"), (t("Längenmaßstab"), f"1 : {n_len}"),
        (t("Höhenmaßstab"), f"1 : {num(n_h, 0 if float(n_h).is_integer() else 1)}"), (t("Überhöhung"), t("{x}-fach", x=ratio)),
        (t("Höhensystem"), p.height_system)], margin, height - 30, width - 2 * margin)
    return s


# ---------------------------------------------------------------- site plan

def site_plan(p: Project, marked: Section | None = None, w: float = 190.0, h: float = 130.0) -> Scene:
    """The explorations in the coordinate grid with the section lines."""
    s = Scene(w, h)
    placed = [o for o in p.holes if o.x is not None and o.y is not None]
    if not placed:
        s.text(w / 2, h / 2, t("Noch keine Koordinaten"), 3, anchor="middle", colour=GREY)
        return s
    xs, ys = [o.x for o in placed], [o.y for o in placed]
    span_x, span_y = max(max(xs) - min(xs), 5.0), max(max(ys) - min(ys), 5.0)
    n = max(nice_scale(span_x, w - 60), nice_scale(span_y, h - 44))
    k = 1000 / n
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2

    def pt(x, y):
        return w / 2 + (x - mx) * k, h / 2 - (y - my) * k
    step = next((v for v in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000) if v * k >= 18), 10000)
    s.rect(8, 8, w - 16, h - 16, width=.25)
    x = math.ceil((mx - (w / 2 - 8) / k) / step) * step
    while pt(x, my)[0] < w - 8:
        s.line(pt(x, my)[0], 8, pt(x, my)[0], h - 8, .08, "#c5ccd6")
        s.text(pt(x, my)[0], h - 4.6, num(x, 0), 1.7, anchor="middle", colour=GREY)
        x += step
    y = math.ceil((my - (h / 2 - 8) / k) / step) * step
    while pt(mx, y)[1] > 8:
        s.line(8, pt(mx, y)[1], w - 8, pt(mx, y)[1], .08, "#c5ccd6")
        s.text(6.6, pt(mx, y)[1], num(y, 0), 1.7, anchor="middle", colour=GREY, rotate=90)
        y += step
    for sec in p.sections:
        line = [pt(o.x, o.y) for o in (p.hole(i) for i in sec.holes) if o and o.x is not None and o.y is not None]
        if len(line) > 1:
            on = marked is None or sec.id == marked.id
            s.poly(line, closed=False, width=.45 if on else .2, colour="#c2410c" if on else "#e0b49c", dash=(3, 1.2))
            s.text(line[0][0] - 3, line[0][1] - 3, sec.name, 2.2, colour="#c2410c" if on else "#e0b49c")
    for o in placed:
        x, y = pt(o.x, o.y)
        if o.is_probe:
            s.poly([(x - 1.5, y - 1.2), (x + 1.5, y - 1.2), (x, y + 1.5)], fill="#ffffff", width=.3)
        else:
            s.circle(x, y, 1.5, fill="#ffffff", width=.3, layer="AUFSCHLUESSE")
            s.circle(x, y, .5, fill=INK, colour=None, layer="AUFSCHLUESSE")
        s.text(x + 2.4, y - .4, o.name, 2.5, bold=True)
        if o.z is not None:
            s.text(x + 2.4, y + 2.4, f"{num(o.z)} m NHN", 1.8, colour=GREY)
    s.poly([(w - 15, 22), (w - 13, 13), (w - 11, 22), (w - 13, 20)], fill=INK)
    s.text(w - 13, 12, "N", 2.6, bold=True, anchor="middle")
    s.rect(10, h - 14, step * k, 1.2, fill=INK)
    s.text(10, h - 15, f"{num(step, 0)} m   (1 : {n})", 2)
    return s


def legend() -> Scene:
    """What the colours, signs and lines mean."""
    s = Scene(190, 128)
    s.text(8, 8, t("Bodenarten"), 3, bold=True)
    codes = ["Y", "X", "G", "gG", "mG", "fG", "S", "gS", "mS", "fS", "U", "T", "H", "F", "Mu", "A", "L", "Löl", "Lg", "Mg",
             "Kl", "Wk", "Sst", "Ust", "Tst", "Mst", "Kst", "Z"]
    for i, c in enumerate(codes):
        x, y = 8 + (i % 4) * 45, 12 + (i // 4) * 9
        signature.column(s, soils.parse(c), x, y, 10, 6)
        s.text(x + 12, y + 2.8, c, 2.3, bold=True)
        s.text(x + 12, y + 5.6, t(soils.KINDS[c].name), 1.9)
    y = 82
    s.text(8, y, t("Konsistenz und Lagerungsdichte (rechts der Säule)"), 2.6, bold=True)
    for i, st in enumerate(soils.CONSISTENCIES + soils.DENSITIES):
        x = 12 + i * 18
        signature.consistency(s, st, x, y + 3, y + 13)
        s.text(x, y + 16.6, t(st), 1.8, anchor="middle")
    y = 106
    for i, (k, name) in enumerate(WATER_KINDS.items()):
        x = 14 + i * 45
        signature.water(s, k, x, y + 2)
        s.text(x + 3, y + 1.4, t(name), 1.9)
    for i, (k, name) in enumerate(SAMPLE_KINDS.items()):
        x = 14 + i * 45
        signature.sample(s, k, x, y + 8, y + 10)
        s.text(x + 3, y + 9.8, t(name), 1.9)
    s.text(8, 124, t("' schwach (< 15 %)   * stark (> 30 %)   ? = Vorschlag der App, nicht im Labor bestimmt"), 1.9, colour=GREY)
    return s
