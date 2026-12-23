"""Settlement of several footings: mutual influence, tilt, angular distortion, settlement contours. No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from geo.calc.trace import Check, Refusal, Soil, Trace, layer_at, need, stress
from geo.i18n import num, t


@dataclass
class Footing:
    name: str
    x: float
    y: float
    b: float      # side in x [m]
    a: float      # side in y [m]
    d: float      # depth of the base [m]
    v: float      # load at the base, characteristic [kN]


def corner(a, b, z):
    """Stress factor below the corner of a loaded rectangle; sides may be negative (superposition)."""
    sign = np.sign(a) * np.sign(b)
    a, b = np.abs(a), np.abs(b)
    r = np.sqrt(a * a + b * b + z * z)
    return sign * (np.arctan2(a * b, z * r) + a * b * z / r * (1 / (a * a + z * z) + 1 / (b * b + z * z))) / (2 * math.pi)


def factor(f: Footing, x, y, z):
    """Vertical stress factor of the footing at the point x, y and the depth z below its base."""
    x1, x2, y1, y2 = f.x - f.b / 2 - x, f.x + f.b / 2 - x, f.y - f.a / 2 - y, f.y + f.a / 2 - y
    return corner(x2, y2, z) - corner(x1, y2, z) - corner(x2, y1, z) + corner(x1, y1, z)


@dataclass
class Row:
    footing: Footing
    net: float                   # kN/m²
    own: float                   # cm
    others: float
    limit: float                 # m below ground
    complete: bool
    tilt: tuple[float, float]    # settlement difference per length, in x and y (positive: more on the + side)

    @property
    def total(self) -> float:
        return self.own + self.others


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    rows: list[Row]
    pairs: list[tuple[str, str, float, float]] = field(default_factory=list)     # names, distance, angular distortion
    grid: tuple | None = None    # x, y, settlement [cm]


def _slices(layers: list[Soil], water: float | None, start: float, dz: float = .1):
    """Mid depth, thickness and Es [kN/m²] of thin slices from ``start`` to the end of the exploration."""
    marks = sorted({start, layers[-1].bottom} | {la.bottom for la in layers if la.bottom > start} | ({water} if water is not None and start < water < layers[-1].bottom else set()))
    mids, thick, es, over = [], [], [], []
    for z0, z1 in zip(marks, marks[1:]):
        if z1 - z0 < 1e-6:
            continue
        n = max(1, math.ceil((z1 - z0) / dz))
        la = layer_at(layers, (z0 + z1) / 2)
        top, end = stress(layers, water, z0), stress(layers, water, z1)
        for i in range(n):
            u = (i + .5) / n
            mids.append(z0 + (z1 - z0) * u), thick.append((z1 - z0) / n), over.append(top + (end - top) * u), es.append(la)
    return np.array(mids), np.array(thick), np.array(over), es


def _modulus(las, keep) -> np.ndarray:
    """Es of the slices that count; a layer without Es is refused only when it takes part."""
    out = []
    for la, k in zip(las, keep):
        if k:
            need(la, "es")
            if la.es <= 0:
                raise Refusal(t("Schicht „{name}“: Es muss größer als 0 sein.", name=la.name))
        out.append(la.es * 1000 if k else 1.0)
    return np.array(out)


def _overlap(p: Footing, q: Footing) -> bool:
    return abs(p.x - q.x) < (p.b + q.b) / 2 - 1e-6 and abs(p.y - q.y) < (p.a + q.a) / 2 - 1e-6


def design(layers: list[Soil], water: float | None, footings: list[Footing], s_max: float = 2.5, distortion: float = 500.0, grid: bool = True) -> Result:
    """``s_max`` [cm] and ``distortion`` (1 : value) are the permissible values of the structure."""
    if len(footings) < 1:
        raise Refusal(t("Mindestens ein Fundament eingeben."))
    if s_max <= 0 or distortion <= 0:
        raise Refusal(t("Zulässige Werte prüfen."))
    for f in footings:
        if min(f.a, f.b, f.d) <= 0:
            raise Refusal(t("Fundament {name}: Seiten und Tiefe müssen größer als 0 sein.", name=f.name))
        if f.d >= layers[-1].bottom - .1:
            raise Refusal(t("Fundament {name}: Die Erkundung reicht nicht unter die Sohle.", name=f.name))
    for i, p in enumerate(footings):
        for q in footings[i + 1:]:
            if _overlap(p, q):
                raise Refusal(t("Die Fundamente {a} und {b} überschneiden sich.", a=p.name, b=q.name))
    tr, notes, rows = Trace(), [], []
    net = [max(0.0, f.v / (f.a * f.b) - stress(layers, water, f.d)) for f in footings]
    for f, p in zip(footings, net):
        z, h, over, las = _slices(layers, water, f.d)
        # four characteristic points: 0.74 of the half sides from the centre
        pts = [(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]
        own = p * factor(f, f.x + .37 * f.b, f.y + .37 * f.a, z - f.d)
        parts = []
        for sx, sy in pts:
            add = np.zeros(len(z))
            for g, pg in zip(footings, net):
                if g is not f and pg:
                    below = z > g.d + 1e-9
                    add[below] += pg * factor(g, f.x + sx * .37 * f.b, f.y + sy * .37 * f.a, z[below] - g.d)
            parts.append(add)
        other = np.mean(parts, axis=0)
        small = own + other <= .2 * over
        end = int(np.argmax(small)) if small.any() else len(z)
        keep = np.arange(len(z)) < end
        es = _modulus(las, keep)
        cm = h / es * 100 * keep
        each = [float(add @ cm) for add in parts]
        tilt = ((each[2] + each[3] - each[0] - each[1]) / 2 / (.74 * f.b) / 100, (each[1] + each[3] - each[0] - each[2]) / 2 / (.74 * f.a) / 100)
        rows.append(Row(f, p, float(own @ cm), float(other @ cm), float(z[end - 1] + h[end - 1] / 2) if end else f.d, bool(small.any()), tilt))
        tr.head(f"{f.name}: {num(f.b)} × {num(f.a)} m")
        tr.add("Δσ", f"{num(f.v, 0)} / ({num(f.a)} · {num(f.b)}) − {num(stress(layers, water, f.d), 1)}", p, "kN/m²", 1)
        tr.add(t("Grenztiefe"), "Δσz = 0,2 · σz", rows[-1].limit, t("m u. GOK")), tr.add(t("Setzung aus eigener Last"), t("kennzeichnender Punkt"), rows[-1].own, "cm")
        tr.add(t("Setzung aus Nachbarn"), t("Mittel der vier kennzeichnenden Punkte"), rows[-1].others, "cm")
        tr.add(t("Schiefstellung durch Nachbarn"), "Δs / (0,74 · b); Δs / (0,74 · a)", "; ".join("0" if abs(v) < 1e-6 else f"1/{num(1 / abs(v), 0)}" for v in tilt))
        if not p:
            notes.append(t("{name}: Die Last ist kleiner als das Gewicht des Aushubs, keine Setzung aus eigener Last.", name=f.name))
    worst = max(rows, key=lambda r: r.total)
    checks = [Check(t("Setzung"), worst.total / s_max, f"{worst.footing.name}: {num(worst.total)} ≤ {num(s_max)} cm")]
    pairs = []
    for i, p in enumerate(rows):
        for q in rows[i + 1:]:
            dist = math.hypot(p.footing.x - q.footing.x, p.footing.y - q.footing.y)
            pairs.append((p.footing.name, q.footing.name, dist, abs(p.total - q.total) / 100 / dist))
    if pairs:
        a, b, dist, w = max(pairs, key=lambda v: v[3])
        shown = f"1/{num(1 / w, 0)}" if w > 1e-7 else "0"
        checks.append(Check(t("Winkelverdrehung"), w * distortion, f"{a} – {b}: {shown} ≤ 1/{num(distortion, 0)}"))
        tr.head(t("Winkelverdrehung"))
        for a, b, dist, w in sorted(pairs, key=lambda v: -v[3])[:6]:
            tr.add(f"{a} – {b}", f"Δs / {num(dist)} m", f"1/{num(1 / w, 0)}" if w > 1e-7 else "0")
    if any(not r.complete for r in rows):
        notes.append(t("Die Erkundung endet über der Grenztiefe: Die Setzung darunter fehlt."))
    notes += [t("Setzungen einzelner starrer Fundamente am kennzeichnenden Punkt, ohne Steifigkeit des Bauwerks. Isolinien: schlaffe Lasten bis zur größten Grenztiefe."),
              t("Der Baugrund ist für alle Fundamente gleich angenommen, wie an der gewählten Stelle.")]
    out = Result(checks, tr, notes, rows, pairs)
    if grid:
        out.grid = contours(layers, water, footings, net, max(r.limit for r in rows))
    return out


def contours(layers, water, footings, net, limit: float, n: int = 90):
    """Settlement of the ground at the base level under flexible loads."""
    x0, x1 = min(f.x - f.b / 2 for f in footings), max(f.x + f.b / 2 for f in footings)
    y0, y1 = min(f.y - f.a / 2 for f in footings), max(f.y + f.a / 2 for f in footings)
    edge = max(1.5, .25 * max(x1 - x0, y1 - y0))
    w, h = x1 - x0 + 2 * edge, y1 - y0 + 2 * edge
    step = max(w, h) / n
    xs, ys = np.linspace(x0 - edge, x1 + edge, max(12, round(w / step)) + 1), np.linspace(y0 - edge, y1 + edge, max(12, round(h / step)) + 1)
    gx, gy = np.meshgrid(xs, ys)
    total = np.zeros(gx.shape)
    for f, p in zip(footings, net):
        if not p or limit <= f.d:
            continue
        z, thick, _, las = _slices(layers, water, f.d, max(.1, (limit - f.d) / 50))
        keep = z < limit
        es = _modulus(las, keep)
        for zi, hi, ei, k in zip(z, thick, es, keep):
            if k:
                total += p * factor(f, gx, gy, zi - f.d) * hi / ei * 100
    return xs, ys, total
