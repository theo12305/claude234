"""Bored pile under axial compression from empirical values (EA-Pfähle, bored piles; values as printed in the GGU-AXPILE
manual, table 1). No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass

from geo.calc.trace import FACTORS, Check, Refusal, Soil, Trace
from geo.i18n import num, t

SOURCE = "EA-Pfähle, Erfahrungswerte für Bohrpfähle"
# (qc in MN/m² or cu in kN/m²) -> (lower, upper) in kN/m²
QB_SAND = {.02: {7.5: (550, 800), 15: (1050, 1400), 25: (1750, 2300)},
           .03: {7.5: (700, 1050), 15: (1350, 1800), 25: (2250, 2950)},
           .10: {7.5: (1600, 2300), 15: (3000, 4000), 25: (4000, 5300)}}
QB_CLAY = {.02: {100: (350, 450), 150: (600, 750), 250: (950, 1200)},
           .03: {100: (450, 550), 150: (700, 900), 250: (1200, 1450)},
           .10: {100: (800, 1000), 150: (1200, 1500), 250: (1600, 2000)}}
QS_SAND = {7.5: (55, 80), 15: (105, 140), 25: (130, 170)}
QS_CLAY = {60: (30, 40), 150: (50, 65), 250: (65, 85)}


def table_value(table: dict, x: float | None, share: float = 0.0) -> float:
    """Linear between the rows, 0 below the first row, constant above the last. ``share`` 0 = lower value."""
    xs = sorted(table)
    if x is None or x < xs[0]:
        return 0.0
    x = min(x, xs[-1])

    def at(k):
        lo, hi = table[k]
        return lo + share * (hi - lo)
    for a, b in zip(xs, xs[1:]):
        if x <= b:
            return at(a) + (at(b) - at(a)) * (x - a) / (b - a)
    return at(xs[-1])


@dataclass
class Capacity:
    rs: float                      # kN, shaft
    rb: dict[float, float]         # kN, base at s/D = 0.02, 0.03, 0.10
    ssg: float                     # cm, settlement at which the shaft is fully mobilised
    rows: list[tuple[str, float, float, float, float]]  # layer, top, bottom, qs, kN
    base_layer: str

    @property
    def total(self) -> float:
        return self.rs + self.rb[.10]


def capacity(layers: list[Soil], head: float, length: float, dia: float, share: float = 0.0) -> Capacity:
    """Characteristic resistance of a pile from ``head`` (depth of the pile head) with ``length``."""
    toe = head + length
    if layers[-1].bottom < toe - 1e-6:
        raise Refusal(t("Der Pfahlfuß liegt unter der Endteufe der Erkundung."))
    rs, rows = 0.0, []
    for la in layers:
        a, b = max(la.top, head), min(la.bottom, toe)
        if b - a <= 1e-9:
            continue
        qs = table_value(QS_CLAY, la.cu, share) if la.cohesive else table_value(QS_SAND, la.qc, share)
        force = qs * math.pi * dia * (b - a)
        rs += force
        rows.append((la.name, a, b, qs, force))
    # base: the weakest layer from 1 D above to 4 D below the toe (as far as explored)
    area = math.pi * dia ** 2 / 4
    near = [la for la in layers if la.bottom > toe - dia + 1e-9 and la.top < toe + 4 * dia - 1e-9]
    rb, name = {}, ""
    for s in (.02, .03, .10):
        values = [(table_value(QB_CLAY[s], la.cu, share) if la.cohesive else table_value(QB_SAND[s], la.qc, share), la.name)
                  for la in near]
        q, name = min(values)
        rb[s] = q * area
    return Capacity(rs, rb, min(.5 * rs / 1000 + .5, 3.0), rows, name)


def curve(c: Capacity, dia: float) -> list[tuple[float, float, float, float]]:
    """Resistance-settlement line: (s [cm], R, Rs, Rb [kN]) at its corner points."""
    d = dia * 100
    marks = sorted({0.0, .02 * d, .03 * d, .10 * d, min(c.ssg, .10 * d)})
    base = [(0.0, 0.0), (.02 * d, c.rb[.02]), (.03 * d, c.rb[.03]), (.10 * d, c.rb[.10])]
    out = []
    for s in marks:
        rb = next((r0 + (r1 - r0) * (s - s0) / (s1 - s0) for (s0, r0), (s1, r1) in zip(base, base[1:]) if s <= s1 + 1e-9),
                  c.rb[.10])
        rs = c.rs * min(1.0, s / c.ssg)
        out.append((s, rs + rb, rs, rb))
    return out


def settlement_at(c: Capacity, dia: float, load: float) -> float | None:
    """Settlement [cm] under a characteristic load; None when the pile cannot carry it."""
    pts = curve(c, dia)
    for (s0, r0, *_), (s1, r1, *_) in zip(pts, pts[1:]):
        if load <= r1:
            return s0 + (s1 - s0) * (load - r0) / (r1 - r0) if r1 > r0 else s1
    return None


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    capacity: Capacity
    curve: list[tuple[float, float, float, float]]
    settlement: float | None
    lengths: list[tuple[float, float]]  # (length, design resistance)
    needed: float | None                # shortest sufficient length


def design(layers: list[Soil], head: float, length: float, dia: float, g: float, q: float, situation: str = "BS-P",
           share: float = 0.0, negative: float = 0.0) -> Result:
    """``negative`` = characteristic negative skin friction, a permanent load [kN]."""
    if not .3 <= dia <= 3.0:
        raise Refusal(t("Die Erfahrungswerte gelten für Bohrpfähle mit 0,30 bis 3,00 m Durchmesser."))
    if length <= 0 or head < 0 or min(g, q, negative) < 0:
        raise Refusal(t("Länge und Lasten prüfen: nur Druckpfähle."))
    f = FACTORS[situation]
    c = capacity(layers, head, length, dia, share)
    toe = head + length
    e_d, r_d = f["g"] * (g + negative) + f["q"] * q, c.total / f["pile"]
    notes, tr = [], Trace()
    bearing = next(la for la in reversed(layers) if la.top < toe - 1e-9)
    for la in layers:
        if la.top < toe - 1e-9 and la.bottom > head and (la.cu if la.cohesive else la.qc) is None:
            notes.append(t("Schicht „{name}“: {key} fehlt, keine Mantelreibung angesetzt.", name=la.name,
                           key="cu" if la.cohesive else "qc"))
    if toe - max(bearing.top, head) < 2.5:
        notes.append(t("Einbindung in „{name}“ {l:.2f} m: Die Erfahrungswerte setzen mindestens 2,50 m in tragfähigem Boden voraus.",
                       name=bearing.name, l=toe - max(bearing.top, head)))
    below = max(4 * dia, 1.5)
    if layers[-1].bottom < toe + below:
        notes.append(t("Die Erkundung reicht nur {l:.2f} m unter den Pfahlfuß (nötig: {n:.2f} m).", l=layers[-1].bottom - toe,
                       n=below))
    if c.rb[.10] == 0:
        notes.append(t("Kein Spitzendruck: „{name}“ im Bereich des Pfahlfußes liegt unter dem Tabellenbereich.", name=c.base_layer))
    notes.append(t("Gilt für den Einzelpfahl. Gruppenwirkung und Horizontallasten sind nicht berechnet."))
    tr.head(t("Pfahlmantel, charakteristisch"))
    for name, a, b, qs, force in c.rows:
        tr.add(f"{name} {num(a)}–{num(b)} m", f"{num(qs, 1)} · π · {num(dia)} · {num(b - a)}", force, "kN", 1)
    tr.add("R_s,k", "Σ q_s,k · A_s", c.rs, "kN", 1)
    tr.add("s_sg", f"{num(.5, 1)} · {num(c.rs / 1000, 3)} + {num(.5, 1)} ≤ 3", c.ssg, "cm")
    tr.head(t("Pfahlfuß, charakteristisch"))
    area = math.pi * dia ** 2 / 4
    for s, r in c.rb.items():
        tr.add(f"R_b,k (s/D = {num(s)})", f"{num(r / area, 0)} · {num(area, 3)}", r, "kN", 1)
    tr.head(t("Nachweis"))
    tr.add("R_c,d", f"({num(c.rs, 1)} + {num(c.rb[.10], 1)}) / {num(f['pile'])}", r_d, "kN", 1)
    tr.add("F_c,d", f"{num(f['g'])} · {num(g + negative, 1)} + {num(f['q'])} · {num(q, 1)}", e_d, "kN", 1)
    s_k = settlement_at(c, dia, g + negative + q)
    tr.add(t("Pfahlsetzung unter G + Q"), t("aus der Widerstands-Setzungs-Linie"), s_k if s_k is not None else "–", "cm")
    lengths, needed = [], None
    step = .25
    n = 1
    while head + n * step <= layers[-1].bottom + 1e-9 and n < 400:
        r = capacity(layers, head, n * step, dia, share).total / f["pile"]
        lengths.append((n * step, r))
        n += 1
    for le, r in reversed(lengths):  # from this length on every longer pile is sufficient too
        if r < e_d:
            break
        needed = le
    return Result([Check(t("Pfahltragfähigkeit (axialer Druck)"), e_d / r_d if r_d > 0 else 99.0)], tr, notes, c, curve(c, dia),
                  s_k, lengths, needed)
