"""Further laboratory trials: triaxial (drained, undrained with pore pressure, unconsolidated) and permeability with constant and falling head.
No Streamlit."""
from __future__ import annotations

import math

import numpy as np

from geo.calc.trace import Refusal, Trace
from geo.evaluation import Evaluation, Spec, full_rows
from geo.i18n import num, t

KINDS = {
    "triaxial": ("Triaxialversuch CU, CD", "DIN EN ISO 17892-9"),
    "uu": ("Triaxialversuch UU", "DIN EN ISO 17892-8"),
    "kconst": ("Durchlässigkeit, konstante Druckhöhe", "DIN EN ISO 17892-11"),
    "kfall": ("Durchlässigkeit, fallende Druckhöhe", "DIN EN ISO 17892-11"),
}


def triaxial(rows: list[list[float | None]]) -> Evaluation:
    """Rows at failure: cell pressure, deviator stress, pore pressure [kN/m²] (missing = 0, drained trial). Regression in the s'-t plane:
    t = a + s' tan(alpha), sin phi = tan(alpha), c = a / cos phi."""
    pts = [(r[0], r[1], r[2] if len(r) > 2 and r[2] is not None else 0.0) for r in rows if len(r) > 1 and None not in (r[0], r[1])]
    if not pts:
        raise Refusal(t("Mindestens {n} vollständige Zeilen eingeben.", n=1))
    if any(a <= 0 or q <= 0 or u >= a for a, q, u in pts):
        raise Refusal(t("Zelldruck, Spannungsdifferenz und Porenwasserdruck prüfen."))
    circles = [(a - u, a - u + q) for a, q, u in pts]           # effective principal stresses
    s = np.array([(x + y) / 2 for x, y in circles])
    r = np.array([(y - x) / 2 for x, y in circles])
    tr, notes = Trace(), []
    tr.head(t("Wirksame Hauptspannungen beim Bruch"))
    for (a, q, u), (lo, hi) in zip(pts, circles):
        tr.add(f"σ3 = {num(a, 0)}", f"σ3' = {num(a, 1)} − {num(u, 1)}; σ1' = σ3' + {num(q, 1)}", f"{num(lo, 1)}; {num(hi, 1)}", "kN/m²")
    forced = len(pts) == 1
    if not forced:
        if np.ptp(s) < 1e-6:
            raise Refusal(t("Die Zelldrücke müssen sich unterscheiden."))
        tan, a0 = np.polyfit(s, r, 1)
        forced = a0 < -1e-9
        if forced:
            notes.append(t("Die Ausgleichsgerade hätte eine negative Kohäsion: Sie wurde durch den Ursprung gelegt."))
    else:
        notes.append(t("Nur eine Probe: φ' gilt unter der Annahme c' = 0 (normalkonsolidierter Boden oder Sand)."))
    if forced:
        tan, a0 = float((s * r).sum() / (s * s).sum()), 0.0
    if not 0 < tan < 1:
        raise Refusal(t("Aus diesen Werten ergibt sich kein Reibungswinkel. Für φ = 0 den UU-Versuch verwenden."))
    phi = math.asin(tan)
    c = a0 / math.cos(phi)
    tr.head(t("Ausgleichsgerade der Kreisscheitel, t = (σ1' − σ3') / 2 über s' = (σ1' + σ3') / 2"))
    tr.add("sin φ'", "Δt / Δs'", float(tan), "", 4), tr.add("φ'", "arcsin", math.degrees(phi), "°"), tr.add("c'", "t(0) / cos φ'", float(c), "kN/m²")
    if len(pts) == 2:
        notes.append(t("Nur zwei Versuche: Die Streuung ist nicht erkennbar. Üblich sind mindestens drei."))
    if len(pts) > 2:
        rest, total = float(((r - a0 - tan * s) ** 2).sum()), float(((r - r.mean()) ** 2).sum())
        r2 = 1 - rest / total if total > 0 else 1.0
        tr.add("R²", "", r2, "", 4)
        if r2 < .97:
            notes.append(t("Die Punkte streuen stark um die Gerade: Versuche prüfen."))
    notes.append(t("Ergebnis des Versuchs, kein charakteristischer Wert. Gültig im untersuchten Spannungsbereich {a:.0f} bis {b:.0f} kN/m².", a=min(v[0] for v in circles), b=max(v[1] for v in circles)))
    deg = math.degrees(phi)
    return Evaluation(t("Scherparameter"), f"φ' = {num(deg, 1)}°, c' = {num(c, 1)} kN/m²", [("φ'", f"{num(deg, 1)}°"), ("c'", f"{num(c, 1)} kN/m²")], tr, notes,
                      {"phi": round(deg, 1), "c": round(float(c), 1)}, {"circles": circles, "line": (deg, float(c))})


