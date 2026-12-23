"""Filter rules between two soils: Terzaghi and the American criteria (NRCS, National Engineering Handbook 633, chapter 26), and internal
stability after Kenney and Lau. Gradings as in lab.py: [(d in mm, percent passing)]. No Streamlit."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from geo.calc.trace import Check, Refusal, Trace
from geo.i18n import num, t
from geo.lab import check_curve, diameter, passing


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    band: tuple[float, float]       # smallest and largest D15 of the filter after NRCS [mm]


def regrade(curve) -> list[tuple[float, float]]:
    """Only the grains below 4.75 mm, brought back to 100 %."""
    top = passing(curve, 4.75)
    if top <= 0:
        raise Refusal(t("Der Basisboden hat keine Körner unter 4,75 mm."))
    pts = [(d, p / top * 100) for d, p in sorted(curve) if d < 4.75]
    return pts + [(4.75, 100.0)]


def limits(base) -> tuple[int, float, float, float]:
    """NRCS: category, passing 0.075 mm [%], largest and smallest D15 of the filter [mm]."""
    gravel = passing(base, 4.75) < 99.99
    fine = regrade(base) if gravel else sorted(base)
    a = passing(fine, .075)
    d85 = diameter(fine, 85)
    d85 = fine[-1][0] if d85 is None else d85
    if a > 85:
        kind, top = 1, max(9 * d85, .2)
    elif a >= 40:
        kind, top = 2, .7
    elif a >= 15:
        kind, top = 3, (40 - a) / 25 * (max(4 * d85, .7) - .7) + .7
    else:
        kind, top = 4, 4 * d85
    d15 = diameter(base, 15)
    return kind, a, top, max(4 * d15 if d15 else 0.0, .1)


def kenney_lau(curve) -> tuple[float, float] | None:
    """Smallest H/F and its grain size: H = share between d and 4 d, F = share finer than d. Looked at up to F = 20 %, for narrowly graded soil
    (U <= 3) up to 30 %."""
    d60, d10 = diameter(curve, 60), diameter(curve, 10)
    top = 30 if d60 and d10 and d60 / d10 <= 3 else 20
    a, b = min(d for d, _ in curve), max(d for d, _ in curve)
    best = None
    for d in np.geomspace(a, b, 400):
        f = passing(curve, d)
        if not .5 <= f <= top:
            continue
        h = passing(curve, 4 * d) - f
        if best is None or h / f < best[0]:
            best = (h / f, float(d))
    return best


def design(base, filt, names: tuple[str, str] = ("", "")) -> Result:
    for c, name in ((base, names[0]), (filt, names[1])):
        problem = check_curve([tuple(v) for v in c])
        if problem:
            raise Refusal(f"{name}: {problem}")
    tr, notes, checks = Trace(), [], []
    d15, d85, big = diameter(base, 15), diameter(base, 85), diameter(filt, 15)
    if big is None:
        raise Refusal(t("Filter: Die Kornverteilung muss bis unter 15 % Durchgang reichen."))
    tr.head(t("Kennkörnungen"))
    tr.add("d15; d85", t("Basisboden"), "; ".join(num(v, 3) if v else "–" for v in (d15, d85)), "mm"), tr.add("D15", t("Filter"), big, "mm", 3)
    tr.head("Terzaghi")
    if d85:
        tr.add("D15 / d85", t("höchstens 4: Der Filter hält den Basisboden zurück"), big / d85)
        checks.append(Check(t("Terzaghi: Erosionssicherheit"), big / d85 / 4, f"D15/d85 = {num(big / d85)} ≤ 4"))
    if d15:
        tr.add("D15 / d15", t("mindestens 4: Der Filter ist durchlässiger"), big / d15)
        checks.append(Check(t("Terzaghi: Durchlässigkeit"), 4 * d15 / big, f"D15/d15 = {num(big / d15)} ≥ 4"))
    else:
        notes.append(t("d15 des Basisbodens liegt unter der kleinsten gemessenen Körnung: Die Durchlässigkeit ist nach Terzaghi nicht prüfbar."))
    ub = [diameter(c, 60) / diameter(c, 10) if diameter(c, 10) and diameter(c, 60) else None for c in (base, filt)]
    if any(u is None or u > 2 for u in ub):
        notes.append(t("Die Regel von Terzaghi ist für gleichkörnige Böden (U bis etwa 2) aufgestellt. Hier zählt der zweite Nachweis mehr."))
    kind, a, top, low = limits(base)
    names4 = {1: t("Feinkorn über 85 %"), 2: t("Feinkorn 40 bis 85 %"), 3: t("Feinkorn 15 bis 39 %"), 4: t("Feinkorn unter 15 %")}
    tr.head("NRCS, NEH 633, Kap. 26")
    tr.add(t("Gruppe {n}", n=kind), names4[kind], f"{num(a, 1)} % < 0,075 mm" if num(.5, 1) == "0,5" else f"{num(a, 1)} % < 0.075 mm")
    tr.add("max D15", {1: "9 · d85 ≥ 0,2 mm", 2: "0,7 mm", 3: "(40 − A) / 25 · (4 · d85 − 0,7) + 0,7", 4: "4 · d85"}[kind], top, "mm", 3)
    tr.add("min D15", "4 · d15 ≥ 0,1 mm", low, "mm", 3)
    checks += [Check(t("NRCS: Erosionssicherheit"), big / top, f"D15 = {num(big, 3)} ≤ {num(top, 3)} mm"), Check(t("NRCS: Durchlässigkeit"), low / big, f"D15 = {num(big, 3)} ≥ {num(low, 3)} mm")]
    fines = passing(filt, .075)
    checks.append(Check(t("NRCS: Feinkorn im Filter"), fines / 5, f"{num(fines, 1)} ≤ 5 %"))
    tr.head(t("Innere Stabilität nach Kenney und Lau"))
    for c, name in ((base, t("Basisboden")), (filt, t("Filter"))):
        got = kenney_lau(c)
        if got is None:
            continue
        ratio, d = got
        tr.add(name, t("kleinstes H/F bei d = {d}", d=f"{num(d, 3)} mm"), ratio)
        if c is filt:
            checks.append(Check(t("Suffosion: {name}", name=name), 1 / ratio if ratio > 0 else 99.0, f"H/F = {num(ratio)} ≥ 1"))
        elif ratio < 1:     # a property of the ground, not of the filter
            notes.insert(0, t("Der Basisboden ist nach Kenney und Lau nicht suffosionssicher (H/F = {ratio}): Sein Feinkorn kann im Korngerüst wandern.", ratio=num(ratio)))
    notes += [t("Die Nachweise gelten für den Kornaufbau. Bei Tonböden mit Rissen, Wechselströmung oder dispersivem Ton sind Filterversuche nötig."),
              t("Geotextile Filter werden nach anderen Regeln bemessen und sind hier nicht enthalten.")]
    return Result(checks, tr, notes, (low, top))
