"""Explanatory drawings of the readme, the app's profile, section and trial sheets for the example project, and access to the calculated numbers."""
from __future__ import annotations

import math

from geo import cpt, example, filters, ground, series, trials
from geo.calc import footing
from geo.draw import curves, field_sheets, lab_sheets, sheets
from geo.draw.plot import RED, TEAL, curve, dots, frame
from geo.draw.scene import BLUE, GREY, INK, Scene
from geo.i18n import language, num, t

W = {"de": dict(total="totale Spannung σ", pore="Porenwasserdruck u", eff="wirksame Spannung σ'", gw="Grundwasser", depth="Tiefe [m]", sand="Sand, γ = 18, unter Wasser γ' = 10 kN/m³",
                tau="Scherfestigkeit τ", sig="wirksame Normalspannung σ'", friction="Reibung: σ' · tan φ'", cohesion="Kohäsion c'", undrained="undräniert: τ = cu, unabhängig von σ",
                wedge="1  aktiver Keil, sinkt mit", fan="2  Übergang, wird gedreht", passive="3  passiver Keil, wird angehoben", load="Last", q="Auflast γ · d",
                move="Wandbewegung", away="vom Boden weg", into="in den Boden hinein", rest="Erdruhedruck E0", active="aktiv Ea", pas="passiv Ep",
                char="charakteristischer Wert", e="Einwirkung Ek", r="Widerstand Rk", ed="Ed = Ek · γ", rd="Rd = Rk / γ", mu="μ = Ed / Rd ≤ 1", loads="Last wird vergrößert", res="Widerstand wird verkleinert",
                cone="Absenktrichter", well="Brunnen", reach="Reichweite R", before="Grundwasser vorher"),
     "en": dict(total="total stress σ", pore="pore pressure u", eff="effective stress σ'", gw="groundwater", depth="Depth [m]", sand="Sand, γ = 18, below water γ' = 10 kN/m³",
                tau="shear strength τ", sig="effective normal stress σ'", friction="friction: σ' · tan φ'", cohesion="cohesion c'", undrained="undrained: τ = cu, independent of σ",
                wedge="1  active wedge, sinks", fan="2  transition, is rotated", passive="3  passive wedge, is lifted", load="Load", q="Surcharge γ · d",
                move="Wall movement", away="away from the soil", into="into the soil", rest="pressure at rest E0", active="active Ea", pas="passive Ep",
                char="characteristic value", e="Action Ek", r="Resistance Rk", ed="Ed = Ek · γ", rd="Rd = Rk / γ", mu="μ = Ed / Rd ≤ 1", loads="load is increased", res="resistance is reduced",
                cone="Cone of depression", well="Well", reach="Reach R", before="Groundwater before")}


def _stress(w) -> Scene:
    s = Scene(170, 74)
    px, py = frame(s, 26, 10, 100, 54, (0, 160), (0, 8), "", "[kN/m²]", w["depth"], down=True)
    gw = 3.0
    s.rect(px(0), py(gw), 100, py(8) - py(gw), fill="#e8f2fa", colour=None)
    total = [(0, 0), (54, gw), (54 + 5 * 20, 8)]
    pore = [(0, 0), (0, gw), (50, 8)]
    eff = [(0, 0), (54, gw), (54 + 5 * 10, 8)]
    for pts, colour in ((total, INK), (pore, BLUE), (eff, RED)):
        curve(s, px, py, *zip(*pts), colour, .6)
    s.line(px(0), py(gw), px(160), py(gw), .3, BLUE, dash=(3, 1)), s.text(px(159), py(gw) - 1, w["gw"], 2.3, anchor="end", colour=BLUE)
    for i, (name, colour) in enumerate(((w["total"], INK), (w["pore"], BLUE), (w["eff"], RED))):
        s.line(131, 20 + 7 * i, 137, 20 + 7 * i, .7, colour), s.text(138.5, 20.8 + 7 * i, name, 2.2, colour=colour)
    s.text(26, 7, w["sand"], 2.4)
    s.text(px(54 + 5 * 20) - 5, py(8) - 1.5, num(154, 0), 2.3, True, "end"), s.text(px(50) - 4, py(8) - 1.5, "50", 2.3, True, "end", BLUE), s.text(px(104) - 4, py(8) - 1.5, num(104, 0), 2.3, True, "end", RED)
    return s


