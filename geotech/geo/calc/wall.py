"""Earth pressure (DIN 4085) and retaining wall: cantilever wall (Winkelstützwand), gravity wall, gabion wall and underpinning. The loads in the
base go into the checks of the shallow foundation (footing.py).

Depths y are measured downwards from the top of the wall. The back of the wall (or the fictitious plane through the
heel) is vertical; the ground behind rises with the angle beta.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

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


def active(layers: list[Soil], water: float | None, height: float, p: float, beta: float, wall_friction: float | None,
           raised: float = 0.0) -> Pressure:
    """Active earth pressure down to ``height``. ``wall_friction``: share of phi used as delta, None = delta equals
    beta (fictitious plane). Cohesive layers get at least the pressure of phi = 40°, c = 0. ``raised``: share of the
    pressure at rest, (1 - raised) * Ea + raised * E0."""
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
        tan = math.tan(math.radians(delta))
        if raised > 0:      # the wall friction counts for the active share only
            k0 = 1 - math.sin(math.radians(la.phi))
            rest = [(s0 + (s1 - s0) * (u - y0) / (y1 - y0)) * k0 for u0, u1, *_ in pts for u in (u0, u1)]
            pts = [(u0, u1, (1 - raised) * v0 + raised * rest[2 * i], (1 - raised) * v1 + raised * rest[2 * i + 1]) for i, (u0, u1, v0, v1) in enumerate(pts)]
            both = [_positive(*row) for row in pts]
            tan *= (1 - raised) * force / max(sum(v[0] for v in both), 1e-9)
            force, moment = sum(v[0] for v in both), sum(v[1] for v in both)
            q = p * ((1 - raised) * k + raised * k0)
        rows += [(u0, u1, la.name, v0, v1, q, q) for u0, u1, v0, v1 in pts]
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
    kind: str = "winkel"        # "winkel", "gewicht", "gabione" or "unterfangung"
    height: float = 3.0         # base to top [m]
    width: float = 2.2          # of the base
    toe: float = .5             # in front of the stem
    stem: float = .3            # stem thickness; gravity wall: width at the top
    slab: float = .35           # thickness of the base slab (cantilever wall)
    beta: float = 0.0           # slope of the ground behind [°]
    courses: list[float] = field(default_factory=list)   # gabion wall: widths from the top course to the base
    course: float = 1.0         # their height
    stepped: str = "front"      # steps at the "front" or the "back"
    unit: float = CONCRETE      # unit weight of the wall [kN/m³]
    joint: float = 30.0         # friction angle in the joints between the courses [°]
    top: tuple[float, float, float] = (0.0, 0.0, 0.0)    # underpinning: V_G, V_Q [kN/m] and their distance from the front edge
    raised: float = 0.0         # share of the earth pressure at rest

    @property
    def heel(self) -> float:
        if self.kind == "gabione":
            return self.width - self.stem if self.stepped == "back" else 0.0
        return self.width - self.toe - self.stem if self.kind == "winkel" else 0.0

    def outline(self) -> list[tuple[float, float]]:
        """x from the front edge of the base, y down from the top of the wall."""
        h, b = self.height, self.width
        if self.kind == "unterfangung":
            return [(0, 0), (b, 0), (b, h), (0, h)]
        if self.kind == "gabione":
            side = [p for i, w in enumerate(self.courses) for p in ((w, i * self.course), (w, (i + 1) * self.course))]
            if self.stepped == "back":
                return [(0, 0), *side, (0, h)]
            return [(b, 0), (b, h), *((b - w, y) for w, y in reversed(side))]
        if self.kind == "gewicht":  # vertical back, inclined front
            return [(b - self.stem, 0), (b, 0), (b, h), (0, h)]
        s0, s1, y = self.toe, self.toe + self.stem, h - self.slab
        return [(s0, 0), (s1, 0), (s1, y), (b, y), (b, h), (0, h), (0, y), (s0, y)]

    def soil(self) -> list[tuple[float, float, float]]:
        """Strips of soil that rest on the wall: y0, y1, x of their front edge; they end at the heel."""
        if self.heel <= 0:
            return []
        if self.kind == "gabione":
            return [(i * self.course, (i + 1) * self.course, w) for i, w in enumerate(self.courses) if w < self.width]
        return [(0.0, self.height - self.slab, self.width - self.heel)]


def gabion(widths: list[float], course: float = 1.0, stepped: str = "front", unit: float = 17.0, joint: float = 30.0, beta: float = 0.0) -> Wall:
    """``widths`` from the top course to the base."""
    if not widths or min(widths) <= 0 or course <= 0 or any(b < a - 1e-9 for a, b in zip(widths, widths[1:])):
        raise Refusal(t("Gabionen: Jede Lage muss mindestens so breit sein wie die Lage darüber."))
    if not 0 < joint < 60 or unit <= 0:
        raise Refusal(t("Gabionen: Wichte und Fugenreibung prüfen."))
    return Wall("gabione", len(widths) * course, widths[-1], 0.0, widths[0], .35, beta, list(widths), course, stepped, unit, joint)


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    settlement: footing.Settlement | None
    pressure: Pressure


def joints(w: Wall, back: list[Soil], p: float, f: dict, water: float) -> tuple[list[Check], list[tuple]]:
    """Every joint between the courses of a gabion wall: sliding (GEO-2) and position of the resultant (kern widths)."""
    rows = []
    slope = math.tan(math.radians(w.beta))
    for i in range(1, len(w.courses)):
        y, b = i * w.course, w.courses[i - 1]
        heel = b - w.courses[0] if w.stepped == "back" else 0.0
        part = Wall("gabione", y, b, 0.0, w.courses[0], .35, w.beta, w.courses[:i], w.course, w.stepped, w.unit, w.joint)
        g, x_g, soil, x_soil, lifted, wl, full = _weights(part, back, max(water - (w.height - y), 0.0))
        pr = active(lifted, wl, full, p, w.beta, 2 / 3 if w.stepped == "front" else None)
        up = WATER * max(water - (w.height - y), 0.0) * b
        n_g = g + soil + pr.eg_v - up
        m_g = pr.eg * (full - pr.yg) - g * (x_g - b / 2) - soil * (x_soil - b / 2) - pr.eg_v * b / 2
        n_q, m_q = pr.eq_v, pr.eq * (full - pr.yq) - pr.eq_v * b / 2
        if n_g <= 0:
            raise Refusal(t("Der Auftrieb ist größer als die ständigen Lasten."))
        t_d = f["g"] * pr.eg + f["q"] * pr.eq
        r_d = n_g * math.tan(math.radians(w.joint)) / f["rh"]
        e_g, e = m_g / n_g, (m_g + m_q) / (n_g + n_q)
        rows.append((y, b, n_g, t_d, r_d, abs(e_g) / (b / 6), abs(e) / (b / 3), t_d / r_d if r_d else 99.0))
    if not rows:
        return [], []
    slide = max(rows, key=lambda v: v[7])
    kern = max(rows, key=lambda v: max(v[5], v[6]))
    return [Check(t("Gleiten in der Lagerfuge"), slide[7], t("Fuge in {y:.2f} m Tiefe", y=slide[0])),
            Check(t("Klaffen der Lagerfuge"), max(kern[5], kern[6]), t("Fuge in {y:.2f} m Tiefe", y=kern[0]))], rows


def _weights(w: Wall, back: list[Soil], water_back: float):
    """Weight of the wall and of the soil on it with their distance from the front edge, and the ground behind the pressure plane."""
    slope = math.tan(math.radians(w.beta))
    rise, b = w.heel * slope, w.width
    full = w.height + rise                                       # height of the pressure plane
    lifted = [Soil(**{**vars(la), "top": la.top + (rise if i else 0), "bottom": la.bottom + rise}) for i, la in enumerate(back)]
    water = full - water_back if water_back > 0 else None
    out = w.outline()
    area = cx = 0.0
    for (x0, y0), (x1, y1) in zip(out, out[1:] + out[:1]):
        cross = x0 * y1 - x1 * y0
        area += cross / 2
        cx += (x0 + x1) * cross / 6
    soil = moment = 0.0
    for y0, y1, x0 in w.soil():
        part = sum((v1 - v0) * (g + (WATER if water is not None and v0 >= water - 1e-9 else 0))
                   for v0, v1, _, g in cuts(lifted, water, rise + y0, rise + y1)) * (b - x0)
        soil, moment = soil + part, moment + part * (b + x0) / 2
    if w.heel > 0:
        wedge = lifted[0].gamma * w.heel * rise / 2
        soil, moment = soil + wedge, moment + wedge * (b - w.heel / 3)
    return abs(area) * w.unit, cx / area, soil, moment / soil if soil else 0.0, lifted, water, full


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
    concrete, x_con, soil, x_soil, lifted, water, full = _weights(w, back, water_back)
    inclined = w.kind == "winkel" or w.kind == "gabione" and w.stepped == "back"      # fictitious plane through the heel
    press = active(lifted, water, full, p, w.beta, None if inclined else 2 / 3, w.raised)
    tr, notes = Trace(), []
    b, c = w.width, w.width / 2
    v_top, q_top, x_top = w.top
    if min(v_top, q_top) < 0 or not 0 <= x_top <= b:
        raise Refusal(t("Die Last aus dem Bauwerk muss nach unten und auf die Unterfangung wirken."))

    # water: pressure behind and in front, uplift as a trapezoid
    push = WATER * (water_back ** 2 - water_front ** 2) / 2
    m_push = WATER * (water_back ** 3 - water_front ** 3) / 6
    uplift = WATER * (water_back + water_front) / 2 * b
    x_up = b * (2 * water_back + water_front) / (3 * (water_back + water_front)) if water_back > 0 else c

    # permanent and variable loads in the base; moments about its centre, positive towards the front
    v_g = concrete + soil + press.eg_v - uplift + v_top
    m_g = (press.eg * (full - press.yg) + m_push - concrete * (x_con - c) - soil * (x_soil - c) - press.eg_v * (b - c)
           + uplift * (x_up - c) - v_top * (x_top - c))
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
    tr.add(t("Eigengewicht Wand"), f"{num(w.unit, 1)} · {num(concrete / w.unit)}", concrete, "kN/m", 1)
    if soil:
        tr.add(t("Boden auf dem Sporn"), "", soil, "kN/m", 1)
    if v_top or q_top:
        tr.add(t("Last aus dem Bauwerk V_G; V_Q"), t("{x:.2f} m hinter der Vorderkante", x=x_top), f"{num(v_top, 1)}; {num(q_top, 1)}", "kN/m")
    if w.raised:
        notes.append(t("Erhöhter aktiver Erddruck: {a:.0f} % Erdruhedruck, {b:.0f} % aktiver Erddruck.", a=100 * w.raised, b=100 - 100 * w.raised))
    if press.minimum:
        notes.append(t("Mindesterddruck (φ = 40°, c = 0) maßgebend in: {names}", names=", ".join(press.minimum)))

    # overturning about the front edge: driving and resisting parts kept apart
    if v_g <= 0:
        raise Refusal(t("Der Auftrieb ist größer als die ständigen Lasten."))
    dst = f["g_dst"] * (press.eg * (full - press.yg) + m_push + uplift * x_up) + f["q_dst"] * press.eq * (full - press.yq)
    stb = f["g_stb"] * (concrete * x_con + soil * x_soil + press.eg_v * b + v_top * x_top)
    tr.head(t("Kippen um die Vorderkante (EQU)"))
    tr.add("M_dst,d", f"{num(f['g_dst'])} · M_G + {num(f['q_dst'])} · M_Q", dst, "kNm/m", 1)
    tr.add("M_stb,d", f"{num(f['g_stb'])} · M_G,stb", stb, "kNm/m", 1)
    checks = [Check(t("Kippen"), dst / stb)]

    gw = front - water_front if water_front > 0 else ground_water
    if gw is not None:
        gw = min(gw, front) if water_back > 0 else gw
    results = []
    cases = [(t("Auflast nur hinter dem Sporn"), q_behind)]
    if on_heel >= 1e-9:
        cases.append((t("Auflast bis zur Wand"), q_all))
    if q_top:
        house = Loads(q_top, 0, 0, -q_top * (x_top - c), 0)
        cases = [(t("Auflast ohne veränderliche Bauwerkslast"), q_behind), (t("Auflast mit veränderlicher Bauwerkslast"), q_behind + house),
                 (t("nur veränderliche Bauwerkslast"), house)]
    for name, q in cases:
        results.append((name, footing.design(ground, gw, None, b, front, 0.0, g, q, situation, precast, in_base=True,
                                             tilt=False)))
    name, worst = max(results, key=lambda r: max(ch.mu for ch in r[1].checks))
    if len(results) > 1 and (p > 0 or q_top):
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
    if w.kind == "gabione":
        extra, rows = joints(w, back, p, f, water_back)
        checks += extra
        if rows:
            tr.head(t("Lagerfugen zwischen den Gabionen"))
            for y, width, n, t_d, r_d, first, second, _ in rows:
                tr.add(t("Fuge {y:.2f} m, b = {b:.2f} m", y=y, b=width), t("N_k,G; T_d; R_t,d; e_G / (b/6); e_G+Q / (b/3)"), "; ".join((num(n, 1), num(t_d, 1), num(r_d, 1), num(first), num(second))))
        notes.append(t("Nicht berechnet: Drahtgitter und Verbindungen, Geländebruch (Modul Böschung). Eine Neigung der Wand zum Hang wirkt günstig und ist nicht angesetzt."))
    elif w.kind == "unterfangung":
        notes += [t("Endzustand der fertigen Unterfangung, unverankert. Bauzustände durch das abschnittsweise Vorgehen nach DIN 4123."),
                  t("Die Setzung gilt für die volle Last. Der Boden unter dem alten Fundament ist schon vorbelastet; neu ist vor allem die Umlagerung in die tiefere Sohle."),
                  t("Nicht berechnet: Betonspannungen, Kraftschluss der Fuge zum alten Fundament, Geländebruch.")]
    else:
        notes.append(t("Nicht berechnet: Bemessung des Betons, Geländebruch der Wand (Modul Böschung), Verdichtungserddruck."))
    return Result(checks, tr, notes, sett, press)


def underpinning(layers: list[Soil], water: float | None, old: float, height: float, thick: float, embed: float, v_g: float, v_q: float, x: float, p: float,
                 situation: str = "BS-P", raised: float = .5) -> tuple[Result, Wall, list[tuple[bool, str]]]:
    """Finished underpinning below a strip foundation whose base lies ``old`` m deep. ``embed``: new base below the floor of the excavation; ``p``: pressure on
    the ground behind at the level of the old base. Returns the result, the wall and the conditions of DIN 4123 that can be checked with numbers."""
    base = old + height
    if min(old, height, thick, embed) <= 0 or embed >= height:
        raise Refusal(t("Die Einbindung vorn muss zwischen 0 und der Höhe der Unterfangung liegen."))
    if layers[-1].bottom < base + .1:
        raise Refusal(t("Die Erkundung reicht nicht unter die neue Sohle."))
    if water is not None and water < base - 1e-6:
        raise Refusal(t("Das Grundwasser steht über der neuen Sohle. Eine Unterfangung nach DIN 4123 braucht abgesenktes Grundwasser: abgesenkten Stand eingeben."))

    def below(z: float) -> list[Soil]:
        out = [Soil(**{**vars(la), "top": max(la.top - z, 0.0), "bottom": la.bottom - z}) for la in layers if la.bottom - z > 1e-6]
        return out
    floor = base - embed
    w = Wall("unterfangung", height, thick, 0.0, thick, top=(v_g, v_q, x), raised=raised)
    r = design(w, below(old), below(floor), embed, p, situation, 0.0, 0.0, None if water is None else water - floor)
    rules = [(v_g + v_q <= 250, t("Streifenlast höchstens 250 kN/m: {v:.0f} kN/m", v=v_g + v_q)),
             (water is None or water >= base + .5 - 1e-6, t("Grundwasser mindestens 0,5 m unter der neuen Sohle: {x}", x=t("kein Grundwasser") if water is None else f"{num(water - base)} m"))]
    return r, w, rules
