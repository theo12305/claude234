"""Earth pressure (DIN 4085) and retaining wall: cantilever wall (Winkelstützwand) or gravity wall. The loads in the
base go into the checks of the shallow foundation (footing.py).

Depths y are measured downwards from the top of the wall. The back of the wall (or the fictitious plane through the
heel) is vertical; the ground behind rises with the angle beta.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from geo.calc import footing
from geo.calc.footing import CONCRETE, Loads
from geo.calc.trace import FACTORS, WATER, Check, Refusal, Soil, Trace, cuts, need, stress
from geo.i18n import num, t


def kagh(phi: float, delta: float = 0.0, beta: float = 0.0) -> float:
    """Horizontal active earth pressure coefficient (Coulomb/Müller-Breslau, vertical wall). Degrees."""
    if beta > phi + 1e-9:
        raise Refusal(t("Die Geländeneigung ist größer als der Reibungswinkel."))
    p, d, b = (math.radians(v) for v in (phi, delta, beta))
    root = math.sqrt(max(math.sin(p + d) * math.sin(p - b), 0.0) / (math.cos(b) * math.cos(d)))
    return (math.cos(p) / (1 + root)) ** 2


def kach(phi: float, delta: float = 0.0, beta: float = 0.0) -> float:
    """Coefficient of the cohesion for the horizontal active earth pressure, e = ... - c * kach."""
    p, d, b = (math.radians(v) for v in (phi, delta, beta))
    return 2 * math.cos(b) * math.cos(p) * math.cos(d) / (1 + math.sin(p + d - b))


@dataclass
class Pressure:
    """Horizontal active earth pressure on the vertical plane, characteristic."""
    rows: list[tuple[float, float, str, float, float, float, float]]  # y0, y1, layer, eg0, eg1, eq0, eq1 [kN/m²]
    eg: float       # kN/m, from soil weight and cohesion
    eq: float       # kN/m, from the surcharge
    yg: float       # depth of the resultants
    yq: float
    eg_v: float     # vertical parts
    eq_v: float
    minimum: list[str]  # layers where the minimum earth pressure governs


def active(layers: list[Soil], water: float | None, height: float, p: float, beta: float, wall_friction: float | None
           ) -> Pressure:
    """Active earth pressure down to ``height``. ``wall_friction``: share of phi used as delta, None = delta equals
    beta (fictitious plane). Cohesive layers get at least the pressure of phi = 40°, c = 0."""
    if layers[-1].bottom < height - 1e-6:
        raise Refusal(t("Die Schichten hinter der Wand sind nicht bis zur Sohle bekannt."))
    rows, eg = [], [0.0, 0.0, 0.0]  # force, moment about the top, vertical part
    eq, minimum = [0.0, 0.0, 0.0], []
    for y0, y1, la, gamma in cuts(layers, water, 0.0, height):
        need(la, "phi", "c")
        delta = beta if wall_friction is None else wall_friction * la.phi
        k, kc = kagh(la.phi, delta, beta), kach(la.phi, delta, beta)
        s0, s1 = stress(layers, water, y0), stress(layers, water, y1)
        a0, a1 = s0 * k - la.c * kc, s1 * k - la.c * kc
        force, moment, pts = _positive(y0, y1, a0, a1)
        if la.c > 0:
            km = kagh(max(40.0, la.phi), delta if wall_friction is None else wall_friction * 40.0, beta)
            low = _positive(y0, y1, s0 * km, s1 * km)
            if low[0] > force:
                force, moment, pts = low
                if la.name not in minimum:
                    minimum.append(la.name)
        q = p * k
        rows += [(u0, u1, la.name, v0, v1, q, q) for u0, u1, v0, v1 in pts]
        tan = math.tan(math.radians(delta))
        eg[0] += force
        eg[1] += moment
        eg[2] += force * tan
        eq[0] += q * (y1 - y0)
        eq[1] += q * (y1 - y0) * (y0 + y1) / 2
        eq[2] += q * (y1 - y0) * tan
    return Pressure(rows, eg[0], eq[0], eg[1] / eg[0] if eg[0] else height, eq[1] / eq[0] if eq[0] else height, eg[2],
                    eq[2], minimum)


def _positive(y0, y1, a0, a1):
    """Force and moment about the top of a linear pressure, without its negative (tension) part."""
    if a0 <= 0 and a1 <= 0:
        return 0.0, 0.0, [(y0, y1, 0.0, 0.0)]
    pts = [(y0, y1, a0, a1)]
    if a0 < 0 or a1 < 0:
        y = y0 + (y1 - y0) * (0 - a0) / (a1 - a0)
        pts = [(y0, y, 0.0, 0.0), (y, y1, 0.0, a1)] if a0 < 0 else [(y0, y, a0, 0.0), (y, y1, 0.0, 0.0)]
    force = moment = 0.0
    for u0, u1, v0, v1 in pts:
        h = u1 - u0
        force += (v0 + v1) / 2 * h
        moment += v0 * h * (u0 + h / 2) + (v1 - v0) * h / 2 * (u0 + 2 * h / 3)
    return force, moment, pts


@dataclass
class Wall:
    kind: str = "winkel"        # "winkel" or "gewicht"
    height: float = 3.0         # base to top [m]
    width: float = 2.2          # of the base
    toe: float = .5             # in front of the stem
    stem: float = .3            # stem thickness; gravity wall: width at the top
    slab: float = .35           # thickness of the base slab (cantilever wall)
    beta: float = 0.0           # slope of the ground behind [°]

    @property
    def heel(self) -> float:
        return self.width - self.toe - self.stem if self.kind == "winkel" else 0.0

    def outline(self) -> list[tuple[float, float]]:
        """x from the front edge of the base, y down from the top of the wall."""
        h, b = self.height, self.width
        if self.kind == "gewicht":  # vertical back, inclined front
            return [(b - self.stem, 0), (b, 0), (b, h), (0, h)]
        s0, s1, y = self.toe, self.toe + self.stem, h - self.slab
        return [(s0, 0), (s1, 0), (s1, y), (b, y), (b, h), (0, h), (0, y), (s0, y)]


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    settlement: footing.Settlement | None
    pressure: Pressure


def design(w: Wall, back: list[Soil], ground: list[Soil], front: float, p: float, situation: str = "BS-P",
           water_back: float = 0.0, water_front: float = 0.0, ground_water: float | None = None, precast: bool = False
           ) -> Result:
    """``back``: layers behind the wall from its top. ``ground``: layers in front, from the ground level there; the base
    lies ``front`` m below it. ``water_back``, ``water_front``: water levels above the base [m]."""
    if w.kind == "winkel" and w.heel < 0 or min(w.height, w.width, w.stem) <= 0 or w.toe < 0:
        raise Refusal(t("Die Abmessungen der Wand passen nicht zusammen."))
    if w.kind == "winkel" and not 0 < w.slab < w.height or w.kind == "gewicht" and w.stem > w.width:
        raise Refusal(t("Die Abmessungen der Wand passen nicht zusammen."))
    if not 0 <= water_front <= water_back <= w.height:
        raise Refusal(t("Wasserstände: vorn nicht höher als hinten, hinten nicht über der Wandkrone."))
    if front <= 0 or front >= w.height:
        raise Refusal(t("Die Einbindetiefe vorn muss zwischen 0 und der Wandhöhe liegen."))
    if p < 0 or not 0 <= w.beta < 45:
        raise Refusal(t("Auflast oder Geländeneigung ist nicht zulässig."))
    f = FACTORS[situation]
    slope = math.tan(math.radians(w.beta))
    rise = w.heel * slope
    full = w.height + rise                                       # height of the pressure plane
    lifted = [Soil(**{**vars(la), "top": la.top + (rise if i else 0), "bottom": la.bottom + rise}) for i, la in enumerate(back)]
    water = full - water_back if water_back > 0 else None
    press = active(lifted, water, full, p, w.beta, None if w.kind == "winkel" else 2 / 3)
    tr, notes = Trace(), []
    b, c = w.width, w.width / 2

    # weights: (force, distance from the front edge)
    out = w.outline()
    area = cx = 0.0
    for (x0, y0), (x1, y1) in zip(out, out[1:] + out[:1]):
        cross = x0 * y1 - x1 * y0
        area += cross / 2
        cx += (x0 + x1) * cross / 6
    concrete, x_con = abs(area) * CONCRETE, cx / area
    soil = x_soil = 0.0
    if w.heel > 0:
        bottom = full - w.slab
        rect = sum((y1 - y0) * (g + (WATER if water is not None and y0 >= water - 1e-9 else 0))
                   for y0, y1, _, g in cuts(lifted, water, rise, bottom)) * w.heel
        wedge = lifted[0].gamma * w.heel * rise / 2
        soil = rect + wedge
        x_soil = (rect * (b - w.heel / 2) + wedge * (b - w.heel / 3)) / soil
    # water: pressure behind and in front, uplift as a trapezoid
    push = WATER * (water_back ** 2 - water_front ** 2) / 2
    m_push = WATER * (water_back ** 3 - water_front ** 3) / 6
    uplift = WATER * (water_back + water_front) / 2 * b
    x_up = b * (2 * water_back + water_front) / (3 * (water_back + water_front)) if water_back > 0 else c

    # permanent and variable loads in the base; moments about its centre, positive towards the front
    v_g = concrete + soil + press.eg_v - uplift
    m_g = (press.eg * (full - press.yg) + m_push - concrete * (x_con - c) - soil * (x_soil - c) - press.eg_v * (b - c)
           + uplift * (x_up - c))
    g = Loads(v_g, press.eg + push, 0, m_g, 0)
    on_heel = p * w.heel
    q_behind = Loads(press.eq_v, press.eq, 0, press.eq * (full - press.yq) - press.eq_v * (b - c), 0)
    q_all = q_behind + Loads(on_heel, 0, 0, -on_heel * (b - w.heel / 2 - c), 0)

    tr.head(t("Erddruck auf die senkrechte Ebene, charakteristisch, je m Wand"))
    for y0, y1, name, e0, e1, q0, _ in press.rows:
        tr.add(f"{name} {num(y0)}–{num(y1)} m", t("aus Eigenlast oben; unten; aus Auflast"),
               f"{num(e0, 1)}; {num(e1, 1)}; {num(q0, 1)}", "kN/m²")
    tr.add("E_ah,G", t("in {y:.2f} m Tiefe", y=press.yg), press.eg, "kN/m", 1)
    tr.add("E_ah,Q", t("in {y:.2f} m Tiefe", y=press.yq), press.eq, "kN/m", 1)
    tr.add("E_av,G; E_av,Q", "E_ah · tan δ", f"{num(press.eg_v, 1)}; {num(press.eq_v, 1)}", "kN/m")
    if push:
        tr.add(t("Wasserdruck"), "γ_w · (h_h² − h_v²) / 2", push, "kN/m", 1)
        tr.add(t("Sohlwasserdruck"), "γ_w · (h_h + h_v) / 2 · b", uplift, "kN/m", 1)
    tr.add(t("Eigengewicht Wand"), f"25 · {num(abs(area))}", concrete, "kN/m", 1)
    if soil:
        tr.add(t("Boden auf dem Sporn"), "", soil, "kN/m", 1)
    if press.minimum:
        notes.append(t("Mindesterddruck (φ = 40°, c = 0) maßgebend in: {names}", names=", ".join(press.minimum)))

    # overturning about the front edge: driving and resisting parts kept apart
    if v_g <= 0:
        raise Refusal(t("Der Auftrieb ist größer als die ständigen Lasten."))
    dst = f["g_dst"] * (press.eg * (full - press.yg) + m_push + uplift * x_up) + f["q_dst"] * press.eq * (full - press.yq)
    stb = f["g_stb"] * (concrete * x_con + soil * x_soil + press.eg_v * b)
    tr.head(t("Kippen um die Vorderkante (EQU)"))
    tr.add("M_dst,d", f"{num(f['g_dst'])} · M_G + {num(f['q_dst'])} · M_Q", dst, "kNm/m", 1)
    tr.add("M_stb,d", f"{num(f['g_stb'])} · M_G,stb", stb, "kNm/m", 1)
    checks = [Check(t("Kippen"), dst / stb)]

    gw = front - water_front if water_front > 0 else ground_water
    if gw is not None:
        gw = min(gw, front) if water_back > 0 else gw
    results = []
    for name, q in ((t("Auflast nur hinter dem Sporn"), q_behind), (t("Auflast bis zur Wand"), q_all)):
        results.append((name, footing.design(ground, gw, None, b, front, 0.0, g, q, situation, precast, in_base=True,
                                             tilt=False)))
        if on_heel < 1e-9:
            break
    name, worst = max(results, key=lambda r: max(ch.mu for ch in r[1].checks))
    if p > 0 and len(results) > 1:
        tr.head(t("Maßgebende Stellung der Auflast: {name}", name=name))
    tr.steps += worst.trace.steps
    by_name: dict[str, Check] = {}
    for _, r in results:  # every check with its own most unfavourable position of the surcharge
        for ch in r.checks:
            if ch.name not in by_name or ch.mu > by_name[ch.name].mu:
                by_name[ch.name] = ch
    checks += by_name.values()
    sett = max((r.settlement for _, r in results if r.settlement), key=lambda s: s.s, default=None)
    notes += [n for n in worst.notes if n not in notes]
    notes.append(t("Nicht berechnet: Bemessung des Betons, Geländebruch der Wand (Modul Böschung), Verdichtungserddruck."))
    return Result(checks, tr, notes, sett, press)