def _mohr(w) -> Scene:
    s = Scene(170, 66)
    x0, y0 = 28, 54
    s.line(x0, y0, x0 + 112, y0, .4), s.line(x0, y0, x0, 8, .4)
    s.text(x0 + 112, y0 + 5, w["sig"], 2.5, anchor="end"), s.text(x0 - 2, 6, w["tau"], 2.5)
    c, slope = 9, math.tan(math.radians(20))
    s.line(x0, y0 - c, x0 + 108, y0 - c - 108 * slope, .8, TEAL)
    s.line(x0, y0 - c, x0 + 108, y0 - c, .25, GREY, dash=(2, 1.2))
    s.line(x0, y0 - 30, x0 + 108, y0 - 30, .6, RED, dash=(3, 1.5)), s.text(x0 + 2, y0 - 31.5, w["undrained"], 2.4, colour=RED)
    s.line(x0 + 78, y0, x0 + 78, y0 - c, .5, GREY), s.text(x0 + 80, y0 - 3.5, w["cohesion"], 2.4)
    s.line(x0 + 78, y0 - c, x0 + 78, y0 - c - 78 * slope, .5, TEAL), s.text(x0 + 80, y0 - c - 9, w["friction"], 2.4, colour=TEAL)
    s.text(x0 + 100, y0 - c - 108 * slope + 1, "τ = c' + σ' · tan φ'", 2.6, True, "end", colour=TEAL)
    return s


def _slip(w) -> Scene:
    s = Scene(170, 66)
    b, phi, k = 2.0, 30.0, 11.0
    pts = footing.slip_figure(b, phi)
    x0, y0 = 38, 20
    at = [(x0 + x * k, y0 + z * k) for x, z in pts]
    s.rect(8, y0, 154, 40, fill="#fdf6e3", colour=None)
    s.poly(at, fill="#cfe3e8", width=.5, colour=TEAL)
    tip, pole = at[1], (x0 + b * k, y0)
    end = at[-2]
    s.poly([(x0, y0), tip, pole], fill="#8fbcc7", width=.35, colour=TEAL)
    s.poly([pole, end, at[-1]], fill="#b8d8b6", width=.35, colour=TEAL)
    s.rect(x0, y0 - 7, b * k, 7, fill="#c9ced4")
    for i in range(12):
        x = pole[0] + 6 + i * 9
        if x < 160:
            s.line(x, y0 - 7, x, y0 - 1, .25, GREY), s.poly([(x - .7, y0 - 2), (x + .7, y0 - 2), (x, y0 - .4)], fill=GREY, colour=None)
    s.text(pole[0] + 60, y0 - 9, w["q"], 2.4, anchor="middle", colour=GREY)
    s.line(x0 + b * k / 2, 3, x0 + b * k / 2, y0 - 8, .7, RED), s.poly([(x0 + b * k / 2 - 1.2, y0 - 10), (x0 + b * k / 2 + 1.2, y0 - 10), (x0 + b * k / 2, y0 - 7.2)], fill=RED, colour=None)
    s.text(x0 + b * k / 2 + 2, 6, w["load"], 2.5, colour=RED)
    s.text((x0 + tip[0] + pole[0]) / 3, y0 + 7, "1", 3.4, True, "middle"), s.text(pole[0] + 9, y0 + 13, "2", 3.4, True, "middle"), s.text((pole[0] + end[0] + at[-1][0]) / 3, y0 + 7, "3", 3.4, True, "middle")
    for i, key in enumerate(("wedge", "fan", "passive")):
        s.text(12, y0 + 27 + 5 * i, w[key], 2.5)
    return s


