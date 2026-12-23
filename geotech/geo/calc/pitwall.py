"""Excavation wall: sheet pile or in-situ wall and soldier pile wall (Trägerbohlwand), without support or with one row of anchors. No Streamlit.

Depths z are measured downwards from the ground behind the wall. Forces are per metre of wall. Supports: free or fixed (Blum) in the ground.
Sources: DIN 4085 (earth pressure), DIN 1054, EAB (redistribution EB 69/70, embedment EB 26, vertical balance EB 9), Weißenbach (soldier piles), Kranz (deep plane).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from geo.calc.trace import FACTORS, WATER, Check, Refusal, Soil, Trace, need
from geo.calc.wall import kach, kagh
from geo.i18n import num, t

T_MIN = .5         # shorter toes are not proposed [m]
F_SINGLE = .9      # safety factor on the single girder's resistance (Weißenbach)
D_GIRDER = .6      # wall friction of a girder, share of phi: K stays 3 % below the published 7.12 (phi = 35°)


def kpgh(phi: float, delta: float = 0.0) -> float:
    """Horizontal passive coefficient with curved slip surfaces (Sokolovski/Pregl, DIN 4085), vertical wall, level ground. ``delta`` <= 0, degrees."""
    p, d = math.radians(phi), math.radians(-abs(delta))
    return (1 + math.sin(p)) / (1 - math.sin(p)) * (1 - .53 * d) ** (.26 + 5.96 * p) * math.cos(d)


def kpch(phi: float) -> float:
    """Coefficient of the cohesion without wall friction (Rankine): the cautious value."""
    p = math.radians(phi)
    return 2 * math.cos(p) / (1 - math.sin(p))


@dataclass
class Pit:
    """What the engineer chooses."""
    kind: str = "sheet"            # "sheet" or "soldier"
    depth: float = 5.0             # H, excavation [m]
    anchor: float | None = 1.5     # depth of the anchor head, None = cantilever
    incline: float = 15.0          # of the anchor [°]
    support: str = "free"          # "free" or "fixed" (only with an anchor)
    embed: float | None = None     # chosen embedment, None = the smallest possible
    p: float = 10.0                # surcharge [kN/m²]
    redistribute: bool = True
    delta_a: float = 2 / 3         # share of phi
    delta_p: float = 2 / 3
    kappa: float = .6              # position of the free ground support, share of the embedment
    weight: float = 1.0            # of the wall [kN/m²]
    water_out: float | None = None
    water_in: float | None = None
    seep: bool = True              # flow around the toe
    spacing: float = 2.0           # girders [m]
    girder: float = .4             # width of the girder or its concrete foot [m]
    a_spacing: float = 2.0         # anchors [m]
    grout: float = 4.0             # length of the grout body [m]
    length: float | None = None    # chosen anchor length, None = the smallest possible
    pull: float | None = None      # characteristic pull-out resistance of one anchor [kN]
    foot: float | None = None      # characteristic vertical resistance [kN/m]


@dataclass
class Profile:
    """Pressures over the depth, doubled at jumps."""
    z: np.ndarray
    sig_o: np.ndarray     # effective vertical stress behind
    eg: np.ndarray        # active: soil, cohesion, permanent surcharge
    eq: np.ndarray        # active: variable surcharge
    tan_a: np.ndarray
    w: np.ndarray         # net water pressure
    sig_i: np.ndarray     # effective vertical stress in front
    phi: np.ndarray
    c: np.ndarray
    minimum: list[str]


def integral(y, z) -> float:
    return float(np.sum((y[1:] + y[:-1]) / 2 * np.diff(z)))


def running(y, z) -> np.ndarray:
    return np.concatenate([[0.0], np.cumsum((y[1:] + y[:-1]) / 2 * np.diff(z))])


def split(p: float) -> tuple[float, float]:
    """An area load up to 10 kN/m² counts as permanent (EAB EB 24)."""
    return min(p, 10.0), max(p - 10.0, 0.0)


def heads(pit: Pit, end: float) -> tuple[float, float, float]:
    """Water level behind, in front, and the hydraulic gradient along the wall."""
    if pit.water_out is None:
        return math.inf, math.inf, 0.0
    outer = pit.water_out
    inner = max(outer, pit.depth) if pit.water_in is None else pit.water_in
    if inner < outer - 1e-9:
        raise Refusal(t("Der Wasserstand in der Baugrube liegt höher als außen."))
    if outer >= end or inner >= end or not pit.seep:
        return outer, inner, 0.0
    return outer, inner, (inner - outer) / ((end - outer) + (end - inner))


def profile(layers: list[Soil], pit: Pit, end: float, level: float | None = None, n: int = 240) -> Profile:
    h = pit.depth
    if layers[-1].bottom < end - 1e-6:
        raise Refusal(t("Die Erkundung reicht nicht bis zum Wandfuß ({z:.2f} m).", z=end))
    outer, inner, grad = heads(pit, end)
    marks = sorted({0.0, end, h} | {la.bottom for la in layers if la.bottom < end} | {v for v in (pit.anchor, outer, inner, level) if v is not None and 0 < v < end})
    parts: dict[str, list] = {k: [] for k in ("z", "so", "si", "w", "eg", "eq", "tan", "phi", "c")}
    p_g, p_q = split(pit.p)
    so = si = 0.0
    minimum = []
    for a, b in zip(marks, marks[1:]):
        mid = (a + b) / 2
        la = next(v for v in layers if v.top <= mid < v.bottom)
        need(la, "phi", "c")
        wet_o, wet_i = mid > outer, mid > inner
        need(la, "gamma_sub" if wet_o or wet_i else "gamma"), need(la, "gamma") if not (wet_o and wet_i) else None
        m = max(6, round(n * (b - a) / end))
        z = np.linspace(a, b, m + 1)
        g_o = la.gamma_sub + grad * WATER if wet_o else la.gamma
        g_i = la.gamma_sub - grad * WATER if wet_i else la.gamma
        if g_i <= 0:
            raise Refusal(t("Die Strömung hebt den Boden vor der Wand an (hydraulischer Grundbruch): Wand länger ausführen oder Wasserstand außen absenken."))
        s_o = so + g_o * (z - a)
        s_i = si + g_i * (z - max(a, h)) if mid > h else np.zeros(m + 1)
        delta = pit.delta_a * la.phi
        ka, kc = kagh(la.phi, delta), kach(la.phi, delta)
        e = (s_o + p_g) * ka - la.c * kc
        if la.c > 0:
            low = (s_o + p_g) * kagh(max(40.0, la.phi), pit.delta_a * 40.0)
            if (low > e + 1e-9).any() and la.name not in minimum:
                minimum.append(la.name)
            e = np.maximum(e, low)
        u_o = WATER * (1 - grad) * np.maximum(z - outer, 0) if outer < math.inf else 0 * z
        u_i = WATER * (1 + grad) * np.maximum(z - inner, 0) if inner < math.inf else 0 * z
        if mid < h:  # water in the pit above its base presses on the wall as well
            u_i = u_i if inner < h else 0 * z
        for key, val in (("z", z), ("so", s_o), ("si", s_i), ("w", u_o - u_i), ("eg", np.maximum(e, 0)), ("eq", p_q * ka + 0 * z), ("tan", math.tan(math.radians(delta)) + 0 * z),
                         ("phi", la.phi + 0 * z), ("c", la.c + 0 * z)):
            parts[key].append(val)
        so, si = float(s_o[-1]), float(s_i[-1]) if mid > h else 0.0
    v = {k: np.concatenate(x) for k, x in parts.items()}
    return Profile(v["z"], v["so"], v["eg"], v["eq"], v["tan"], v["w"], v["si"], v["phi"], v["c"], minimum)


def ratio(kind: str, share: float) -> tuple[float, bool]:
    """EAB load figures for one row of supports: e_top / e_bottom, step at half the depth. False: outside the range of the recommendation."""
    if share <= .1 + 1e-9:
        return 1.0, True
    if share <= .2 + 1e-9:
        return (1.5 if kind == "soldier" else 1.2), True
    return (2.0 if kind == "soldier" else 1.5), share <= .3 + 1e-9


def redistributed(pr: Profile, pit: Pit) -> np.ndarray:
    """The permanent earth pressure above the excavation base in the shape of the load figure, same force."""
    above = np.arange(len(pr.z)) <= int(np.flatnonzero(np.isclose(pr.z, pit.depth))[0])
    force = integral(pr.eg[above], pr.z[above])
    k, _ = ratio(pit.kind, pit.anchor / pit.depth)
    low = force / (pit.depth / 2 * (1 + k))
    out = pr.eg.copy()
    out[above] = np.where(pr.z[above] < pit.depth / 2, k * low, low)
    return out


def passive(pr: Profile, pit: Pit, scale: float, end: float) -> tuple[np.ndarray, float, float, dict]:
    """Shape of the resistance in front (per m), its characteristic force per metre of wall, tan of its inclination, details."""
    front = pr.z >= pit.depth - 1e-9
    first = int(np.flatnonzero(np.isclose(pr.z, pit.depth))[-1])     # the lower side of a jump
    front[:first] = False
    info: dict = {}

    def field_of(k_of):
        e = np.zeros(len(pr.z))
        for phi in np.unique(pr.phi[front]):
            m = front & (pr.phi == phi)
            e[m] = pr.sig_i[m] * k_of(phi) + pr.c[m] * kpch(phi)
        return e
    if pit.kind == "sheet":
        e = field_of(lambda phi: kpgh(phi, scale * pit.delta_p * phi))
        force = integral(e, pr.z)
        tan = integral(e * np.tan(np.radians(scale * pit.delta_p * pr.phi)), pr.z) / force
        return e, force, tan, info
    embed = end - pit.depth
    e = field_of(lambda phi: kpgh(phi, scale * D_GIRDER * phi))
    plain = field_of(lambda phi: kpgh(phi, 0))
    phi = integral(np.where(front, pr.phi, 0), pr.z) / embed
    width = girder_width(embed, pit.girder, phi)
    single = F_SINGLE * integral(e, pr.z) * width
    joined = integral(e, pr.z) * pit.girder + integral(plain, pr.z) * (pit.spacing - pit.girder)
    info = {"single": single, "joined": joined, "width": width, "phi": phi}
    tan = integral(e * np.tan(np.radians(scale * D_GIRDER * pr.phi)), pr.z) / integral(e, pr.z)
    return e, min(single, joined) / pit.spacing, tan, info


def girder_width(embed: float, b: float, phi: float) -> float:
    """Equivalent width of the resistance in front of one girder: b + 0.6 t tan(phi), reduced for narrow girders (b < 0.3 t)."""
    b0 = max(b, .3 * embed)
    return (b0 + .6 * embed * math.tan(math.radians(phi))) * math.sqrt(b / b0)


@dataclass
class Forces:
    a: float
    b: float
    c: float


def _reaction(pr: Profile, pit: Pit, e: np.ndarray, end: float, free: bool) -> np.ndarray:
    """Shape of the ground reaction with the force 1."""
    if not free:
        return e / integral(e, pr.z)
    x = np.clip((pr.z - pit.depth) / (end - pit.depth), 0, 1)
    k = min(pit.kappa, 2 / 3)
    shape = x if k > .6665 else 1 + (k - .5) / (1 / 3 - k / 2) * x
    front = np.arange(len(pr.z)) >= int(np.flatnonzero(np.isclose(pr.z, pit.depth))[-1])
    shape = np.where(front, shape, 0.0)
    return shape / integral(shape, pr.z)


def balance(load: np.ndarray, pr: Profile, pit: Pit, shape: np.ndarray, end: float, free: bool) -> Forces:
    z = pr.z
    total, moment = integral(load, z), integral(load * z, z)
    centre = integral(shape * z, z)
    if pit.anchor is None:                              # cantilever: moments about the toe
        b = integral(load * (end - z), z) / (end - centre)
        return Forces(0.0, b, b - total)
    if free:
        b = (moment - total * pit.anchor) / (centre - pit.anchor)
        return Forces(total - b, b, 0.0)
    # Blum: fixed at the toe, no deflection at the anchor
    a, arm = pit.anchor, end - pit.anchor
    x = end - z
    line = np.where(z >= a, x ** 2 / 6 * (3 * arm - x), arm ** 2 / 6 * (3 * x - arm))
    m = np.array([[arm, end - centre], [arm ** 3 / 3, integral(shape * line, z)]])
    aa, b = np.linalg.solve(m, [integral(load * x, z), integral(load * line, z)])
    return Forces(float(aa), float(b), float(aa + b - total))


@dataclass
class State:
    """Everything at one embedment."""
    end: float                  # depth of the toe of the static system
    pr: Profile
    load_g: np.ndarray
    load_q: np.ndarray
    shape: np.ndarray
    g: Forces
    q: Forces
    resist: float               # characteristic, per m
    tan_p: float
    info: dict
    scale: float
    down: tuple[float, float]   # permanent and variable vertical forces, characteristic
    b_d: float
    mu: float

    def design(self, f: dict, what: str) -> float:
        return f["g"] * getattr(self.g, what) + f["q"] * getattr(self.q, what)


def state(layers: list[Soil], pit: Pit, f: dict, embed: float, scale: float = 1.0) -> State:
    end = pit.depth + embed
    free = pit.anchor is not None and pit.support == "free"
    pr = profile(layers, pit, end)
    eg = redistributed(pr, pit) if pit.redistribute and pit.anchor is not None else pr.eg.copy()
    eq = pr.eq.copy()
    if pit.kind == "soldier":                           # no active pressure on the girders below the base
        first = int(np.flatnonzero(np.isclose(pr.z, pit.depth))[-1])
        eg[first:] = eq[first:] = 0.0
    e, force, tan, info = passive(pr, pit, scale, end)
    if force <= 0:
        raise Refusal(t("Vor der Wand gibt es keinen Erdwiderstand."))
    shape = _reaction(pr, pit, e, end, free)
    g, q = balance(eg + pr.w, pr, pit, shape, end, free), balance(eq, pr, pit, shape, end, free)
    # the friction part belongs to the pressure before the redistribution
    lever = math.tan(math.radians(pit.incline)) if pit.anchor is not None else 0.0
    keep = pr.eg if pit.kind == "sheet" else np.where(np.arange(len(pr.z)) <= int(np.flatnonzero(np.isclose(pr.z, pit.depth))[0]), pr.eg, 0)
    down = (pit.weight * end + integral(keep * pr.tan_a, pr.z) + g.a * lever, integral(eq * pr.tan_a, pr.z) + q.a * lever)
    b_d = f["g"] * g.b + f["q"] * q.b
    return State(end, pr, eg + pr.w, eq, shape, g, q, force, tan, info, scale, down, b_d, b_d / (force / f["rv"]))


def upward(s: State) -> float:
    """Inner vertical balance: upward friction of the ground support / downward forces (characteristic). The half of C counts against B."""
    out = 0.0
    for b, c, v in ((s.g.b, s.g.c, s.down[0]), (s.g.b + s.q.b, s.g.c + s.q.c, sum(s.down))):
        up = max(b - max(c, 0) / 2, 0) * s.tan_p
        out = max(out, up / v if v > 0 else (99.0 if up > 1e-9 else 0.0))
    return out


def balanced(layers, pit, f, embed) -> State:
    """The state with the largest wall friction in front that the vertical balance allows."""
    s = state(layers, pit, f, embed)
    if upward(s) <= 1:
        return s
    lo, hi = 0.0, 1.0
    for _ in range(12):
        mid = (lo + hi) / 2
        s = state(layers, pit, f, embed, mid)
        lo, hi = (mid, hi) if upward(s) <= 1 else (lo, mid)
    return state(layers, pit, f, embed, lo)


@dataclass
class Plane:
    """Deep sliding plane (Kranz) for one anchor length."""
    length: float
    theta: float
    weight: float
    e1: tuple[float, float]
    e2: float
    phi: float
    c: float
    limit: float      # characteristic anchor force that the body can bear [kN/m]
    mu: float
    point: tuple[float, float, float]    # distance and depth of the middle of the grout, depth of the foot point


def kranz(weight: float, e1h: float, e1v: float, e2h: float, theta: float, phi: float, incline: float, cohesion: float = 0.0) -> float:
    """Largest anchor force from the balance of the soil body between wall, sliding plane and equivalent anchor wall. Degrees."""
    th, a = math.radians(theta), math.radians(incline)
    k = math.tan(math.radians(phi - theta))
    return ((weight - e1v - cohesion * math.sin(th)) * k + e1h - e2h + cohesion * math.cos(th)) / (math.cos(a) + math.sin(a) * k)


def deep_plane(layers: list[Soil], pit: Pit, f: dict, foot: float, length: float, force: tuple[float, float]) -> Plane:
    """``force``: permanent and variable anchor force along the anchor, characteristic."""
    a = math.radians(pit.incline)
    reach = length - pit.grout / 2
    x, y = reach * math.cos(a), pit.anchor + reach * math.sin(a)
    theta = math.degrees(math.atan2(foot - y, x))
    still = Pit(**{**vars(pit), "seep": False, "water_in": pit.water_out})
    n = 200
    xs = (np.arange(n) + .5) / n * x
    zs = foot - (foot - y) * xs / x
    deep = max(foot, y)
    base = profile(layers, still, max(deep, pit.depth + .01), min(foot, y))
    sig = np.interp(zs, base.z, base.sig_o)
    at = np.clip(np.searchsorted(base.z, zs, side="right"), 0, len(base.z) - 1)
    weight = float(sig.sum() * x / n)
    phi = math.degrees(math.atan(float((np.tan(np.radians(base.phi[at])) * sig).sum() / max(sig.sum(), 1e-9))))
    coh = float(base.c[at].sum() * x / n / math.cos(math.radians(theta)))
    worst = None
    for p, demand in ((split(pit.p)[0], f["g"] * force[0]), (pit.p, f["g"] * force[0] + f["q"] * force[1])):
        front = profile(layers, Pit(**{**vars(still), "p": p}), max(deep, pit.depth + .01), min(foot, y))
        back = profile(layers, Pit(**{**vars(still), "p": p, "delta_a": 0.0}), max(deep, pit.depth + .01), min(foot, y))
        m1, m2 = front.z <= foot + 1e-9, back.z <= y + 1e-9
        e1 = front.eg + front.eq
        e1h, e1v = integral(e1[m1], front.z[m1]), integral((e1 * front.tan_a)[m1], front.z[m1])
        e2 = integral((back.eg + back.eq)[m2], back.z[m2])
        total = weight + (p * x if theta > phi else 0.0)     # favourable surcharge is left out
        limit = kranz(total, e1h, e1v, e2, theta, phi, pit.incline, coh)
        mu = demand / (limit / f["rv"]) if limit > 0 else 99.0
        if worst is None or mu > worst.mu:
            worst = Plane(length, theta, total, (e1h, e1v), e2, phi, coh, limit, mu, (x, y, foot))
    return worst


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    state: State
    embed: float                 # to be built
    needed: float | None
    anchor_d: float              # along the anchor, per m
    z: np.ndarray
    shear: np.ndarray            # design values
    moment: np.ndarray
    front: np.ndarray            # ground reaction, design
    plane: Plane | None
    vertical_d: float


def _least(layers, pit: Pit, f: dict) -> State:
    """Smallest static embedment with fulfilled ground support, at least ``T_MIN``."""
    room = layers[-1].bottom - pit.depth
    prev = None
    for i in range(int((room - T_MIN) / .1) + 1):
        e = T_MIN + .1 * i
        try:
            s = balanced(layers, pit, f, e)
        except Refusal:                 # for example heave at a very short toe
            prev = None
            continue
        good = s.mu <= 1 and s.b_d >= 0 and joined(layers, pit, f, s) <= 1
        if good:
            if prev is None:
                return s
            lo, hi = prev, e
            for _ in range(9):
                mid = (lo + hi) / 2
                m = balanced(layers, pit, f, mid)
                if m.mu <= 1 and joined(layers, pit, f, m) <= 1:
                    hi, s = mid, m
                else:
                    lo = mid
            return s
        prev = e
    raise Refusal(t("Bis zum Ende der Erkundung reicht der Erdwiderstand nicht aus: tiefer erkunden, Anker anordnen oder die Aushubtiefe verringern."))


def joined(layers, pit: Pit, f: dict, s: State) -> float:
    """Soldier piles: ground support plus the active pressure below the base against the plane passive pressure of a continuous wall."""
    if pit.kind != "soldier":
        return 0.0
    first = int(np.flatnonzero(np.isclose(s.pr.z, pit.depth))[-1])
    z = s.pr.z[first:]
    below = f["g"] * integral(s.pr.eg[first:], z) + f["q"] * integral(s.pr.eq[first:], z)
    e = np.array([si * kpgh(p, s.scale * 2 / 3 * p) + c * kpch(p) for si, p, c in zip(s.pr.sig_i[first:], s.pr.phi[first:], s.pr.c[first:])])
    return (s.b_d + below) / (integral(e, z) / f["rv"])


def design(layers: list[Soil], pit: Pit, situation: str = "BS-T") -> Result:
    f = FACTORS[situation]
    h, a = pit.depth, pit.anchor
    if h <= 0 or a is not None and not 0 <= a < h:
        raise Refusal(t("Der Anker muss über der Baugrubensohle liegen."))
    if pit.p < 0 or not 0 <= pit.incline <= 45 or not .5 <= pit.kappa <= .67:
        raise Refusal(t("Auflast, Ankerneigung oder Lage des Erdauflagers prüfen."))
    if pit.kind == "soldier":
        if not 0 < pit.girder < pit.spacing:
            raise Refusal(t("Trägerbreite und Trägerabstand prüfen."))
        if pit.water_out is not None and pit.water_out < h - 1e-9:
            raise Refusal(t("Eine Trägerbohlwand ist wasserdurchlässig: Das Grundwasser muss bis unter die Baugrubensohle abgesenkt sein."))
    if layers[-1].bottom <= h + .2:
        raise Refusal(t("Die Erkundung reicht nicht unter die Baugrubensohle."))
    longer = 1.0 if a is not None and pit.support == "free" else 1.2     # Blum: 20 % for the force at the toe
    needed = None
    try:
        s = _least(layers, pit, f)
        needed = (s.end - h) * longer
        if h + needed > layers[-1].bottom + 1e-6:
            raise Refusal(t("Die Erkundung reicht nicht bis zum Wandfuß ({z:.2f} m).", z=h + needed))
    except Refusal:
        if pit.embed is None:
            raise
    if pit.embed is not None:
        s = balanced(layers, pit, f, pit.embed / longer)
    embed = pit.embed if pit.embed is not None else needed
    tr, notes = Trace(), []
    pr, z = s.pr, s.pr.z

    p_g, p_q = split(pit.p)
    tr.head(t("Einwirkungen, charakteristisch, je m Wand"))
    seen = []
    for name, phi in ((la.name, la.phi) for la in layers if la.top < s.end):
        if (name, phi) not in seen:
            seen.append((name, phi))
            tr.add(f"K_agh, {name}", f"φ = {num(phi, 1)}°, δ_a = {num(pit.delta_a * phi, 1)}°", kagh(phi, pit.delta_a * phi), "", 3)
    above = z <= h + 1e-9
    tr.add("E_ah,G", t("Eigenlast und Auflast bis 10 kN/m², über der Sohle"), integral(pr.eg[above], z[above]), "kN/m", 1)
    if p_q:
        tr.add("E_ah,Q", t("Auflast über 10 kN/m², über der Sohle"), integral(pr.eq[above], z[above]), "kN/m", 1)
    if pr.w.any():
        tr.add("W", t("Wasserüberdruck"), integral(pr.w, z), "kN/m", 1)
    if a is not None and pit.redistribute:
        k, inside = ratio(pit.kind, a / h)
        tr.add(t("Erddruckumlagerung"), t("e_oben : e_unten bei Ankertiefe {x:.2f} · H", x=a / h), f"{num(k)} : 1")
        if not inside:
            notes.append(t("Der Anker liegt tiefer als 0,3 · H: Dafür gibt die EAB keine Lastfigur an. Gerechnet ist die Figur für 0,3 · H."))
    if pr.minimum:
        notes.append(t("Mindesterddruck (φ = 40°, c = 0) maßgebend in: {names}", names=", ".join(pr.minimum)))

    names = {None: t("nicht gestützt, im Boden eingespannt"), "free": t("frei aufgelagert"), "fixed": t("im Boden eingespannt (Blum)")}
    tr.head(t("Statisches System: {name}", name=names[None if a is None else pit.support]))
    tr.add("t_0" if longer > 1 else "t", t("rechnerische Einbindetiefe"), s.end - h, "m")
    if longer > 1:
        tr.add("t", "1,2 · t_0", embed, "m")
    if a is not None:
        tr.add("A_h,G; A_h,Q", "ΣM = 0", f"{num(s.g.a, 1)}; {num(s.q.a, 1)}", "kN/m")
    tr.add("B_h,G; B_h,Q", "ΣH = 0", f"{num(s.g.b, 1)}; {num(s.q.b, 1)}", "kN/m")
    if longer > 1:
        tr.add("C_h,G; C_h,Q", t("Ersatzkraft am Fuß"), f"{num(s.g.c, 1)}; {num(s.q.c, 1)}", "kN/m")

    tr.head(t("Erdauflager"))
    if pit.kind == "sheet":
        for name, phi in dict.fromkeys((la.name, la.phi) for la in layers if la.bottom > h and la.top < s.end):
            d = s.scale * pit.delta_p * phi
            tr.add(f"K_pgh, {name}", t("gekrümmte Gleitfläche, δ_p = −{d:.1f}°", d=d), kpgh(phi, d))
    else:
        i = s.info
        tr.add(t("Ersatzbreite eines Trägers"), f"b_0 = max(b; 0,3 t), (b_0 + 0,6 t · tan φ) · √(b / b_0), φ = {num(i['phi'], 1)}°", i["width"], "m")
        tr.add("E_ph,1", t("Einzelträger nach Weißenbach, mit Faktor 0,9"), i["single"], t("kN je Träger"), 1)
        tr.add("E_ph,2", t("durchgehende Wand, zwischen den Trägern δ_p = 0"), i["joined"], t("kN je Träger"), 1)
    tr.add("E_ph,k", "", s.resist, "kN/m", 1), tr.add("B_h,d", f"{num(f['g'])} · B_G + {num(f['q'])} · B_Q", s.b_d, "kN/m", 1)
    checks = [Check(t("Erdauflager"), s.mu, f"B_h,d = {num(s.b_d, 1)} ≤ {num(s.resist / f['rv'], 1)} kN/m")]
    if pit.kind == "soldier":
        checks.append(Check(t("Horizontales Gleichgewicht unter der Sohle"), joined(layers, pit, f, s), t("Erdauflager und Erddruck unter der Sohle gegen eine durchgehende Wand")))
    inner = upward(s)
    checks.append(Check(t("Vertikales Gleichgewicht, nach oben"), inner, t("B_v ≤ Eigengewicht, Erddruck- und Ankerneigung (charakteristisch)")))
    if s.scale < .999:
        notes.append(t("Der Wandreibungswinkel des Erdwiderstands ist auf {x:.0f} % verringert, damit das vertikale Gleichgewicht erfüllt ist.", x=s.scale * 100))

    # design forces along the wall
    load = f["g"] * s.load_g + f["q"] * s.load_q
    front = s.b_d * s.shape
    a_h = s.design(f, "a")
    shear = running(load - front, z) - (a_h * (z >= a) if a is not None else 0)
    if a is not None:
        first = int(np.flatnonzero(np.isclose(z, a))[0])     # the anchor force jumps between the doubled points
        shear[first] += a_h
    moment = -running(shear, z)
    top = int(np.argmax(np.abs(moment)))
    tr.head(t("Schnittgrößen, Bemessungswerte"))
    tr.add("max M_d", t("in {y:.2f} m Tiefe", y=float(z[top])), abs(float(moment[top])), "kNm/m", 1), tr.add("max |V_d|", "", float(np.abs(shear).max()), "kN/m", 1)
    if pit.kind == "soldier":
        tr.add(t("max M_d je Träger"), f"· {num(pit.spacing)} m", abs(float(moment[top])) * pit.spacing, "kNm", 1)

    vertical = f["g"] * s.down[0] + f["q"] * s.down[1]
    tr.add("V_d", t("nach unten, aus Eigengewicht, Erddruck- und Ankerneigung"), vertical, "kN/m", 1)
    if pit.foot:
        checks.append(Check(t("Vertikale Tragfähigkeit am Fuß"), vertical / (pit.foot / f["pile"]), f"{num(vertical, 1)} ≤ {num(pit.foot / f['pile'], 1)} kN/m"))
    else:
        notes.append(t("Die Abtragung der Vertikalkraft V_d am Wandfuß ist nicht nachgewiesen: dafür den charakteristischen Widerstand eingeben."))

    plane, along = None, 0.0
    if a is not None:
        cos = math.cos(math.radians(pit.incline))
        along = a_h / cos
        force = (s.g.a / cos, s.q.a / cos)
        foot = s.end
        if pit.support == "fixed":                           # zero shear in the embedment
            low = np.flatnonzero((z[1:] > h + 1e-9) & (np.sign(shear[1:]) != np.sign(shear[:-1])) & (shear[1:] < shear[:-1]))
            foot = float(z[low[0] + 1]) if len(low) else s.end
        start = max(5.0 + pit.grout, 0.0)
        end_ok = None
        if pit.length is None:
            for i in range(0, 161):
                try:
                    end_ok = deep_plane(layers, pit, f, foot, start + .25 * i, force)
                except Refusal:
                    break
                if end_ok.mu <= 1:
                    break
            plane = end_ok
        else:
            if pit.length <= pit.grout:
                raise Refusal(t("Der Anker muss länger als der Verpresskörper sein."))
            plane = deep_plane(layers, pit, f, foot, pit.length, force)
            if pit.length < start:
                notes.append(t("Die freie Ankerlänge ist kürzer als 5 m."))
        if plane is None:
            raise Refusal(t("Der Anker endet unter der erkundeten Tiefe."))
        tr.head(t("Anker und tiefe Gleitfuge (Kranz)"))
        tr.add("A_d", "A_h,d / cos α", along, "kN/m", 1), tr.add(t("A_d je Anker"), f"· {num(pit.a_spacing)} m", along * pit.a_spacing, "kN", 1)
        tr.add(t("Ankerlänge"), t("davon Verpresskörper {l:.2f} m", l=pit.grout), plane.length, "m"), tr.add("ϑ", t("Fußpunkt in {z:.2f} m, Mitte Verpresskörper in {y:.2f} m Tiefe", z=foot, y=plane.point[1]), plane.theta, "°", 1)
        tr.add("G; E_1h; E_1v; E_2h", "", "; ".join(num(v, 1) for v in (plane.weight, *plane.e1, plane.e2)), "kN/m")
        tr.add("φ; C", t("Mittel in der Gleitfuge"), f"{num(plane.phi, 1)}°; {num(plane.c, 1)} kN/m"), tr.add("A_max,k", t("Gleichgewicht des Bodenkörpers"), plane.limit, "kN/m", 1)
        checks.append(Check(t("Tiefe Gleitfuge"), plane.mu, f"A_d ≤ {num(plane.limit / f['rv'], 1)} kN/m, {t('Ankerlänge')} {num(plane.length)} m"))
        if pit.pull:
            checks.append(Check(t("Herausziehen des Ankers"), along * pit.a_spacing / (pit.pull / 1.1), f"{num(along * pit.a_spacing, 1)} ≤ {num(pit.pull / 1.1, 1)} kN"))
        else:
            notes.append(t("Der Herausziehwiderstand des Verpresskörpers folgt aus der Eignungsprüfung: Wert eingeben, um ihn nachzuweisen."))
    notes += [t("Nachgewiesen ist der Endzustand. Bauzustände (Aushub vor dem Einbau des Ankers, Rückbau) getrennt rechnen, Aushub vor dem Anker als nicht gestützte Wand."),
              t("Gesondert nachweisen: hydraulischer Grundbruch und Auftrieb (Module der Baugrube), Geländebruch (Modul Böschung), Bemessung von Wand, Ausfachung und Gurtung.")]
    if pit.support == "fixed" and a is not None or a is None:
        notes.append(t("Einspannung nach Blum: Verlängerung um 20 % für die Ersatzkraft am Fuß."))
    return Result(checks, tr, notes, s, embed, needed, along, z, shear, moment, front, plane, vertical)