def uu(rows: list[list[float | None]]) -> Evaluation:
    """Rows: cell pressure, deviator stress at failure [kN/m²]. cu = mean of q / 2."""
    pts = full_rows(rows, 2, 1)
    if any(a < 0 or q <= 0 for a, q in pts):
        raise Refusal(t("Zelldruck, Spannungsdifferenz und Porenwasserdruck prüfen."))
    single = [q / 2 for _, q in pts]
    cu = sum(single) / len(single)
    tr, notes = Trace(), []
    for (a, q), v in zip(pts, single):
        tr.add(f"σ3 = {num(a, 0)}", f"{num(q, 1)} / 2", v, "kN/m²", 1)
    tr.add("cu", t("Mittelwert"), cu, "kN/m²", 1)
    if len(pts) > 1:
        x, y = np.array(pts).T
        slope = float(np.polyfit(x, y / 2, 1)[0]) if np.ptp(x) > 0 else 0.0
        if slope > .1:
            notes.append(t("Die Festigkeit wächst mit dem Zelldruck: Die Proben waren vermutlich nicht wassergesättigt, φ = 0 gilt dann nicht."))
        if max(single) - min(single) > .3 * cu:
            notes.append(t("Die Einzelwerte weichen stark voneinander ab: Versuch wiederholen."))
    notes.append(t("cu gilt nur für wassergesättigten bindigen Boden im undränierten Zustand und für den Wassergehalt der Probe."))
    return Evaluation(t("Undränierte Scherfestigkeit"), f"cu = {num(cu, 0)} kN/m²", [("cu", f"{num(cu, 1)} kN/m²")], tr, notes, {"cu": float(round(cu))},
                      {"circles": [(a, a + q) for a, q in pts], "line": (0.0, cu)})


def viscosity(temp: float) -> float:
    """Factor that refers a permeability at the temperature [°C] to 10 °C (DIN 18130-1)."""
    return 1.359 / (1 + .0337 * temp + .00022 * temp ** 2)


def _ten(k: float, temp: float | None, tr: Trace, notes: list[str]) -> float:
    if temp is None:
        notes.append(t("Ohne Temperatur: Der Wert ist nicht auf 10 °C umgerechnet."))
        return k
    if not 0 < temp < 40:
        raise Refusal(t("Wassertemperatur prüfen."))
    a = viscosity(temp)
    tr.add("α", f"1,359 / (1 + 0,0337 · {num(temp, 1)} + 0,00022 · {num(temp, 1)}²)" if num(.5, 1) == "0,5" else f"1.359 / (1 + 0.0337 · {num(temp, 1)} + 0.00022 · {num(temp, 1)}²)", a, "", 3)
    tr.add("k10", "α · k", f"{a * k:.2e}", "m/s")
    return a * k


def _permeability(k: float, k10: float, tr: Trace, notes: list[str], values, figure) -> Evaluation:
    notes.append(t("Kleine Proben erfassen Schichtung, Klüfte und Wurzelgänge kaum: Im Feld ist der Boden meist durchlässiger."))
    return Evaluation(t("Durchlässigkeitsbeiwert"), f"kf = {k10:.1e} m/s", [("k (T)", f"{k:.2e} m/s"), ("k10", f"{k10:.2e} m/s"), *values], tr, notes, {"kf": float(f"{k10:.2g}")}, figure)


def _sample(length, area) -> None:
    if not length or not area or min(length, area) <= 0:
        raise Refusal(t("Probenhöhe und Querschnitt eingeben."))


