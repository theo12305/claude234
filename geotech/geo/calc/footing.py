"""Shallow foundation: bearing resistance (DIN 4017), sliding, overturning, eccentricity (DIN 1054) and settlement
(DIN 4019). Rectangular or strip footing with vertical load, horizontal loads and moments.

Conventions: b is parallel to x, a parallel to y. Loads act at the top of the footing in its centre. Loads are
characteristic, split into permanent (g) and variable (q). Depths in m below ground.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from geo.calc.trace import FACTORS, WATER, Check, Refusal, Soil, Trace, cuts, layer_at, need, stress
from geo.i18n import num, t

CONCRETE = 25.0  # kN/m³


# ---------------------------------------------------------------- bearing resistance, DIN 4017

def base_factors(phi: float) -> tuple[float, float, float]:
    """Nc0, Nd0, Nb0 for the friction angle in degrees."""
    if phi < 1e-9:
        return 2 + math.pi, 1.0, 0.0
    tan = math.tan(math.radians(phi))
    nd = math.tan(math.radians(45 + phi / 2)) ** 2 * math.exp(math.pi * tan)
    return (nd - 1) / tan, nd, (nd - 1) * tan


def slip_figure(b: float, phi: float):
    """The slip figure below a footing of the width b: sampled slip line [(length, depth)], and the function
    width(z) of the failure body at the depth z below the base, both for centric vertical load."""
    ph = math.radians(phi)
    th = math.pi / 4 + ph / 2
    r0 = b / (2 * math.cos(th))
    r1 = r0 * math.exp(math.pi / 2 * math.tan(ph))
    # corner of the base = pole of the spiral at (b, 0); the active wedge ends at (b/2, r0 sin th)
    pts = [(0.0, 0.0)]
    start = math.pi - th  # direction of the wedge tip seen from the pole, measured downwards from +x
    n = 400
    for i in range(n + 1):
        w = math.pi / 2 * i / n
        r = r0 * math.exp(w * math.tan(ph))
        ang = start - w
        pts.append((b + r * math.cos(ang), r * math.sin(ang)))
    pts.append((b + 2 * r1 * math.cos(math.pi / 4 - ph / 2), 0.0))
    return pts


def _shares(pts, marks: list[float]) -> tuple[list[float], list[float]]:
    """Length of the slip line and area of the failure body in each depth band between the marks."""
    lengths, areas = [0.0] * (len(marks) - 1), [0.0] * (len(marks) - 1)

    def band(z0, z1):
        return [(k, max(z0, a), min(z1, b)) for k, (a, b) in enumerate(zip(marks, marks[1:])) if min(z1, b) > max(z0, a)]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        length = math.hypot(x1 - x0, z1 - z0)
        lo, hi = min(z0, z1), max(z0, z1)
        if hi - lo < 1e-12:
            k = next((k for k, (a, b) in enumerate(zip(marks, marks[1:])) if a <= lo <= b), len(lengths) - 1)
            lengths[k] += length
        else:
            for k, a, b in band(lo, hi):
                lengths[k] += length * (b - a) / (hi - lo)
        # area under the line, band by band
        dx = x1 - x0
        for k, (a, b) in enumerate(zip(marks, marks[1:])):
            def part(z):
                return min(max(z - a, 0.0), b - a)
            # piecewise linear integrand: exact with the breakpoints a and b
            brk = sorted({0.0, 1.0} | ({(v - z0) / (z1 - z0) for v in (a, b) if lo < v < hi} if hi > lo else set()))
            for s0, s1 in zip(brk, brk[1:]):
                areas[k] += dx * (s1 - s0) * (part(z0 + s0 * (z1 - z0)) + part(z0 + s1 * (z1 - z0))) / 2
    return lengths, areas


@dataclass
class Mean:
    phi: float
    c: float
    gamma2: float
    depth: float                 # of the failure body below the base
    worst: bool = False          # the least favourable layer governs instead of the mean
    parts: list[tuple[str, float]] = field(default_factory=list)  # share of the slip line per layer


def averages(layers: list[Soil], water: float | None, d: float, b: float, undrained: bool) -> Mean:
    """Mean friction angle and cohesion along the slip line and mean unit weight of the failure body, iterated until
    the friction angle is stable. A layer more than 5° off the mean: its body fails first, so the least favourable
    values of all layers are taken."""
    bottom = layers[-1].bottom

    def bands(depth):
        rows = cuts(layers, water, d, min(d + depth, bottom))
        if not rows:
            raise Refusal(t("Unter der Gründungssohle sind keine Schichten bekannt."))
        return rows

    def depth_of(phi):
        return max(z for _, z in slip_figure(b, phi))

    if undrained:
        rows = bands(depth_of(0.0))
        soft = [la for _, _, la, _ in rows if la.cohesive]
        for la in soft:
            need(la, "cu")
        pts = slip_figure(b, 0.0)
        marks = [r[0] - d for r in rows] + [max(rows[-1][1] - d, depth_of(0.0))]
        _, area = _shares(pts, marks)
        gamma = sum(a * r[3] for a, r in zip(area, rows)) / sum(area)
        _deep_enough(d + depth_of(0.0), bottom)
        cu = min(la.cu for la in soft)
        return Mean(0.0, cu, gamma, depth_of(0.0), len({la.name for _, _, la, _ in rows}) > 1)

    first = layer_at(layers, d)
    need(first, "phi", "c")
    phi = first.phi
    for _ in range(60):
        rows = bands(depth_of(phi))
        for _, _, la, _ in rows:
            need(la, "phi", "c")
        pts = slip_figure(b, phi)
        marks = [r[0] - d for r in rows] + [max(rows[-1][1] - d, depth_of(phi))]
        length, area = _shares(pts, marks)
        new = sum(v * r[2].phi for v, r in zip(length, rows)) / sum(length)
        if abs(new - phi) < 1e-4:
            phi = new
            break
        phi = (phi + new) / 2
    _deep_enough(d + depth_of(phi), bottom)
    c = sum(v * r[2].c for v, r in zip(length, rows)) / sum(length)
    gamma = sum(a * r[3] for a, r in zip(area, rows)) / sum(area)
    parts: dict[str, float] = {}
    for v, r in zip(length, rows):
        parts[r[2].name] = parts.get(r[2].name, 0.0) + v / sum(length)
    # the 5° are measured from the arithmetic mean of the layers, as in the example of DIN 4017 Beiblatt 1
    inside = {id(r[2]): r[2].phi for r in rows}.values()
    if any(abs(v - sum(inside) / len(inside)) > 5.0 for v in inside):
        low = min(r[2].phi for r in rows)
        return Mean(low, min(r[2].c for r in rows), min(r[3] for r in rows), depth_of(phi), True, list(parts.items()))
    return Mean(phi, c, gamma, depth_of(phi), False, list(parts.items()))


def _deep_enough(z: float, bottom: float) -> None:
    if z > bottom + 1e-6:
        raise Refusal(t("Die Erkundung reicht nur bis {b:.2f} m, der Grundbruchkörper bis {z:.2f} m unter Gelände.",
                        b=bottom, z=z))


def resistance(a: float, b: float, d: float, phi: float, c: float, gamma1: float, gamma2: float,
               vertical: float = 1.0, tx: float = 0.0, ty: float = 0.0, strip: bool = False) -> dict:
    """Characteristic bearing resistance normal to the base [kN], DIN 4017, for the effective sides a (y) and b (x).
    ``tx`` and ``ty`` are the horizontal loads parallel to b and a. Strip: per metre, a is ignored."""
    nc0, nd0, nb0 = base_factors(phi)
    if strip:
        short, long, t_short, t_long = b, 1.0, tx, ty
        nu_b = nu_d = nu_c = 1.0
        ratio = 0.0
    else:
        short, long = min(a, b), max(a, b)
        t_short, t_long = (tx, ty) if b <= a else (ty, tx)
        ratio = short / long
        nu_b = 1 - .3 * ratio
        nu_d = 1 + ratio * math.sin(math.radians(phi))
        nu_c = (nu_d * nd0 - 1) / (nd0 - 1) if phi > 1e-9 else 1 + .2 * ratio
    horizontal = math.hypot(tx, ty)
    ib = id_ = ic = 1.0
    if horizontal > 1e-9:
        if vertical <= 0:
            raise Refusal(t("Keine Druckkraft in der Sohle."))
        if phi > 1e-9:
            tan = horizontal / vertical
            if tan >= math.tan(math.radians(phi)):
                raise Refusal(t("Die Lastneigung erreicht den Reibungswinkel: Grundbruchnachweis nicht möglich."))
            omega = math.atan2(abs(t_short), abs(t_long))  # angle between the force and the long side
            m_long = (2 + (1 / ratio)) / (1 + (1 / ratio)) if ratio else 1.0
            m_short = (2 + ratio) / (1 + ratio)
            m = m_long * math.cos(omega) ** 2 + m_short * math.sin(omega) ** 2
            id_, ib = (1 - tan) ** m, (1 - tan) ** (m + 1)
            ic = (id_ * nd0 - 1) / (nd0 - 1)
        else:
            share = horizontal / (short * long * c) if c > 0 else 9.0
            if share > 1:
                raise Refusal(t("Horizontallast größer als A'·cu: Grundbruchnachweis nicht möglich."))
            ic = .5 + .5 * math.sqrt(1 - share)
    ic = max(ic, 0.0)
    nb, nd, nc = nb0 * nu_b * ib, nd0 * nu_d * id_, nc0 * nu_c * ic
    parts = (gamma2 * short * nb, gamma1 * d * nd, c * nc)
    return {"R": short * long * sum(parts), "sigma": sum(parts), "parts": parts, "N0": (nc0, nd0, nb0),
            "nu": (nu_c, nu_d, nu_b), "i": (ic, id_, ib), "N": (nc, nd, nb), "a": long, "b": short}


# ---------------------------------------------------------------- settlement, DIN 4019

def corner_stress(a: float, b: float, z: float) -> float:
    """Vertical stress factor below the corner of a uniformly loaded rectangle (Steinbrenner)."""
    if a <= 0 or b <= 0:
        return 0.0
    if z <= 1e-9:
        return .25
    r1, r2, r3 = a * a + z * z, b * b + z * z, math.sqrt(a * a + b * b + z * z)
    return (math.atan(a * b / (z * r3)) + a * b * z / r3 * (1 / r1 + 1 / r2)) / (2 * math.pi)


def point_stress(a: float, b: float, z: float, u: float = .37, v: float = .37) -> float:
    """Stress factor below the point u·a, v·b from the centre; .37/.37 = kennzeichnender Punkt, 0/0 = centre."""
    return sum(corner_stress((.5 + su * u) * a, (.5 + sv * v) * b, z) for su in (-1, 1) for sv in (-1, 1))


@dataclass
class Settlement:
    s: float                              # cm
    limit: float                          # depth of the limit, m below ground
    complete: bool                        # False: the ground is known only above the limit depth
    rows: list[tuple[str, float, float, float, float, float]]  # layer, top, bottom, stress increase, Es, cm
    sigma1: float


def settlement(layers: list[Soil], water: float | None, a: float, b: float, d: float, sigma0: float,
               stress_dependent: bool = False) -> Settlement:
    """Settlement of the kennzeichnender Punkt (rigid footing) by the stress sums over thin slices down to the depth
    where the additional stress is 20 % of the overburden. ``sigma0`` is the mean effective base pressure [kN/m²]; the
    excavated weight is deducted."""
    relief = stress(layers, water, d)
    net = sigma0 - relief
    if net <= 0:
        return Settlement(0.0, d, True, [], net)
    bottom, dz = layers[-1].bottom, .05
    z, total, rows = d, 0.0, []
    over = relief
    done = False
    while z < bottom - 1e-9:
        nxt = min(z + dz, bottom, *[v for v in [la.bottom for la in layers] + ([water] if water is not None else [])
                                    if v > z + 1e-9])
        la = layer_at(layers, (z + nxt) / 2)
        weight = sum((q - p) * g for p, q, _, g in cuts(layers, water, z, nxt))
        mid_over = over + weight / 2
        add = net * point_stress(a, b, (z + nxt) / 2 - d)
        if add <= .2 * mid_over:
            done = True
            break
        if stress_dependent and la.ve is not None and la.we is not None:
            es = la.ve * 100 * ((mid_over + add / 2) / 100) ** la.we  # kN/m²
        else:
            need(la, "es")
            es = la.es * 1000
        if es <= 0:
            raise Refusal(t("Schicht „{name}“: Es muss größer als 0 sein.", name=la.name))
        part = add * (nxt - z) / es * 100
        total += part
        if rows and rows[-1][0] is la:
            r = rows[-1]
            h0, h1 = r[2] - r[1], nxt - z
            rows[-1] = (la, r[1], nxt, (r[3] * h0 + add * h1) / (h0 + h1), r[4] + part / 100 * 1.0, r[5] + part)
        else:
            rows.append((la, z, nxt, add, part / 100, part))
        over += weight
        z = nxt
    out = []
    for la, z0, z1, mean, m, cm in rows:  # Es as the mean that gives the same settlement
        out.append((la.name, z0, z1, mean, mean * (z1 - z0) / (cm / 100) / 1000 if cm else 0.0, cm))
    return Settlement(total, z, done, out, net)


def _punching(layers, water, d, cases, base_g, f, strip, a, b, ecc):
    """Fine soil below a coarse layer, undrained: the load spreads 2:1 (vertical to horizontal) to the top of the fine
    soil, where an equivalent footing with cu is checked. Returns the governing (check, layer name, steps)."""
    best = None
    for name, lo, with_q in cases:
        e1, e2 = ecc(lo)
        b1, a1 = b - 2 * e1, (1.0 if strip else a - 2 * e2)
        if min(a1, b1) <= 0:
            continue
        short = b1 if strip else min(a1, b1)
        for la in layers:
            z = la.top - d
            if not la.cohesive or not 1e-6 < z <= 2 * short:
                continue
            need(la, "cu")
            b2, a2 = b1 + z, (1.0 if strip else a1 + z)
            weight = (stress(layers, water, la.top) - stress(layers, water, d)) * a2 * b2
            mean = averages(layers, water, la.top, b2 if strip else min(a2, b2), True)
            gamma1 = stress(layers, water, la.top) / la.top
            v = lo.v + weight
            res = resistance(a2, b2, la.top, 0.0, mean.c, gamma1, mean.gamma2, v, lo.hx, lo.hy, strip)
            e_d = f["g"] * (base_g.v + weight) + (f["q"] * (lo.v - base_g.v) if with_q else 0.0)
            r_d = res["R"] / f["rv"]
            mu = e_d / r_d if r_d > 0 else 99.0
            if best is None or mu > best[0].mu:
                unit = "kN/m" if strip else "kN"
                best = (Check(t("Grundbruch in der bindigen Schicht (cu)"), mu, f"{la.name}, {name}"), la.name, [
                    (t("Ersatzfundament"), t("Lastausbreitung 2:1 bis {z:.2f} m u. GOK", z=la.top),
                     f"{num(b2)} × {num(a2) if not strip else '∞'}", "m"),
                    ("cu", "", mean.c, "kN/m²", 1),
                    ("R_v,d", f"{num(res['R'], 1)} / {num(f['rv'])}", r_d, unit, 1),
                    ("V_d", t("mit dem Boden zwischen Sohle und Schicht"), e_d, unit, 1)])
    return best


# ---------------------------------------------------------------- all verifications

@dataclass
class Loads:
    """Characteristic loads at the top of the footing: kN, kNm; strip: per metre."""
    v: float = 0.0
    hx: float = 0.0
    hy: float = 0.0
    mx: float = 0.0  # moment that shifts the resultant along x (b)
    my: float = 0.0  # moment that shifts it along y (a)

    def __add__(self, o: "Loads") -> "Loads":
        return Loads(self.v + o.v, self.hx + o.hx, self.hy + o.hy, self.mx + o.mx, self.my + o.my)

    def times(self, f: float) -> "Loads":
        return Loads(self.v * f, self.hx * f, self.hy * f, self.mx * f, self.my * f)


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    settlement: Settlement | None
    figure: list[tuple[float, float]]  # slip figure of the governing case
    b_eff: float = 0.0


def design(layers: list[Soil], water: float | None, a: float | None, b: float, d: float, height: float, g: Loads,
           q: Loads, situation: str = "BS-P", precast: bool = False, quasi: float = 1.0, stress_dependent: bool = False,
           in_base: bool = False, tilt: bool = True) -> Result:
    """All verifications. ``a`` None = strip footing (loads per metre). ``height`` = height of the footing, ``d`` = depth
    of its base. ``quasi`` = share of the variable loads that counts for the settlement. ``in_base``: the loads already act
    in the base and contain all weights and the uplift (retaining wall). ``tilt`` False: overturning is checked elsewhere."""
    if b <= 0 or (a is not None and a <= 0) or d <= 0 or height < 0 or height == 0 and not in_base:
        raise Refusal(t("Abmessungen müssen größer als 0 sein."))
    if min(g.v, q.v) < 0:
        raise Refusal(t("Zugkräfte sind nicht vorgesehen."))
    f = FACTORS[situation]
    strip = a is None
    length = 1.0 if strip else a
    area = b * length
    tr, notes, checks = Trace(), [], []
    # own weight with the soil on top, uplift below the water level
    above = max(d - height, 0.0)
    own = CONCRETE * height * area
    uplift = WATER * max(0.0, d - water) * area if water is not None and not in_base else 0.0
    if above > 0 and not in_base:
        notes.append(t("Der Boden über dem Fundament ist nicht als Last angesetzt."))
    base_g = Loads(g.v + own - uplift, g.hx, g.hy, g.mx + g.hx * height, g.my + g.hy * height)
    base_q = Loads(q.v, q.hx, q.hy, q.mx + q.hx * height, q.my + q.hy * height)
    gamma1 = stress(layers, water, d) / d
    unit, per = ("kN/m" if strip else "kN"), (t(" je m") if strip else "")
    tr.head(t("Einwirkungen in der Sohle{per}, charakteristisch", per=per))
    if own:
        tr.add(t("Eigengewicht Fundament"), f"25 · {num(b)} · {num(length)} · {num(height)}", own, unit, 1)
    if uplift:
        tr.add(t("Auftrieb"), f"10 · ({num(d)} − {num(water)}) · {num(area)}", uplift, unit, 1)
    tr.add("V_G,k", "", base_g.v, unit, 1)
    tr.add("V_Q,k", "", base_q.v, unit, 1)
    if base_g.v <= 0:
        raise Refusal(t("Der Auftrieb ist größer als die ständigen Lasten."))

    # eccentricity (serviceability), DIN 1054 A 6.6.5
    def ecc(lo: Loads) -> tuple[float, float]:
        return abs(lo.mx / lo.v), (0.0 if strip else abs(lo.my / lo.v))
    both = base_g + base_q
    no_v = Loads(base_g.v, both.hx, both.hy, both.mx, both.my)  # variable vertical load missing
    cases = [("G", base_g, False), ("G + Q", both, True), (t("G + Q ohne V_Q"), no_v, True)]
    if q == Loads():
        cases = cases[:1]
    ex, ey = ecc(base_g)
    tr.head(t("Ausmitte (Gebrauchstauglichkeit)"))
    k1 = ex / b + (0 if strip else ey / a)
    tr.add(t("ständige Lasten: 1. Kernweite"), f"e_x/b + e_y/a = {num(k1, 3)} ≤ 1/6", "✓" if k1 <= 1 / 6 else "✗")
    checks.append(Check(t("Ausmitte ständige Lasten (1. Kernweite)"), k1 * 6, f"e_x = {num(ex)} m"))
    worst = max(((ecc(lo)[0] / b) ** 2 + (0 if strip else (ecc(lo)[1] / a) ** 2) for _, lo, _ in cases))
    tr.add(t("Gesamtlast: 2. Kernweite"), f"(e_x/b)² + (e_y/a)² = {num(worst, 4)} ≤ 1/9", "✓" if worst <= 1 / 9 else "✗")
    checks.append(Check(t("Ausmitte Gesamtlast (2. Kernweite)"), worst * 9))

    # overturning, EQU
    tr.head(t("Kippen (EQU)"))
    for axis, side, mg, mq in (("x", b, base_g.mx, base_q.mx), ("y", length, base_g.my, base_q.my)):
        if not tilt or strip and axis == "y" or abs(mg) + abs(mq) < 1e-9:
            continue
        dst = f["g_dst"] * abs(mg) + f["q_dst"] * abs(mq) if mg * mq >= 0 else \
            max(f["g_dst"] * abs(mg), f["q_dst"] * abs(mq) - f["g_stb"] * abs(mg))
        stb = f["g_stb"] * base_g.v * side / 2
        tr.add(f"M_dst,d ({axis})", f"{num(f['g_dst'])} · {num(abs(mg), 1)} + {num(f['q_dst'])} · {num(abs(mq), 1)}", dst, "kNm", 1)
        tr.add(f"M_stb,d ({axis})", f"{num(f['g_stb'])} · {num(base_g.v, 1)} · {num(side)}/2", stb, "kNm", 1)
        checks.append(Check(t("Kippen um die {axis}-Kante", axis=axis), dst / stb))
    if tr.steps[-1].label == t("Kippen (EQU)"):  # no moments
        tr.steps.pop()

    # sliding
    first = layer_at(layers, d)
    h_g, h_q = math.hypot(base_g.hx, base_g.hy), math.hypot(base_q.hx, base_q.hy)
    if h_g + h_q > 1e-9:
        tr.head(t("Gleiten"))
        need(first, "phi")
        delta = min(first.phi * (2 / 3 if precast else 1.0), 35.0)
        h_d = math.hypot(f["g"] * base_g.hx + f["q"] * base_q.hx, f["g"] * base_g.hy + f["q"] * base_q.hy)
        h_d = max(h_d, f["g"] * h_g)
        r_k = base_g.v * math.tan(math.radians(delta))
        tr.add("H_d", f"{num(f['g'])} · H_G + {num(f['q'])} · H_Q", h_d, unit, 1)
        tr.add("R_h,k", f"V_G,k · tan δ = {num(base_g.v, 1)} · tan {num(delta, 1)}°", r_k, unit, 1)
        tr.add("R_h,d", f"{num(r_k, 1)} / {num(f['rh'])}", r_k / f["rh"], unit, 1)
        checks.append(Check(t("Gleiten (konsolidiert)"), h_d / (r_k / f["rh"]), f"δ = {num(delta, 1)}°"))
        if first.cohesive:
            need(first, "cu")
            e1, e2 = ecc(no_v)
            eff = max(b - 2 * e1, 0) * (1.0 if strip else max(a - 2 * e2, 0))
            r_u = eff * first.cu
            tr.add("R_h,k (cu)", f"A' · cu = {num(eff)} · {num(first.cu, 1)}", r_u, unit, 1)
            checks.append(Check(t("Gleiten (unkonsolidiert)"), h_d / (r_u / f["rh"]) if r_u > 0 else 99.0))
        notes.append(t("Der Erdwiderstand vor dem Fundament ist nicht angesetzt."))

    # bearing resistance: every load case, drained and with cohesive soil also undrained
    best = None
    for name, lo, with_q in cases:
        e1, e2 = ecc(lo)
        b1, a1 = b - 2 * e1, (length if strip else a - 2 * e2)
        if b1 <= 1e-6 or a1 <= 1e-6:
            checks.append(Check(t("Grundbruch"), 99.0, t("Resultierende außerhalb der Sohle ({name})", name=name)))
            continue
        short = b1 if strip else min(b1, a1)
        e_d = f["g"] * base_g.v + (f["q"] * (lo.v - base_g.v) if with_q else 0.0)
        states = [False]
        body = d + max(z for _, z in slip_figure(short, 0.0))
        if any(la.cohesive and la.top < body and la.bottom > d + 1e-9 for la in layers):
            states.append(True)
        for undrained in states:
            # an inclined load has a smaller failure body, so smaller bodies are checked as well
            inclined = math.hypot(lo.hx, lo.hy) > 1e-9
            for scale in ((1.0, .75, .5, .25) if inclined else (1.0,)):
                if undrained and scale < 1:
                    continue
                mean = averages(layers, water, d, short * scale, undrained)
                res = resistance(a1, b1, d, mean.phi, mean.c, gamma1, mean.gamma2, lo.v, lo.hx, lo.hy, strip)
                r_d = res["R"] / f["rv"]
                mu = e_d / r_d if r_d > 0 else 99.0
                if best is None or mu > best[0]:
                    best = (mu, name, undrained, mean, res, e_d, r_d, lo, short, b1, a1, scale)
    punch = _punching(layers, water, d, cases, base_g, f, strip, a, b, ecc)
    if punch:
        checks.append(punch[0])
    if best:
        mu, name, undrained, mean, res, e_d, r_d, lo, short, b1, a1, scale = best
        kind = t("unkonsolidiert (cu)") if undrained else t("konsolidiert (φ', c')")
        tr.head(t("Grundbruch, maßgebend: {name}, {kind}", name=name, kind=kind))
        tr.add(t("wirksame Seiten"), "b − 2e_x; a − 2e_y", f"{num(b1)} × {num(a1) if not strip else '∞'}", "m")
        if mean.worst:
            tr.add(t("Kennwerte"), t("ungünstigste Schicht im Grundbruchkörper"), f"φ = {num(mean.phi, 1)}°, c = {num(mean.c, 1)} kN/m²")
        else:
            tr.add(t("Kennwerte"), t("Mittel entlang der Gleitfläche"), f"φ = {num(mean.phi, 2)}°, c = {num(mean.c, 2)} kN/m²")
        for part, share in mean.parts:
            tr.add(f"   {part}", t("Anteil an der Gleitfläche"), share * 100, "%", 0)
        tr.add("γ1; γ2", t("über und unter der Sohle"), f"{num(gamma1)}; {num(mean.gamma2)}", "kN/m³")
        for key, label in (("N0", "N_c0; N_d0; N_b0"), ("nu", "ν_c; ν_d; ν_b"), ("i", "i_c; i_d; i_b")):
            tr.add(label, "", "; ".join(num(v, 3 if key != "N0" else 2) for v in res[key]))
        tr.add("σ_R,k", "γ2·b'·N_b + γ1·d·N_d + c·N_c = " + " + ".join(num(v, 1) for v in res["parts"]), res["sigma"], "kN/m²", 1)
        tr.add("R_v,k", "a'·b'·σ_R,k", res["R"], unit, 1)
        tr.add("R_v,d", f"{num(res['R'], 1)} / {num(f['rv'])}", r_d, unit, 1)
        tr.add("V_d", f"{num(f['g'])} · V_G + {num(f['q'])} · V_Q", e_d, unit, 1)
        checks.append(Check(t("Grundbruch"), mu, f"{name}, {kind}"))
        if mean.worst and not undrained:
            notes.append(t("Die Reibungswinkel der Schichten weichen um mehr als 5° vom Mittel ab. Deshalb gelten die Werte der "
                           "ungünstigsten Schicht (auf der sicheren Seite)."))
        if undrained:
            notes.append(t("Unkonsolidiert: der kleinste cu-Wert der bindigen Schichten gilt für den ganzen Grundbruchkörper."))
        if d / short > 2:
            notes.append(t("Einbindetiefe über 2·b': außerhalb der Flachgründung nach DIN 4017 (d/b ≤ 2)."))
    if punch:
        tr.head(t("Weiche Schicht unter tragfähiger Schicht: {name}", name=punch[1]))
        for step in punch[2]:
            tr.add(*step)
    # settlement
    load = base_g + base_q.times(quasi)
    sigma0 = load.v / area
    sett = None
    if sigma0 > 0:
        sett = settlement(layers, water, 100 * b if strip else a, b, d, sigma0, stress_dependent)
        tr.head(t("Setzung am kennzeichnenden Punkt"))
        tr.add("σ_0", f"V_k / A = {num(load.v, 1)} / {num(area)}", sigma0, "kN/m²", 1)
        tr.add("σ_1", f"σ_0 − σ'_z(d) = {num(sigma0, 1)} − {num(sigma0 - sett.sigma1, 1)}", sett.sigma1, "kN/m²", 1)
        for name_, z0, z1, mean_, es, cm in sett.rows:
            tr.add(f"   {name_} {num(z0)}–{num(z1)} m", f"Δσ = {num(mean_, 1)} kN/m², Es = {num(es, 1)} MN/m²", cm, "cm")
        tr.add(t("Grenztiefe"), f"Δσ_z = {num(.2, 1)} · σ'_z", sett.limit, t("m u. GOK"))
        tr.add("s", "Σ Δσ_z · Δz / Es", sett.s, "cm")
        if not sett.complete:
            notes.append(t("Die Erkundung endet in {z:.2f} m Tiefe über der Grenztiefe. Die Setzung ist unvollständig und "
                           "damit zu klein.", z=sett.limit))
        if max(ecc(load)) > 1e-6:
            notes.append(t("Die Verkantung aus der Ausmitte ist nicht berechnet."))
    fig = slip_figure(best[8], best[3].phi) if best else []
    return Result(checks, tr, notes, sett, fig, best[8] if best else 0.0)
