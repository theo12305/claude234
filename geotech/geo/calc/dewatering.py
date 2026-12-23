"""Lowering the groundwater for an excavation: inflow to an equivalent well (Dupuit/Thiem, reach after Sichardt), a group of wells by
superposition (Forchheimer), what a well can take in (Sichardt), and the settlement from the lowering. No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from geo.calc.trace import WATER, Check, Refusal, Soil, Trace, stress
from geo.i18n import num, t


@dataclass
class Aquifer:
    kf: float                 # m/s
    level: float              # static level, m below ground (confined: pressure level)
    base: float               # underside, m below ground
    roof: float | None = None  # upper side of a confined aquifer, None = free groundwater

    @property
    def height(self) -> float:
        """Water height above the base [m]."""
        return self.base - self.level

    @property
    def thickness(self) -> float:
        return self.base - self.roof if self.roof is not None else self.height


def potential(a: Aquifer, s: float) -> float:
    """What drives the flow at a drawdown s: k (H² − h²) for free, 2 k M s for confined water; both times pi."""
    if a.roof is None:
        return math.pi * a.kf * (a.height ** 2 - (a.height - s) ** 2)
    return 2 * math.pi * a.kf * a.thickness * s


def drawdown(a: Aquifer, q_ln: np.ndarray) -> np.ndarray:
    """Drawdown from the sum of q · ln(R/x) of all wells; NaN where the free aquifer would run dry."""
    if a.roof is None:
        rest = a.height ** 2 - q_ln / (math.pi * a.kf)
        with np.errstate(invalid="ignore"):
            return a.height - np.sqrt(np.where(rest >= 0, rest, np.nan))
    return q_ln / (2 * math.pi * a.kf * a.thickness)


def reach(s: float, kf: float) -> float:
    """Sichardt: R = 3000 s sqrt(k) [m]."""
    return 3000 * s * math.sqrt(kf)


def radius(a: float, b: float) -> float:
    """Radius of the equivalent well: same area; for long excavations (a/b > 7) a third of the length."""
    a, b = max(a, b), min(a, b)
    return a / 3 if a / b > 7 else math.sqrt(a * b / math.pi)


def denominator(r: float, are: float) -> tuple[float, str]:
    """ln(R/A_RE), below 1 the replacement of Weyrauch."""
    ln = math.log(r / are)
    return (ln, "ln (R / A_RE)") if ln >= 1 else (1 / (2 * are / r + .25), "1 / (2 · A_RE / R + 0,25)")


def well_positions(a: float, b: float, n: int, offset: float) -> list[tuple[float, float]]:
    """n wells evenly along a rectangle around the excavation (a in x, b in y), starting in a corner."""
    w, h = a + 2 * offset, b + 2 * offset
    out = []
    for i in range(n):
        s = i * 2 * (w + h) / n
        for length, x, y, dx, dy in ((w, -w / 2, -h / 2, 1, 0), (h, w / 2, -h / 2, 0, 1), (w, w / 2, h / 2, -1, 0), (h, -w / 2, h / 2, 0, -1)):
            if s <= length:
                out.append((x + dx * s, y + dy * s))
                break
            s -= length
    return out


def _sum_ln(x, y, wells, r: float, rw: float):
    """Sum of ln(R/distance) over the wells, not negative beyond the reach, not closer than the well radius."""
    out = np.zeros(np.broadcast(x, y).shape)
    for a, b in wells:
        out = out + np.maximum(np.log(r / np.maximum(np.hypot(x - a, y - b), rw)), 0)
    return out


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    q: float                 # l/s, equivalent well
    q_max: float             # l/s with allowances
    q_wells: float           # l/s, sum of the wells
    span: tuple[float, float]  # l/s for a third and three times kf
    reach: float
    wells: list[tuple[float, float]]
    needed: int | None       # smallest number of wells that can take in the water
    grid: tuple = ()
    settlement: list[tuple[float, float, float]] = field(default_factory=list)  # distance from the edge, drawdown, settlement cm


def _group(a: Aquifer, length: float, width: float, target: float, r: float, wells, rw: float) -> tuple[float, float, float] | None:
    """Equal discharge per well [m³/s] so that the target is met everywhere in the excavation, drawdown at the wells and least
    favourable point; None when the aquifer runs dry first."""
    gx, gy = np.meshgrid(np.linspace(-length / 2, length / 2, 25), np.linspace(-width / 2, width / 2, 25))
    least = float(_sum_ln(gx, gy, wells, r, rw).min())
    if least <= 0:
        return None
    q = potential(a, target) / least
    at = np.array(wells)
    s_w = drawdown(a, q * _sum_ln(at[:, 0], at[:, 1], wells, r, rw))
    return (q, float(np.nanmax(s_w)), least) if not np.isnan(s_w).any() else None


def _wetted(a: Aquifer, s_w: float) -> float:
    return min(a.height - s_w, a.thickness)


def design(a: Aquifer, length: float, width: float, target_level: float, n: int, rw: float = .15, offset: float = 1.0, funnel: float = 10.0,
           partial: float = 20.0, layers: list[Soil] | None = None, distances: tuple[float, ...] = (0, 2, 5, 10, 15, 20, 30, 40, 50)) -> Result:
    """``target_level``: lowered level in m below ground; ``funnel``/``partial``: allowances in % for the time until the funnel has formed
    and for wells that do not reach the base."""
    if a.kf <= 0 or min(length, width, rw) <= 0 or n < 1:
        raise Refusal(t("Durchlässigkeit, Abmessungen und Brunnen prüfen."))
    if a.height <= 0:
        raise Refusal(t("Das Grundwasser steht nicht über der Unterkante des Grundwasserleiters."))
    s = target_level - a.level
    if s <= 0:
        raise Refusal(t("Das Absenkziel liegt nicht unter dem Grundwasserstand: keine Wasserhaltung nötig."))
    if a.roof is not None and target_level > a.roof + 1e-9:
        raise Refusal(t("Das Absenkziel liegt unter der Oberkante des gespannten Grundwasserleiters. Dieser Übergang ist nicht enthalten: als freies Grundwasser rechnen."))
    if s >= a.height * .95:
        raise Refusal(t("Das Absenkziel liegt an der Unterkante des Grundwasserleiters. Brunnen reichen dafür nicht aus: Wand bis in die dichte Schicht oder Restwasser in der Grube fassen."))
    r, are, tr, notes = reach(s, a.kf), radius(length, width), Trace(), []
    tr.head(t("Zufluss zu einem Ersatzbrunnen"))
    tr.add("s", f"{num(target_level)} − {num(a.level)}", s, "m"), tr.add("H" if a.roof is None else "M", t("wassererfüllte Höhe") if a.roof is None else t("Mächtigkeit"), a.thickness, "m")
    tr.add("R", f"3000 · {num(s)} · √{a.kf:.1e}", r, "m", 1)
    tr.add("A_RE", "√(a · b / π)" if max(length, width) / min(length, width) <= 7 else "a / 3", are, "m")
    den, name = denominator(r, are)
    tr.add(t("Nenner"), name, den, "", 3)
    q = potential(a, s) / den * 1000
    tr.add("Q", "π · k · (H² − h²) / " + t("Nenner") if a.roof is None else "2 · π · k · M · s / " + t("Nenner"), q, "l/s")
    q_max = q * (1 + funnel / 100) * (1 + partial / 100)
    tr.add("Q_max", f"{num(q, 2)} · {num(1 + funnel / 100)} · {num(1 + partial / 100)}", q_max, "l/s")

    def inflow(kf):
        b = Aquifer(kf, a.level, a.base, a.roof)
        return potential(b, s) / denominator(reach(s, kf), are)[0] * 1000
    span = inflow(a.kf / 3), inflow(a.kf * 3)
    tr.add(t("Spanne"), "k / 3 … 3 · k", f"{num(span[0], 1)} … {num(span[1], 1)} l/s")

    wells = well_positions(length, width, n, offset)
    far = max(r, 1.5 * max(math.hypot(*w) for w in wells) + max(length, width) / 2)  # the reach must enclose the group
    if far > r:
        notes.append(t("Die Reichweite nach Sichardt ist kleiner als die Baugrube: Für die Brunnengruppe wurden {r:.0f} m angesetzt.", r=far))
    got = _group(a, length, width, s, far, wells, rw)
    tr.head(t("Brunnengruppe"))
    checks: list[Check] = []

    def capacity(s_w):
        return 2 * math.pi * rw * _wetted(a, s_w) * math.sqrt(a.kf) / 15
    grid = ()
    curve = []
    q_wells = 0.0
    if got is None:
        checks.append(Check(t("Fassungsvermögen der Brunnen"), 99.0, t("Der Grundwasserleiter fällt am Brunnen trocken: mehr Brunnen anordnen.")))
    else:
        qi, s_w, _ = got
        q_wells = qi * n * 1000
        cap = capacity(s_w)
        tr.add("q", t("gleich für alle Brunnen, Absenkziel an der ungünstigsten Stelle der Baugrube"), qi * 1000, "l/s"), tr.add("Σ q", f"{n} · {num(qi * 1000)}", q_wells, "l/s")
        tr.add("s_w", t("Absenkung am Brunnen"), s_w, "m"), tr.add(t("Fassungsvermögen"), f"2 · π · {num(rw)} · {num(_wetted(a, s_w))} · √k / 15", cap * 1000, "l/s")
        extra = (1 + funnel / 100) * (1 + partial / 100)
        checks.append(Check(t("Fassungsvermögen der Brunnen"), qi * extra / cap if cap > 0 else 99.0, f"{num(qi * extra * 1000)} ≤ {num(cap * 1000)} l/s"))
        half = max(length, width) / 2 + max(10.0, min(far * .6, 2 * max(length, width)))
        xs, ys = np.linspace(-half, half, 141), np.linspace(-half, half, 141)
        grid = (xs, ys, drawdown(a, qi * _sum_ln(*np.meshgrid(xs, ys), wells, far, rw)))
        if layers:
            for dist in distances:
                sd = float(drawdown(a, qi * _sum_ln(np.array([length / 2 + offset + dist]), np.array([0.0]), wells, far, rw))[0])
                curve.append((dist, sd, settlement(layers, a.level, sd)))
    needed = None
    for m in range(1, 81):
        g = _group(a, length, width, s, far, well_positions(length, width, m, offset), rw)
        if g and g[0] * (1 + funnel / 100) * (1 + partial / 100) <= capacity(g[1]):
            needed = m
            break
    if curve and curve[0][2] is None:
        notes.append(t("Setzung nicht berechnet: Für mindestens eine Schicht fehlt Es."))
        curve = [(x, sd, None) for x, sd, _ in curve]
    notes += [t("Stationärer Zustand, waagerechter Grundwasserleiter, vollkommene Brunnen. Die Formel von Sichardt für die Reichweite ist eine Erfahrungsformel."),
              t("Der kf-Wert entscheidet: Vor der Ausschreibung durch einen Pumpversuch bestimmen."),
              t("Nach der Absenkung Auftrieb der Baugrubensohle prüfen, wenn darunter eine dichte Schicht über Grundwasser liegt. Entnahme und Einleitung brauchen eine wasserrechtliche Erlaubnis.")]
    return Result(checks, tr, notes, q, q_max, q_wells, span, r, wells, needed, grid, curve)


def settlement(layers: list[Soil], level: float, s: float) -> float | None:
    """Settlement [cm] of the whole explored depth when the level drops by s: the effective stress grows, sum of d(sigma) · dz / Es."""
    if not s > 0:
        return 0.0
    if any(la.es is None for la in layers if la.bottom > level):
        return None
    total, end = 0.0, layers[-1].bottom
    steps = max(20, int((end - level) / .1))
    dz = (end - level) / steps
    for i in range(steps):
        z = level + (i + .5) * dz
        la = next(v for v in layers if v.bottom > z - 1e-9)
        extra = min(stress(layers, level + s, z) - stress(layers, level, z), (z - level) * WATER)
        total += max(extra, 0.0) * dz / (la.es * 1000)
    return total * 100