def _earth(w) -> Scene:
    s = Scene(170, 62)
    x0, y0 = 60, 52
    s.line(20, y0, 152, y0, .4), s.line(x0, y0 + 1, x0, 6, .3, GREY, dash=(2, 1))
    pts = [(20, 43), (34, 43), (44, 42.2), (52, 40), (x0, 35)]
    right = [(x0 + 88 * u, 35 - 27 * (1 - math.exp(-3.2 * u))) for u in [i / 40 for i in range(41)]]
    s.poly(pts + right, closed=False, width=.9, colour=TEAL)
    s.circle(x0, 35, 1, fill=RED, colour=None), s.text(x0 + 2.5, 38.5, w["rest"], 2.5, colour=RED)
    s.text(21, 40.5, w["active"], 2.6, True), s.text(148, 7, w["pas"], 2.6, True, "end")
    s.text(21, y0 + 5, "← " + w["away"], 2.3), s.text(152, y0 + 5, w["into"] + " →", 2.3, anchor="end"), s.text(x0, y0 + 5, w["move"], 2.4, True, "middle")
    return s


def _safety(w) -> Scene:
    s = Scene(170, 40)
    k = 1.05
    for i, (name, lo, hi, d, colour, note) in enumerate(((w["e"], 60, 81, w["ed"], RED, w["loads"]), (w["r"], 90, 126, w["rd"], TEAL, w["res"]))):
        y = 6 + 14 * i
        s.text(4, y + 4.5, name, 2.5, True, colour=colour)
        s.rect(32, y, (lo if i == 0 else 90) * k, 7, fill=colour, colour=None)
        if i == 0:
            s.rect(32 + lo * k, y, 21 * k, 7, fill="#f3c1ad", colour=colour)
            s.text(34 + 81 * k, y + 4.6, f"{d}   {note}", 2.2)
        else:
            s.rect(32 + 90 * k, y, 0 * k + 8, 7, fill="#cfe3e8", colour=colour)
            s.text(34 + 98 * k, y + 4.6, note, 2.2), s.text(34, y + 4.6, d, 2.3, True, colour="#ffffff")
    s.text(32, 38, w["mu"], 2.8, True)
    return s


def _cone(w) -> Scene:
    s = Scene(170, 60)
    y0, bottom, xm = 16, 50, 85
    s.rect(8, y0, 154, bottom - y0, fill="#e8f2fa", colour=None), s.rect(8, bottom, 154, 4, fill="#c79ac8", colour=None)
    f = lambda r: y0 + 22 * max(0, math.log(70 / max(r, 2)) / math.log(35))  # noqa: E731
    left = [(xm - r, f(r)) for r in [70 - i for i in range(69)]]
    right = [(xm + r, f(r)) for r in range(2, 71)]
    s.poly([(8, y0), *left, *right, (162, y0), (162, 8), (8, 8)], fill="#fdf6e3", colour=None)
    s.poly([(8, y0), *left], closed=False, width=.6, colour=BLUE), s.poly([*right, (162, y0)], closed=False, width=.6, colour=BLUE)
    s.line(8, y0, 162, y0, .25, BLUE, dash=(2, 1.5)), s.line(8, 8, 162, 8, .4)
    s.rect(xm - 2, 4, 4, bottom - 4, fill="#ffffff", width=.35)
    s.text(xm + 4, 6, w["well"], 2.4), s.text(12, y0 - 1.5, w["before"], 2.3, colour=BLUE), s.text(xm + 22, 32, w["cone"], 2.6, True, colour=BLUE)
    s.line(xm, 57, xm + 70, 57, .25), s.line(xm, 55.5, xm, 58.5, .25), s.line(xm + 70, 55.5, xm + 70, 58.5, .25), s.text(xm + 35, 56, w["reach"], 2.3, anchor="middle")
    return s


