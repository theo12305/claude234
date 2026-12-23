"""Beam on springs: laterally loaded pile and strip footing on elastic ground. Cubic beam elements, springs integrated exactly. No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from geo.calc.footing import point_stress
from geo.calc.trace import FACTORS, Check, Refusal, Soil, Trace, cuts, layer_at, need, stress
from geo.i18n import num, t

GP, GW = np.polynomial.legendre.leggauss(4)


@dataclass
class Line:
    """Solution along the beam."""
    x: np.ndarray
    w: np.ndarray          # displacement [m]
    turn: np.ndarray       # rotation
    m: np.ndarray          # moment [kNm]
    v: np.ndarray          # shear [kN]
    p: np.ndarray          # reaction per length [kN/m]


def solve(x: np.ndarray, ei: float, spring, q=None, forces=(), moments=(), fixed_turn: bool = False, cap=None, no_tension: bool = False) -> Line:
    """``spring(x)`` [kN/m per m of length], ``q(x)`` [kN/m], ``forces`` / ``moments``: (node, value). ``cap(x)``: largest reaction per length; where it is
    reached the spring is replaced by the cap (repeated until nothing changes)."""
    from scipy.linalg import solveh_banded
    n = len(x) - 1
    h = np.diff(x)
    xi = (GP + 1) / 2
    shape = np.array([1 - 3 * xi ** 2 + 2 * xi ** 3, xi - 2 * xi ** 2 + xi ** 3, 3 * xi ** 2 - 2 * xi ** 3, xi ** 3 - xi ** 2])     # turns times h
    pts = x[:-1, None] + h[:, None] * xi[None, :]
    k0 = np.vectorize(spring)(pts).astype(float)
    load = np.vectorize(q)(pts).astype(float) if q else np.zeros_like(pts)
    top = np.vectorize(cap)(pts).astype(float) if cap else np.full(pts.shape, np.inf)
    scale = np.stack([np.ones(n), h, np.ones(n), h])                        # (4, n)
    bend = np.array([[12, 6, -12, 6], [6, 4, -6, 2], [-12, -6, 12, -6], [6, 2, -6, 4]], float)
    f0 = np.zeros(2 * n + 2)
    for i, val in forces:
        f0[2 * i] += val
    for i, val in moments:
        f0[2 * i + 1] += val
    stiff, extra = k0.copy(), np.zeros_like(pts)
    for _ in range(200):
        band, f = np.zeros((4, 2 * n + 2)), f0.copy()
        ke = bend[:, :, None] * scale[:, None, :] * scale[None, :, :] * ei / h ** 3
        ke = ke + np.einsum("ag,bg,eg,g,e->abe", shape, shape, stiff, GW / 2, h) * scale[:, None, :] * scale[None, :, :]
        fe = np.einsum("ag,eg,g,e->ae", shape, load - extra, GW / 2, h) * scale
        for a in range(4):
            f_idx = 2 * np.arange(n) + a
            np.add.at(f, f_idx, fe[a])
            for b in range(a, 4):
                np.add.at(band[3 - (b - a)], f_idx + (b - a), ke[a, b])
        if fixed_turn:
            band[3, 1] += 1e6 * ei / h[0]
        try:
            u = solveh_banded(band, f)
        except np.linalg.LinAlgError:           # every spring has reached its limit
            raise Refusal(t("Der Boden kann die Last nicht aufnehmen: keine Gleichgewichtslage gefunden.")) from None
        el = np.stack([u[2 * np.arange(n) + a] for a in range(4)]) * scale
        wg = np.einsum("ag,ae->eg", shape, el)
        new_k, new_p = k0.copy(), np.zeros_like(pts)
        over = k0 * np.abs(wg) > top * (1 + 1e-9)
        new_k[over], new_p[over] = 0.0, (np.sign(wg) * top)[over]
        if no_tension:
            up = wg < 0
            new_k[up], new_p[up] = 0.0, 0.0
        if np.array_equal(new_k > 0, stiff > 0) and np.allclose(new_p, extra):
            break
        stiff, extra = new_k, new_p
    else:
        raise Refusal(t("Der Boden kann die Last nicht aufnehmen: keine Gleichgewichtslage gefunden."))
    w, turn = u[::2], u[1::2]
    if not np.isfinite(w).all() or np.abs(w).max() > 5:
        raise Refusal(t("Der Boden kann die Last nicht aufnehmen: keine Gleichgewichtslage gefunden."))
    reaction = np.clip(np.array([spring(v) for v in x]) * w, 0 if no_tension else -np.inf, np.inf)
    if cap:
        lim = np.array([cap(v) for v in x])
        reaction = np.clip(reaction, -lim, lim)
    # shear and moment from equilibrium, starting at the first node
    rate = np.einsum("eg,g,e->e", load - extra - stiff * wg, GW / 2, h)
    arm = np.einsum("eg,g,e,eg->e", load - extra - stiff * wg, GW / 2, h, x[1:, None] - pts)
    v, m = np.zeros(n + 1), np.zeros(n + 1)
    point, turned = np.zeros(n + 1), np.zeros(n + 1)
    for i, val in forces:
        point[i] += val
    for i, val in moments:
        turned[i] += val
    hold = -1e6 * ei / h[0] * turn[0] if fixed_turn else 0.0
    left_v, left_m = 0.0, 0.0
    for i in range(n + 1):
        if i:
            left_m = m[i - 1] + v[i - 1] * h[i - 1] + arm[i - 1]
            left_v = v[i - 1] + rate[i - 1]
        v[i] = left_v + point[i]
        m[i] = left_m - turned[i] - (hold if i == 0 else 0)
    return Line(x, w, turn, m, v, reaction)


# ---------------------------------------------------------------- laterally loaded pile

@dataclass
class PileResult:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    line: Line              # governing (soft springs), characteristic, G + Q
    stiff: Line             # with stiff springs
    limit: np.ndarray       # e_ph * D along the pile
    zero: float             # depth of the first zero of the displacement
    capped: float           # depth down to which the limit governs
    values: list[tuple[str, str]]


def passive(layers: list[Soil], water: float | None, z: float) -> float:
    """Plane passive earth pressure without wall friction [kN/m²]: the limit of the reaction (DIN 1054, EA-Pfähle)."""
    la = layer_at(layers, z)
    need(la, "phi", "c")
    p = math.radians(la.phi)
    k = (1 + math.sin(p)) / (1 - math.sin(p))
    return stress(layers, water, z) * k + 2 * la.c * math.sqrt(k)


def lateral(layers: list[Soil], water: float | None, head: float, length: float, dia: float, e_mod: float, h_g: float, h_q: float, m_g: float, m_q: float,
            situation: str = "BS-P", fixed: bool = False, linear: float | None = None, spread: float = 2.0, w_max: float | None = None) -> PileResult:
    """Loads at the head; a positive moment acts like the horizontal load on a longer lever. ``linear``: ks grows with the depth, ks = linear · z / D [MN/m³ at z = D]; else ks = Es / D of each layer. ``spread``: both ks / spread and
    ks · spread are calculated."""
    if min(dia, length, e_mod) <= 0 or head < 0 or spread < 1:
        raise Refusal(t("Pfahlabmessungen prüfen."))
    if abs(h_g) + abs(h_q) + abs(m_g) + abs(m_q) < 1e-9:
        raise Refusal(t("Horizontallast oder Moment eingeben."))
    if layers[-1].bottom < head + length - 1e-6:
        raise Refusal(t("Die Erkundung reicht nicht bis zum Pfahlfuß."))
    f = FACTORS[situation]
    ei = e_mod * 1000 * math.pi * dia ** 4 / 64
    width = min(dia, 1.0)        # DIN 1054: ks = Es / D with D <= 1 m
    marks = sorted({head, head + length} | {la.bottom for la in layers if head < la.bottom < head + length})
    x = np.unique(np.concatenate([np.linspace(a, b, max(4, round(240 * (b - a) / length)) + 1) for a, b in zip(marks, marks[1:])]))
    if linear is None:
        for a, _, la, _ in cuts(layers, water, head, head + length):
            need(la, "es")

    def ks(z):
        return linear * 1000 * (z - head) / dia if linear is not None else layer_at(layers, z).es * 1000 / width
    lim = {}

    def cap(z):
        key = round(float(z), 6)
        if key not in lim:
            lim[key] = passive(layers, water, z) * dia
        return lim[key]
    h_k, m_k = h_g + h_q, m_g + m_q
    runs = [solve(x, ei, lambda z, s=s: ks(z) * dia * s, forces=[(0, h_k)], moments=[(0, -m_k)], fixed_turn=fixed, cap=cap) for s in (1 / spread, spread)]
    soft, stiff = runs
    tr, notes = Trace(), []
    tr.head(t("System, charakteristisch"))
    tr.add("EI", f"{num(e_mod, 0)} · π · {num(dia)}⁴ / 64", ei / 1000, "MNm²", 1)
    if linear is None:
        for a, b, la, _ in cuts(layers, None, head, head + length) if all(v.gamma is not None for v in layers) else []:
            tr.add(f"k_s, {la.name}", f"Es / D = {num(la.es, 1)} / {num(width)}", la.es / width, "MN/m³", 1)
    else:
        tr.add("k_s(z)", f"{num(linear, 1)} · z / D", linear * length / dia, t("MN/m³ am Fuß"), 1)
    tr.add("H_k; M_k", "G + Q", f"{num(h_k, 1)} kN; {num(m_k, 1)} kNm")
    tr.add(t("Bettung"), t("weich und steif gerechnet"), f"k_s / {num(spread, 1)}; k_s · {num(spread, 1)}")
    values = []
    for name, r in ((t("weiche Bettung"), soft), (t("steife Bettung"), stiff)):
        i = int(np.argmax(np.abs(r.m)))
        tr.head(name)
        tr.add(t("Kopfverschiebung"), "", r.w[0] * 1000, "mm", 1), tr.add(t("Kopfverdrehung"), "", abs(r.turn[0]) * 1000, "‰", 2)
        tr.add("max |M_k|", t("in {y:.2f} m Tiefe", y=float(r.x[i])), abs(float(r.m[i])), "kNm", 1)
    # equilibrium of the ground support above the first zero of the displacement
    limit = np.array([cap(z) for z in x])
    worst = None
    for r in runs:
        sign = np.sign(r.w[0]) or 1
        cross = np.flatnonzero(r.w * sign < 0)
        j = int(cross[0]) if len(cross) else len(x) - 1
        used = float(np.trapezoid(np.abs(r.p[:j + 1]), x[:j + 1]))
        able = float(np.trapezoid(limit[:j + 1], x[:j + 1]))
        share = abs(h_g) + abs(h_q)
        gamma = (f["g"] * abs(h_g) + f["q"] * abs(h_q)) / share if share > 0 else f["q"]
        mu = gamma * used / (able / f["rv"])
        if worst is None or mu > worst[0]:
            worst = (mu, gamma * used, able / f["rv"], float(x[j]))
    mu, b_d, r_d, zero = worst
    tr.head(t("Erdauflager bis zum ersten Nullpunkt der Verschiebung"))
    tr.add("B_h,d", f"γ · ∫ σ_h · D, z ≤ {num(zero)} m", b_d, "kN", 1), tr.add("E_ph,d", f"∫ e_ph · D / {num(f['rv'])}", r_d, "kN", 1)
    checks = [Check(t("Erdauflager"), mu, f"{num(b_d, 0)} ≤ {num(r_d, 0)} kN")]
    if w_max:
        checks.append(Check(t("Kopfverschiebung"), abs(soft.w[0]) * 1000 / w_max, f"{num(abs(soft.w[0]) * 1000, 1)} ≤ {num(w_max, 1)} mm"))
    at_cap = np.abs(soft.p) >= limit * (1 - 1e-6)
    at_cap[0] = False
    capped = float(x[np.flatnonzero(at_cap)].max()) if at_cap.any() else head
    if at_cap.any():
        notes.append(t("Bis {z:.2f} m Tiefe ist die Bodenreaktion auf den Erdwiderstand e_ph begrenzt (weiche Bettung).", z=capped))
    top = max(float(np.abs(r.m).max()) for r in runs)
    gamma = max(f["g"], f["q"]) if h_q or m_q else f["g"]
    values += [(t("Kopfverschiebung"), f"{num(min(abs(r.w[0]) for r in runs) * 1000, 1)} – {num(abs(soft.w[0]) * 1000, 1)} mm"), ("max M_k", f"{num(top, 0)} kNm"), ("max M_d", f"≤ {num(gamma * top, 0)} kNm")]
    notes += [t("Der Bettungsmodul ist keine Bodenkonstante. Deshalb ist mit weicher und steifer Bettung gerechnet; für Biegung zählt das größere Moment."),
              t("Einzelpfahl ohne Gruppenwirkung, ohne Theorie II. Ordnung. Bei wechselnder Last nimmt die Verschiebung zu."),
              t("Bindige Schichten mit φ' und c' (Endzustand). Bei schneller Belastung weicher Böden gesondert mit cu rechnen.")]
    return PileResult(checks, tr, notes, soft, stiff, limit, zero, capped, values)


# ---------------------------------------------------------------- strip on elastic ground

@dataclass
class BeamResult:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    lead: str
    answer: str
    line: Line
    second: Line
    ks: float
    lift: bool
    values: list[tuple[str, str]] = field(default_factory=list)


def modulus(layers: list[Soil], water: float | None, a: float, b: float, d: float, sigma: float) -> tuple[float, float]:
    """ks = σ / s [MN/m³] and s [cm] at the characteristic point down to 20 % of the overburden, for the full base pressure."""
    s, z, dz = 0.0, d, .05
    bottom = layers[-1].bottom
    while z < bottom - 1e-9:
        h = min(dz, bottom - z)
        mid = z + h / 2
        la = layer_at(layers, mid)
        add = sigma * point_stress(a, b, mid - d)
        if add <= .2 * stress(layers, water, mid):
            break
        need(la, "es")
        s += add * h / (la.es * 1000)
        z += h
    if s <= 0:
        raise Refusal(t("Keine Setzung berechnet: Tiefe und Kennwerte prüfen."))
    return sigma / s / 1000, s * 100


def beam(length: float, width: float, height: float, e_mod: float, ks: float, loads: list[tuple[float, float, float]], q: float = 0.0, spread: float = 2.0) -> BeamResult:
    """``loads``: (x, V [kN], M [kNm]); q [kN/m] with the own weight. ``ks`` [MN/m³]."""
    if min(length, width, height, e_mod, ks) <= 0 or spread < 1:
        raise Refusal(t("Abmessungen, E-Modul und Bettungsmodul müssen größer als 0 sein."))
    if any(not 0 <= v[0] <= length for v in loads):
        raise Refusal(t("Eine Last liegt außerhalb des Balkens."))
    if sum(v[1] for v in loads) + q * length <= 0:
        raise Refusal(t("Die Summe der Lasten muss nach unten wirken."))
    ei = e_mod * 1000 * width * height ** 3 / 12
    x = np.unique(np.round(np.concatenate([np.linspace(0, length, 241), [v[0] for v in loads]]), 9))
    at = [(int(np.argmin(abs(x - v[0]))), v) for v in loads]
    runs = [solve(x, ei, lambda _, s=s: ks * 1000 * width * s, (lambda _: q) if q else None, [(i, v[1]) for i, v in at], [(i, v[2]) for i, v in at], no_tension=True)
            for s in (1 / spread, spread)]
    mid = solve(x, ei, lambda _: ks * 1000 * width, (lambda _: q) if q else None, [(i, v[1]) for i, v in at], [(i, v[2]) for i, v in at], no_tension=True)
    for r in (mid, *runs):              # sagging moments positive
        r.m, r.v = -r.m, -r.v
    lam = (ks * 1000 * width / (4 * ei)) ** .25
    tr = Trace()
    tr.head(t("System"))
    tr.add("EI", f"{num(e_mod, 0)} · {num(width)} · {num(height)}³ / 12", ei / 1000, "MNm²", 1), tr.add("k_s", "", ks, "MN/m³", 1)
    tr.add(t("elastische Länge"), "L_e = (4 · EI / (k_s · b))^¼", 1 / lam, "m")
    tr.add("L / L_e", t("unter 1: nahezu starr, über 4: biegeweich"), length * lam)
    tr.add("ΣV", "", sum(v[1] for v in loads) + q * length, "kN", 1)
    for name, r in ((t("Bettungsmodul k_s"), mid), (f"k_s / {num(spread, 1)}", runs[0]), (f"k_s · {num(spread, 1)}", runs[1])):
        tr.head(name)
        tr.add(t("Setzung"), t("kleinste; größte"), f"{num(float(r.w.min()) * 100)}; {num(float(r.w.max()) * 100)}", "cm")
        tr.add(t("Sohlspannung"), t("größte"), float(r.p.max()) / width, "kN/m²", 1)
        tr.add("M_k", t("kleinstes; größtes"), f"{num(float(r.m.min()), 1)}; {num(float(r.m.max()), 1)}", "kNm"), tr.add("max |V_k|", "", float(np.abs(r.v).max()), "kN", 1)
    all_ = [mid, *runs]
    lift = bool((mid.w < 0).any())
    hi, lo = max(float(r.m.max()) for r in all_), min(float(r.m.min()) for r in all_)
    values = [("max M_k", f"{num(hi, 0)} kNm"), ("min M_k", f"{num(lo, 0)} kNm"), (t("Setzung"), f"{num(float(mid.w.min()) * 100, 1)} – {num(float(mid.w.max()) * 100, 1)} cm"),
              (t("größte Sohlspannung"), f"{num(max(float(r.p.max()) for r in all_) / width, 0)} kN/m²"), ("max |V_k|", f"{num(max(float(np.abs(r.v).max()) for r in all_), 0)} kN")]
    notes = [t("Bettungsmodulverfahren: Jede Stelle setzt sich unabhängig von ihren Nachbarn. Bei großen Balken und Platten ist das Steifemodulverfahren genauer."),
             t("Momente als Umhüllende aus k_s / {x} und k_s · {x}, charakteristisch. Grundbruch und Setzung mit dem Modul Flachgründung nachweisen.", x=num(spread, 1))]
    if lift:
        notes.insert(0, t("Ein Teil des Balkens hebt ab. Zug zwischen Sohle und Boden ist ausgeschlossen."))
    return BeamResult([], tr, notes, t("Biegemomente, charakteristisch"), f"M = {num(lo, 0)} … {num(hi, 0)} kNm", mid, max(runs, key=lambda r: float(np.abs(r.m).max())), ks, lift, values)
