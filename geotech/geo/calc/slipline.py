"""Slope stability on straight and composed slip lines after Janbu (simplified), DIN 4084, limit state GEO-3: block sliding along a layer and a
given slip line. Uses the model of slope.py: the slope rises to the right. No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from geo.calc import slope
from geo.calc.slope import Model
from geo.calc.trace import FACTORS, WATER, Check, Refusal, Trace
from geo.i18n import num, t


def utilisation(m: Model, pts, strength, gq: float, n: int = 120) -> float | None:
    """mu = E/R on the polyline ``pts`` [(x, z)] from left (toe) to right. Horizontal balance without the correction f0 (on the safe side)."""
    px, pz = np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float)
    if (np.diff(px) <= 1e-6).any():
        return None
    edges = np.unique(np.concatenate([np.linspace(px[0], px[-1], n + 1), px]))
    ze = np.interp(edges, px, pz)
    mid = (edges[:-1] + edges[1:]) / 2
    zb = np.interp(mid, px, pz)
    width = np.diff(edges)
    tan_a = np.diff(ze) / width
    got = slope._columns(m, edges, np.minimum(zb, np.interp(mid, m.gx, m.gz)), strength)
    if got is None or (zb > np.interp(mid, m.gx, m.gz) + 1e-3).any():
        return None
    weight, phi_t, co, water = got
    fixed, variable = slope._surcharge(m, edges, tan_a > 1e-9, gq)
    u = np.maximum(water - zb, 0.0) * WATER * width
    lake, thrust, _ = slope.lake_forces(m, edges)
    weight = weight + lake
    pull, pressed = float(thrust.sum()), np.zeros(len(mid))
    for i, force, cn, sn in slope.nail_forces(m, edges, ze) if m.bars else ():
        pull += force * cn
        pressed[i] += force * sn
    worst = None
    for extra in ((variable, np.zeros(len(mid))) if variable.any() else (variable,)):
        v = weight + fixed + extra + pressed
        drive = float((v * tan_a).sum()) - pull
        if drive <= 1e-9:
            continue
        mu = 1.0
        for _ in range(200):
            den = 1 + mu * tan_a * phi_t
            if den.min() < .2:
                return None
            new = drive / float(((np.maximum(v - u, 0) * phi_t + co * width) * (1 + tan_a ** 2) / den).sum() or 1e-9)
            if abs(new - mu) < 1e-6 * max(new, 1.0):
                mu = new
                break
            mu = .5 * (mu + new)
        else:
            return None
        worst = mu if worst is None else max(worst, mu)
    return worst


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    line: list[tuple[float, float]]      # in the coordinates of the input
    f_char: float


def _reach(m: Model, x: float, z: float, angle: float, way: int):
    """Where a straight line from (x, z), rising with ``angle`` to the right (way 1) or left (-1), leaves the ground."""
    k = math.tan(math.radians(angle))
    end = float(m.gx[-1] if way > 0 else m.gx[0])
    xs = np.unique(np.concatenate([np.linspace(x, end, 400), m.gx[(m.gx - x) * way > 0], [x]]))
    xs = xs if way > 0 else xs[::-1]
    gap = np.interp(xs, m.gx, m.gz) - (z + k * np.abs(xs - x))
    out = np.flatnonzero(gap <= 0)
    if gap[0] <= 1e-6:
        return x, float(np.interp(x, m.gx, m.gz))
    if not len(out):
        return None
    i = int(out[0])
    share = gap[i - 1] / (gap[i - 1] - gap[i])
    xe = float(xs[i - 1] + share * (xs[i] - xs[i - 1]))
    return xe, float(np.interp(xe, m.gx, m.gz))


def block_line(m: Model, layer: int, x1: float, x2: float, low: float, high: float):
    """Slip line that rises at the toe with ``low``, follows the base of the layer from x1 to x2 and rises to the crest with ``high`` [°]."""
    if x2 - x1 < .2:
        return None
    bx, bz = m.bases[layer]

    def base(x):
        return float(min(np.interp(x, bx, bz) + .01, np.interp(x, m.gx, m.gz)))
    a, b = _reach(m, x1, base(x1), low, -1), _reach(m, x2, base(x2), high, 1)
    if a is None or b is None:
        return None
    inner = [(float(x), base(float(x))) for x in bx if x1 + 1e-6 < x < x2 - 1e-6]
    pts = [a, (x1, base(x1)), *inner, (x2, base(x2)), b]
    out = [pts[0]]
    for p in pts[1:]:
        if p[0] - out[-1][0] > 1e-4:
            out.append(p)
    return out if len(out) > 1 and out[-1][1] > out[0][1] else None


def search(m: Model, layer: int, strength, gq: float):
    """The least favourable block along the base of a layer."""
    from scipy.optimize import minimize
    lo, hi = float(m.gx[0]), float(m.gx[-1])

    def value(v, n=60):
        x1, x2, low, high = v
        if not (lo <= x1 < x2 <= hi and 0 <= low <= 50 and 15 <= high <= 80):
            return 0.0, None
        line = block_line(m, layer, x1, x2, low, high)
        if line is None:
            return 0.0, None
        return utilisation(m, line, strength, gq, n) or 0.0, line
    grid = np.linspace(lo, hi, 22)[1:-1]
    found = []
    for i, x1 in enumerate(grid):
        for x2 in grid[i + 1:]:
            for low in (10.0, 25.0):
                for high in (45.0, 60.0):
                    mu, line = value((x1, x2, low, high))
                    if line and mu > 0:
                        found.append((mu, (x1, x2, low, high)))
    if not found:
        raise Refusal(t("Keine zulässige Gleitfläche gefunden: Gelände, Erkundungstiefe und Mindestdicke prüfen."))
    found.sort(key=lambda v: -v[0])
    starts, best = [], (0.0, None, None)
    for mu, v in found:
        if all(abs(v[0] - w[0]) + abs(v[1] - w[1]) > .12 * (hi - lo) for w in starts):
            starts.append(v)
        if len(starts) == 5:
            break
    d = .04 * (hi - lo)
    for v in starts:
        for _ in range(2):
            simplex = [v, (v[0] + d, v[1], v[2], v[3]), (v[0], v[1] - d, v[2], v[3]), (v[0], v[1], v[2] + 6, v[3]), (v[0], v[1], v[2], v[3] - 6)]
            res = minimize(lambda q: -value(q)[0], v, method="Nelder-Mead", options={"xatol": 1e-2, "fatol": 1e-5, "maxiter": 300, "initial_simplex": simplex})
            v = tuple(res.x)
        mu, line = value(v)
        if line and mu > best[0]:
            best = (mu, line, v)
    return best[1]


def design(m: Model, situation: str = "BS-P", undrained: bool = False, layer: int | None = None, line=None) -> Result:
    """Block sliding along the base of ``layer``, or the given ``line`` in the coordinates of the input."""
    f = FACTORS[situation]
    strength, plain = slope._strength(m, undrained, f["m"]), slope._strength(m, undrained, 1.0)
    sign = -1 if m.flip else 1
    notes = []
    if line is not None:
        pts = sorted((sign * x, z) for x, z in line)
        if len(pts) < 2 or any(b[0] - a[0] < 1e-6 for a, b in zip(pts, pts[1:])):
            raise Refusal(t("Die Gleitlinie braucht mindestens zwei Punkte mit verschiedenen x-Werten."))
        if pts[0][0] < m.gx[0] - 1e-6 or pts[-1][0] > m.gx[-1] + 1e-6:
            raise Refusal(t("Die Gleitlinie liegt außerhalb des Geländes."))
        for i in (0, -1):           # the ends lie on the surface
            z = float(np.interp(pts[i][0], m.gx, m.gz))
            if abs(z - pts[i][1]) > .3:
                raise Refusal(t("Die Gleitlinie muss an der Geländeoberfläche beginnen und enden: bei x = {x:.2f} m liegt das Gelände auf {z:.2f} m.", x=sign * pts[i][0], z=z))
            pts[i] = (pts[i][0], z)
        mu, f_char = utilisation(m, pts, strength, f["q3"], 400), utilisation(m, pts, plain, 1.0, 400)
        title = t("Vorgegebene Gleitlinie nach Janbu, GEO-3")
    else:
        pts = search(m, layer, strength, f["q3"])
        mu = utilisation(m, pts, strength, f["q3"], 400)
        f_char = utilisation(m, search(m, layer, plain, 1.0), plain, 1.0, 400)
        title = t("Blockgleiten nach Janbu, GEO-3")
        notes.append(t("Untersucht sind Gleitlinien aus drei geraden Stücken: Austritt am Fuß, Unterkante der gewählten Schicht, Anstieg zur Schulter."))
        if pts[-1][0] > m.gx[-1] - .02 * (m.gx[-1] - m.gx[0]) or pts[0][0] < m.gx[0] + .02 * (m.gx[-1] - m.gx[0]):
            notes.append(t("Die maßgebende Gleitfläche liegt am Rand des Modells: Geländelinie verlängern."))
    if mu is None or f_char is None:
        raise Refusal(t("Diese Gleitlinie ist nicht berechenbar: Sie verläuft über Gelände, unter der Erkundung, zu steil oder hat keine treibende Kraft."))
    tr = Trace()
    tr.head(title)
    for la, _ in m.layers:
        und = undrained and la.cohesive
        phi_d = 0.0 if und else math.degrees(math.atan(math.tan(math.radians(la.phi)) / f["m"]))
        k = la.cu if und else la.c
        tr.add(la.name, f"φ_k = {num(0.0 if und else la.phi, 1)}°, {'cu' if und else chr(99) + chr(39)}_k = {num(k, 1)} kN/m²; γ_φ = γ_c = {num(f['m'])}", f"φ_d = {num(phi_d, 2)}°, c_d = {num(k / f['m'], 2)} kN/m²")
    shown = sorted((sign * x, z) for x, z in pts)
    tr.add(t("Gleitlinie (x; z)"), "", "  ".join(f"({num(x)}; {num(z)})" for x, z in shown))
    if m.lake is not None:
        lake, thrust, _ = slope.lake_forces(m, np.linspace(pts[0][0], pts[-1][0], 401))
        tr.add(t("Freies Wasser"), t("Gewicht W auf dem Gelände, in G enthalten"), float(lake.sum()), "kN/m", 1)
        tr.add("H_W", t("waagerechter Wasserdruck gegen die Böschung"), float(thrust.sum()), "kN/m", 1)
    tr.add("μ", ("[Σ (G + P) · tan ϑ − H_W] / Σ" if m.lake is not None else "Σ (G + P) · tan ϑ / Σ") + " [((G + P − u·b) · tan φ_d + c_d·b) / (cos² ϑ · (1 + μ · tan ϑ · tan φ_d))]", mu, "", 3)
    tr.add(t("zum Vergleich: globale Sicherheit"), t("ohne Teilsicherheitsbeiwerte, eigene Gleitlinie") if line is None else t("ohne Teilsicherheitsbeiwerte"), 1 / f_char, "", 2)
    notes.append(t("Vereinfachtes Verfahren nach Janbu ohne Korrekturbeiwert f0: in der Regel auf der sicheren Seite, meist 5 bis 10 % ungünstiger als genauere Verfahren."))
    if m.water:
        notes.append(t("Porenwasserdruck hydrostatisch unter dem Grundwasserspiegel."))
    if m.lake is not None:
        notes.insert(0, slope.lake_note())
    kind = t("Anfangszustand (cu)") if undrained else t("Endzustand (φ', c')")
    return Result([Check(t("Geländebruch"), mu, kind)], tr, notes, shown, 1 / f_char)
