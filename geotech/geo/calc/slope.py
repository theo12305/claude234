"""Slope stability with circular slip surfaces after Bishop, DIN 4084, limit state GEO-3.

Heights z in m, positive upwards. The slope may rise to either side. Pore pressure is the height of the water level
above the slip surface (no reduction by seepage, on the safe side). The most unfavourable circle is searched over its
entry point, exit point and rise, then refined.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from geo.calc.trace import FACTORS, WATER, Check, Refusal, Soil, Trace, need
from geo.i18n import num, t


def lake_note() -> str:
    return t("Das freie Wasser stützt die Böschung. Auch den niedrigsten Wasserstand und eine schnelle Absenkung rechnen: Dann fehlt die Stütze, "
             "während das Grundwasser in der Böschung noch hoch steht.")


@dataclass
class Surcharge:
    x0: float
    x1: float
    p: float              # kN/m², characteristic
    permanent: bool = False


@dataclass
class Nail:
    """One row of soil nails; design values per nail."""
    z: float              # height of the head on the slope surface [m]
    length: float
    incline: float        # downwards into the ground [°]
    spacing: float        # along the slope [m]
    tendon: float         # tensile resistance [kN]
    bond: float           # pull-out resistance [kN/m]
    plate: float = 0.0    # resistance of the head [kN]


@dataclass
class Model:
    """``surface`` and every layer base are polylines [(x, z)] over the same range of x; the last base is the
    explored depth. ``water`` is a polyline or None. ``lake``: height of open water in front of the toe or None; it presses
    on the ground, and the groundwater is taken at least as high."""
    surface: list[tuple[float, float]]
    layers: list[tuple[Soil, list[tuple[float, float]]]]
    water: list[tuple[float, float]] | None = None
    loads: list[Surcharge] = field(default_factory=list)
    nails: list[Nail] = field(default_factory=list)
    lake: float | None = None

    def __post_init__(self):
        x = [p[0] for p in self.surface]
        if len(x) < 2 or any(b <= a for a, b in zip(x, x[1:])):
            raise Refusal(t("Die Geländelinie muss von links nach rechts verlaufen (keine senkrechten Stücke)."))
        self.flip = self.surface[-1][1] < self.surface[0][1]
        if abs(self.surface[-1][1] - self.surface[0][1]) < 1e-6:
            raise Refusal(t("Das Gelände hat keinen Höhenunterschied."))

        def line(pts):
            pts = sorted((-x, z) if self.flip else (x, z) for x, z in pts)
            return np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float)
        self.gx, self.gz = line(self.surface)
        self.bases = [line(b) for _, b in self.layers]
        self.wl = line(self.water) if self.water else None
        self.shore = -math.inf              # the ground left of it is below open water
        if self.lake is not None:
            if self.lake <= self.gz[0] + 1e-6:
                raise Refusal(t("Das freie Wasser muss höher stehen als das Gelände vor der Böschung."))
            i = int(np.argmax(self.gz >= self.lake)) if (self.gz >= self.lake).any() else 0
            self.shore = float(np.interp(self.lake, self.gz[i - 1:i + 1], self.gx[i - 1:i + 1])) if i else math.inf
        self.strips = [((-o.x1, -o.x0) if self.flip else (o.x0, o.x1), o.p, o.permanent) for o in self.loads]
        self.place_nails()

    def place_nails(self) -> None:
        """Heads on the surface; to be called again after a change of the nails."""
        self.bars = []        # head x, z, tail x, z, unit vector into the ground, resistances per m of slope
        for n in self.nails:
            if min(n.length, n.spacing, n.tendon, n.bond) <= 0 or not -10 <= n.incline <= 60:
                raise Refusal(t("Nägel: Länge, Abstand, Tragfähigkeit und Neigung prüfen."))
            steep = np.flatnonzero((np.minimum(self.gz[:-1], self.gz[1:]) <= n.z) & (n.z <= np.maximum(self.gz[:-1], self.gz[1:])) & (np.diff(self.gz) != 0))
            if not len(steep):
                raise Refusal(t("Der Nagelkopf in Höhe {z:.2f} m liegt nicht auf der Böschung.", z=n.z))
            i = int(steep[0])
            x = float(np.interp(n.z, *zip(*sorted(zip(self.gz[i:i + 2], self.gx[i:i + 2])))))
            e = math.radians(n.incline)
            self.bars.append((x, n.z, x + n.length * math.cos(e), n.z - n.length * math.sin(e), math.cos(e), math.sin(e), n.length, n.tendon / n.spacing, n.bond / n.spacing, n.plate / n.spacing))


@dataclass
class Circle:
    x: float
    z: float
    r: float
    x1: float
    x2: float
    mu: float = 0.0


def _strength(m: Model, undrained: bool, gm: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    tan, coh, moist, wet = [], [], [], []
    for la, _ in m.layers:
        need(la, "gamma", "gamma_sub")
        if undrained and la.cohesive:
            need(la, "cu")
            tan.append(0.0), coh.append(la.cu / gm)
        else:
            need(la, "phi", "c")
            tan.append(math.tan(math.radians(la.phi)) / gm), coh.append(la.c / gm)
        moist.append(la.gamma), wet.append(la.gamma_sub + WATER)
    return tuple(np.array(v, float) for v in (tan, coh, moist, wet))


def _columns(m: Model, edges, zb, strength):
    """Weight [kN/m], tan phi, cohesion at the base and water level of each slice; None outside the explored ground."""
    tan, coh, moist, wet = strength
    x = (edges[:-1] + edges[1:]) / 2
    n = len(x)
    top = np.interp(x, m.gx, m.gz)
    if (zb > top + 1e-6).any():
        return None
    water = np.interp(x, *m.wl) if m.wl else np.full(n, -1e9)
    if m.lake is not None:
        water = np.maximum(water, m.lake)
    water = np.where(x < m.shore, water if m.lake is None else m.lake, np.minimum(water, top))
    weight, upper = np.zeros(n), top.copy()
    phi_t, co = np.full(n, np.nan), np.full(n, np.nan)
    for k, (bx, bz) in enumerate(m.bases):
        low = np.minimum(np.interp(x, bx, bz), upper)
        a = np.maximum(low, zb)
        thick = np.maximum(upper - a, 0.0)
        in_water = np.clip(np.minimum(upper, water) - a, 0.0, thick)
        weight += (thick - in_water) * moist[k] + in_water * wet[k]
        here = (zb >= low - 1e-9) & (zb <= upper + 1e-9) & np.isnan(phi_t)
        phi_t[here], co[here] = tan[k], coh[k]
        upper = low
    if np.isnan(phi_t).any():
        return None  # below the explored depth
    return weight * np.diff(edges), phi_t, co, water


def lake_forces(m: Model, edges):
    """Open water on the surface of each slice [kN/m]: weight, thrust into the slope and height of the thrust."""
    x = np.minimum(edges, m.shore)
    ground = np.interp(x, m.gx, m.gz)
    if m.lake is None:
        zero = np.zeros(len(edges) - 1)
        return zero, zero, zero
    over = np.maximum(m.lake - ground, 0.0)
    mean = WATER * (over[:-1] + over[1:]) / 2
    return mean * np.diff(x), mean * np.diff(ground), (ground[:-1] + ground[1:]) / 2


def _surcharge(m: Model, edges, pushes, gq: float):
    """Permanent and variable vertical load of each slice; variable loads only where they push (``pushes``)."""
    fixed, variable = np.zeros(len(edges) - 1), np.zeros(len(edges) - 1)
    for (x0, x1), p, permanent in m.strips:
        part = np.clip(np.minimum(edges[1:], x1) - np.maximum(edges[:-1], x0), 0.0, None) * p
        if permanent:
            fixed += part
        else:
            variable += np.where(pushes, part * gq, 0.0)
    return fixed, variable


def nail_forces(m: Model, edges, line):
    """Force of every nail that crosses the slip line (heights ``line`` at the ``edges``): index of the slice, force per metre, cos, sin."""
    out = []
    for hx, hz, tx, tz, c, s, length, tendon, bond, plate in m.bars:
        gap = line - (hz - (edges - hx) * s / c)            # slip line above the nail's axis: positive
        cross = np.flatnonzero(gap[:-1] * gap[1:] <= 0)
        for i in cross:
            share = 0.0 if gap[i] == gap[i + 1] else gap[i] / (gap[i] - gap[i + 1])
            x = edges[i] + share * (edges[i + 1] - edges[i])
            front = (x - hx) / c
            if 0 <= front <= length:
                force = min(tendon, bond * (length - front), plate + bond * front)
                out.append((int(i), force, c, s))
                break
    return out


def utilisation(m: Model, c: Circle, strength, gq: float, n: int = 40) -> float | None:
    """mu = E/R of a circle after Bishop; None when the circle is not a valid slip surface."""
    edges = np.linspace(c.x1, c.x2, n + 1)
    x, width = (edges[:-1] + edges[1:]) / 2, (c.x2 - c.x1) / n
    s = (x - c.x) / c.r
    if np.abs(s).max() >= 1:
        return None
    zb = c.z - c.r * np.sqrt(1 - s * s)
    # inclination of the slip surface from the chord of the slice: its length is right also where the arc is steep
    ze = c.z - np.sqrt(np.maximum(c.r ** 2 - (edges - c.x) ** 2, 0.0))
    cos = width / np.hypot(width, np.diff(ze))
    sin = np.diff(ze) / np.hypot(width, np.diff(ze))
    got = _columns(m, edges, zb, strength)
    if got is None:
        return None
    weight, phi_t, co, water = got
    fixed, variable = _surcharge(m, edges, s > 0, gq)
    u = np.maximum(water - zb, 0.0) * WATER * width
    lake, thrust, high = lake_forces(m, edges)
    weight = weight + lake
    held, pressed = float((thrust * (c.z - high)).sum()) / c.r, np.zeros(n)
    for i, force, cn, sn in nail_forces(m, edges, ze) if m.bars else ():
        held += force * (cos[i] * cn - sin[i] * sn)         # share along the slip surface
        pressed[i] += force * sn
    worst = None
    for extra in ((variable, np.zeros(n)) if variable.any() else (variable,)):  # variable loads only when unfavourable
        v = weight + fixed + extra
        drive = float((v * s).sum()) - held
        if drive <= 1e-9:
            continue
        mu = 1.0
        for _ in range(100):
            m_alpha = cos + mu * phi_t * sin
            # a small m_alpha at the toe gives absurd forces; at a steep crest it is only the length of the arc
            if m_alpha[s < 0].min(initial=1.0) < .2 or m_alpha.min() < 1e-3:
                return None
            new = drive / float(((np.maximum(v + pressed - u, 0.0) * phi_t + co * width) / m_alpha).sum() or 1e-9)
            if abs(new - mu) < 1e-6 * max(new, 1.0):
                mu = new
                break
            mu = .5 * (mu + new) if new > 5 else new
        else:
            return None
        worst = mu if worst is None else max(worst, mu)
    return worst


def _circle(x1: float, z1: float, x2: float, z2: float, rise: float) -> Circle | None:
    """Circle through two points of the surface whose arc hangs ``rise`` below the chord."""
    chord = math.hypot(x2 - x1, z2 - z1)
    if chord < 1e-6 or rise <= 0 or rise >= chord / 2:
        return None
    r = (chord ** 2 / 4 + rise ** 2) / (2 * rise)
    h = r - rise
    nx, nz = -(z2 - z1) / chord, (x2 - x1) / chord
    xc, zc = (x1 + x2) / 2 + nx * h, (z1 + z2) / 2 + nz * h
    if zc <= max(z1, z2) + 1e-6:
        return None  # the arc would overhang
    return Circle(xc, zc, r, x1, x2)


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    circle: tuple[float, float, float, float, float]  # x, z, r, x1, x2 in the coordinates of the input
    f_char: float


def search(m: Model, strength, gq: float, min_depth: float = .5, grid: int = 16) -> tuple[Circle, bool]:
    """The most unfavourable circle, and True when it touches the edge of the model."""
    from scipy.optimize import minimize
    lo, hi = float(m.gx[0]), float(m.gx[-1])

    def surface(x):
        return float(np.interp(x, m.gx, m.gz))

    def value(v, n: int = 40) -> tuple[float, Circle | None]:
        x1, x2, share = v
        if not (lo <= x1 < x2 <= hi) or not .005 <= share <= .499:
            return 0.0, None
        z1, z2 = surface(x1), surface(x2)
        chord = math.hypot(x2 - x1, z2 - z1)
        c = _circle(x1, z1, x2, z2, share * chord)
        if c is None:
            return 0.0, None
        xs = np.concatenate([np.linspace(x1, x2, 60), np.linspace(x1, x2, 481)[[1, 2, 3, -4, -3, -2]],
                             m.gx[(m.gx > x1) & (m.gx < x2)]])
        arg = c.r ** 2 - (xs - c.x) ** 2
        cover = np.interp(xs, m.gx, m.gz) - (c.z - np.sqrt(np.maximum(arg, 0)))
        if cover.min() < -1e-7:
            return 0.0, None  # the arc comes out of the ground in between
        if cover.max() < min_depth:
            return 0.0, None  # skin slides thinner than the limit do not count
        mu = utilisation(m, c, strength, gq, n)
        if mu is None:
            return 0.0, None
        c.mu = mu
        return mu, c
    # breakpoints of the surface are natural entry and exit points
    xs = np.unique(np.concatenate([np.linspace(lo, hi, 2 * grid), m.gx]))
    found = []
    for i, x1 in enumerate(xs):
        for x2 in xs[i + 1:]:
            if surface(x2) <= surface(x1) + 1e-6:
                continue
            for share in (.03, .06, .1, .14, .18, .23, .28, .34, .4, .46):
                mu, c = value((x1, x2, share))
                if c:
                    found.append((mu, (x1, x2, share)))
    if not found:
        raise Refusal(t("Keine zulässige Gleitfläche gefunden: Gelände, Erkundungstiefe und Mindestdicke prüfen."))
    found.sort(key=lambda v: -v[0])
    starts, best = [], (0.0, None, None)
    for mu, v in found:  # refine from different places, not five neighbours
        if all(abs(v[0] - w[0]) + abs(v[1] - w[1]) > .08 * (hi - lo) for w in starts):
            starts.append(v)
        if len(starts) == 6:
            break
    for v in starts:
        res = minimize(lambda q: -value(q)[0], v, method="Nelder-Mead",
                       options={"xatol": 1e-3, "fatol": 1e-5, "maxiter": 400,
                                "initial_simplex": [v, (v[0] + .03 * (hi - lo), v[1], v[2]), (v[0], v[1] - .03 * (hi - lo), v[2]),
                                                    (v[0], v[1], min(v[2] * 1.2, .49))]})
        mu, c = value(res.x)
        if c and mu > best[0]:
            best = (mu, c, res.x)
        mu, c = value(v)
        if c and mu > best[0]:
            best = (mu, c, v)
    # last refinement with thin slices
    res = minimize(lambda q: -value(q, 160)[0], best[2], method="Nelder-Mead",
                   options={"xatol": 1e-3, "fatol": 1e-5, "maxiter": 200})
    c = max((value(res.x, 160), value(best[2], 160)), key=lambda v: v[0])[1] or best[1]
    edge = c.x1 < lo + .005 * (hi - lo) or c.x2 > hi - .005 * (hi - lo)
    return c, edge


def design(m: Model, situation: str = "BS-P", undrained: bool = False, min_depth: float = .5) -> Result:
    f = FACTORS[situation]
    strength = _strength(m, undrained, f["m"])
    c, edge = search(m, strength, f["q3"], min_depth)
    mu, fine = utilisation(m, c, strength, f["q3"], 60), utilisation(m, c, strength, f["q3"], 240)
    if mu is None or fine is None:
        raise Refusal(t("Die Berechnung konvergiert nicht."))
    plain = _strength(m, undrained, 1.0)
    c0, _ = search(m, plain, 1.0, min_depth)
    f_char = 1 / utilisation(m, c0, plain, 1.0, 240)
    notes = [t("Nur kreisförmige Gleitflächen. Dünne weiche Schichten brauchen zusätzlich gerade oder "
               "zusammengesetzte Gleitflächen."),
             t("Gleitflächen dünner als {d:.2f} m sind nicht untersucht (Oberflächenerosion, örtliche Rutschungen).", d=min_depth)]
    if edge:
        notes.insert(0, t("Die maßgebende Gleitfläche liegt am Rand des Modells: Geländelinie verlängern."))
    floor = min(float(np.interp(x, *m.bases[-1])) for x in np.linspace(c.x1, c.x2, 20))
    if c.z - c.r < floor + .1:
        notes.insert(0, t("Die maßgebende Gleitfläche liegt an der Erkundungstiefe. Tiefere Gleitflächen können ungünstiger sein."))
    if m.water:
        notes.append(t("Porenwasserdruck hydrostatisch unter dem Grundwasserspiegel."))
    if m.lake is not None:
        notes.insert(0, lake_note())
    sign = -1 if m.flip else 1
    tr = Trace()
    tr.head(t("Geländebruch nach Bishop, GEO-3"))
    for la, _ in m.layers:
        k, fd = (("cu", la.cu), 0.0) if undrained and la.cohesive else (("c'", la.c), la.phi)
        phi_d = math.degrees(math.atan(math.tan(math.radians(fd)) / f["m"]))
        tr.add(la.name, f"φ_k = {num(fd, 1)}°, {k[0]}_k = {num(k[1], 1)} kN/m²; γ_φ = γ_c = {num(f['m'])}",
               f"φ_d = {num(phi_d, 2)}°, c_d = {num(k[1] / f['m'], 2)} kN/m²")
    tr.add(t("Gleitkreis"), t("Mittelpunkt x; z; Radius"), f"{num(sign * c.x)}; {num(c.z)}; {num(c.r)}", "m")
    rows = _slices(m, c, strength, f["q3"], fine)
    if m.bars:
        tr.add(t("Nägel"), t("haltender Anteil Σ N · cos (ϑ + ε)"), held(m, c), "kN/m", 1)
    if m.lake is not None:
        edges = np.linspace(c.x1, c.x2, 241)
        lake, thrust, high = lake_forces(m, edges)
        tr.add(t("Freies Wasser"), t("Gewicht W auf dem Gelände, in G enthalten"), float(lake.sum()), "kN/m", 1)
        tr.add("M_W / r", t("Wasserdruck H gegen die Böschung: Σ H · (z_M − z) / r"), float((thrust * (c.z - high)).sum()) / c.r, "kN/m", 1)
    tr.add("E_M / r", "Σ (G + P) · sin ϑ" + (" − M_W / r" if m.lake is not None else "") + (" − Σ N · cos (ϑ + ε)" if m.bars else ""), rows[0], "kN/m", 1)
    tr.add("R_M / r", "Σ [(G + P − u·b) · tan φ_d + c_d·b] / (cos ϑ + μ · tan φ_d · sin ϑ)", rows[1], "kN/m", 1)
    tr.add("μ", "E_M / R_M", fine, "", 3)
    tr.add(t("Lamellen"), t("Unterschied zwischen 60 und 240 Lamellen"), abs(mu / fine - 1) * 100, "%", 2)
    tr.add(t("zum Vergleich: globale Sicherheit"), t("ohne Teilsicherheitsbeiwerte, eigener Gleitkreis"), f_char, "", 2)
    kind = t("Anfangszustand (cu)") if undrained else t("Endzustand (φ', c')")
    ends = sorted((sign * c.x1, sign * c.x2))
    return Result([Check(t("Geländebruch"), fine, kind)], tr, notes, (sign * c.x, c.z, c.r, *ends), f_char)


def height(m: Model, x: float) -> float:
    """Ground level at x in the coordinates of the input."""
    return float(np.interp(-x if m.flip else x, m.gx, m.gz))


def held(m: Model, c: Circle) -> float:
    """Share of the nail forces along the circle."""
    edges = np.linspace(c.x1, c.x2, 241)
    ze = c.z - np.sqrt(np.maximum(c.r ** 2 - (edges - c.x) ** 2, 0.0))
    out = 0.0
    for i, force, cn, sn in nail_forces(m, edges, ze):
        a = math.atan2(ze[i + 1] - ze[i], edges[i + 1] - edges[i])
        out += force * (math.cos(a) * cn - math.sin(a) * sn)
    return out


def _slices(m, c, strength, gq, mu) -> tuple[float, float]:
    """Driving and resisting sums for the written-out result."""
    n = 240
    edges = np.linspace(c.x1, c.x2, n + 1)
    s = ((edges[:-1] + edges[1:]) / 2 - c.x) / c.r
    weight = _columns(m, edges, c.z - c.r * np.sqrt(1 - s * s), strength)[0]
    fixed, variable = _surcharge(m, edges, s > 0, gq)
    lake, thrust, high = lake_forces(m, edges)
    drive = float(((weight + lake + fixed + variable) * s).sum()) - float((thrust * (c.z - high)).sum()) / c.r - held(m, c)
    return drive, drive / mu