def constant_head(rows, length: float | None, area: float | None, temp: float | None = None) -> Evaluation:
    """Rows: time [s], volume [cm³], head difference [cm]. length [cm], area [cm²]."""
    _sample(length, area)
    tr, notes, ks = Trace(), [], []
    for i, (sec, vol, h) in enumerate(full_rows(rows, 3, 1), 1):
        if min(sec, vol, h) <= 0:
            raise Refusal(t("Zeile {i}: Zeit, Menge und Druckhöhe müssen größer als 0 sein.", i=i))
        ks.append(vol * length / (area * h * sec) / 100)
        tr.add(f"k{i}", f"{num(vol, 1)} · {num(length, 1)} / ({num(area, 1)} · {num(h, 1)} · {num(sec, 0)}) cm/s; i = {num(h / length, 1)}", f"{ks[-1]:.2e}", "m/s")
    k = float(np.exp(np.mean(np.log(ks))))
    if len(ks) > 1:
        tr.add("k", t("geometrisches Mittel"), f"{k:.2e}", "m/s")
        if max(ks) > 1.5 * min(ks):
            notes.append(t("Die Einzelwerte weichen stark voneinander ab: Versuch wiederholen."))
    return _permeability(k, _ten(k, temp, tr, notes), tr, notes, [], {})


def falling_head(rows, length: float | None, area: float | None, pipe: float | None, temp: float | None = None) -> Evaluation:
    """Rows: time [s], head [cm]. pipe = cross-section of the standpipe [cm²]."""
    _sample(length, area)
    if not pipe or pipe <= 0:
        raise Refusal(t("Querschnitt des Standrohrs eingeben."))
    pts = sorted(full_rows(rows, 2, 2))
    if any(h <= 0 for _, h in pts) or len({a for a, _ in pts}) < 2:
        raise Refusal(t("Zeiten müssen verschieden und Druckhöhen größer als 0 sein."))
    x, y = np.array(pts, float).T
    m, b = np.polyfit(x, np.log(y), 1)
    if m >= 0:
        raise Refusal(t("Die Druckhöhe muss mit der Zeit fallen."))
    k = -m * pipe * length / area / 100
    tr, notes = Trace(), []
    tr.add("Δ ln h / Δt", t("Ausgleichsgerade durch alle Ablesungen") if len(pts) > 2 else f"ln ({num(y[0], 1)} / {num(y[-1], 1)}) / {num(x[-1] - x[0], 0)}", f"{-m:.3e}", "1/s")
    tr.add("k", f"a · L / A · Δ ln h / Δt = {num(pipe, 3)} · {num(length, 1)} / {num(area, 1)} · …", f"{k:.2e}", "m/s")
    if len(pts) > 2:
        r2 = float(np.corrcoef(x, np.log(y))[0, 1] ** 2)
        tr.add("R²", "", r2, "", 4)
        if r2 < .98:
            notes.append(t("Die Ablesungen liegen nicht auf einer Geraden: Undichtigkeit, Luft in der Probe oder Verdunstung prüfen."))
    return _permeability(k, _ten(k, temp, tr, notes), tr, notes, [], {"points": pts, "fit": (float(m), float(b)), "x": "t [s]", "y": "h [cm]"})


SPECS = {
    "triaxial": Spec((("s", "σ3 [kN/m²]", "%.1f"), ("q", "σ1 − σ3 [kN/m²]", "%.1f"), ("u", "u [kN/m²]", "%.1f")), (), triaxial),
    "uu": Spec((("s", "σ3 [kN/m²]", "%.1f"), ("q", "σ1 − σ3 [kN/m²]", "%.1f")), (), uu),
    "kconst": Spec((("t", "t [s]", "%.0f"), ("v", "V [cm³]", "%.1f"), ("h", "Δh [cm]", "%.1f")),
                   (("length", "Probenhöhe", "cm", None, 1), ("area", "Querschnitt der Probe", "cm²", None, 1), ("temp", "Wassertemperatur", "°C", None, 1)), constant_head),
    "kfall": Spec((("t", "t [s]", "%.0f"), ("h", "h [cm]", "%.1f")),
                  (("length", "Probenhöhe", "cm", None, 1), ("area", "Querschnitt der Probe", "cm²", None, 1), ("pipe", "Querschnitt des Standrohrs", "cm²", None, 3),
                   ("temp", "Wassertemperatur", "°C", None, 1)), falling_head),
}