def make(lang: str) -> dict[str, Scene]:
    w, p = W[lang], example.project()
    g = ground.build(p)
    out = {"stress": _stress(w), "mohr": _mohr(w), "slip": _slip(w), "earth": _earth(w), "safety": _safety(w), "cone": _cone(w),
           "profile": sheets.profile(p, p.holes[0], sheet=False), "section": sheets.section(p, g, p.sections[0], 240.0), "plan": sheets.site_plan(p, p.sections[0])}
    first, last = p.lab[0], p.lab[-1]
    out["grading"] = curves.grading_sheet([(o.name, o.curve) for o in (first, last)])
    f = filters.design(first.curve, last.curve, (first.name, last.name))
    out["filter"] = curves.grading_sheet([(o.name, o.curve) for o in (first, last)], (*f.band, t("zulässig für D15")))
    for trial in p.trials:
        out[trial.kind] = lab_sheets.sheet(trial.kind, trial.name, trials.evaluate(trial.kind, trial.data))
    h = next(h for h in p.holes if h.kind == "CPT")
    out["cpt"] = field_sheets.cpt_sheet(h.name, cpt.evaluate([[z, q, *r[1:]] for (z, q), r in zip(h.probe, h.friction)], 3.1), 3.1)
    m = p.series[1]
    out["series"] = field_sheets.series_sheet([(m.name, m.kind, series.evaluate(m.kind, m.rows, m.warn, m.alarm))], (m.warn, m.alarm))
    return out


class Values:
    """Numbers for the text: ``v("footing", "R_v,k")`` gives value and unit of a calculation step, ``v.how(...)`` its formula, ``v.mu("footing", 3)`` a check."""
    def __init__(self, results):
        self.results = results
        self.trials = {o.kind: trials.evaluate(o.kind, o.data) for o in example.project().trials}

    def _step(self, key, label, nth):
        found = [s for s in self.results[key].trace.steps if s.label.strip() in (label, t(label) if language() != "de" else label)]
        if len(found) <= nth:
            raise KeyError((key, label, [s.label for s in self.results[key].trace.steps]))
        return found[nth]

    def __call__(self, key, label, nth=0) -> str:
        return self._step(key, label, nth).value

    def how(self, key, label, nth=0) -> str:
        return self._step(key, label, nth).formula

    def mu(self, key, i) -> str:
        return num(self.results[key].checks[i].mu)

    def trial(self, kind) -> str:
        return self.trials[kind].answer

    def value(self, kind, i) -> str:
        return self.trials[kind].values[i][1]

    t = staticmethod(t)

    @property
    def de(self) -> bool:
        return language() == "de"

    def value2(self, key, i) -> str:
        return self.results[key].values[i][1]

    def forecast(self) -> str:
        m = example.project().series[1]
        return next(b for a, b in series.evaluate(m.kind, m.rows, m.warn, m.alarm).values if a == t("Endsetzung, Prognose"))

    def group(self) -> str:
        return self._step("group", "F2 – F3", 0).value

    def factors(self, head, names, uses) -> list:
        from geo.calc.trace import FACTORS
        keys = ("g", "q", "rv", "rh", "pile", "m", "u_dst", "u_stb", "h_unf")
        return [head] + [[name, *(num(FACTORS[s][k]) for s in ("BS-P", "BS-T", "BS-A")), use] for k, name, use in zip(keys, names, uses)]

    def typical(self, head) -> list:
        from geo import params
        out = [head]
        for group, state in (("GW", "dicht"), ("SE", "locker"), ("SE", "mitteldicht"), ("SU", "mitteldicht"), ("UL", "steif"), ("TL", "weich"), ("TL", "steif"), ("TA", "steif"), ("OU", "weich"), ("HN", "weich")):
            o = params.typical(group, state)
            span = lambda r, d=0: "–" if r is None else num(r[0], d) if r[0] == r[1] else f"{num(r[0], d)} – {num(r[1], d)}"  # noqa: E731
            out.append([group, t(state), f"{num(o.gamma, 1)} / {num(o.gamma_sub, 1)}", span(o.phi, 1), span(o.c), span(o.cu), num(o.es, 1) if o.es else "–", "–" if not o.kf else f"{o.kf[1]:.0e} – {o.kf[0]:.0e}"])
        return out
