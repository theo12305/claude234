"""Laboratory trials beside grading and Atterberg limits (lab.py): shear, Proctor, oedometer, density, water content, grain
density, loss on ignition, unconfined compression. Every evaluation returns its values with all steps. No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from geo.calc.trace import WATER, Refusal, Trace
from geo.i18n import num, t
from geo.lab import density_name

G = 9.81  # m/s²
# kind -> name, standard
KINDS = {
    "shear": ("Rahmenscherversuch", "DIN EN ISO 17892-10"),
    "proctor": ("Proctorversuch", "DIN 18127"),
    "oedometer": ("Kompressionsversuch", "DIN EN ISO 17892-5"),
    "density": ("Dichte", "DIN EN ISO 17892-2"),
    "water": ("Wassergehalt", "DIN EN ISO 17892-1"),
    "grain": ("Korndichte", "DIN EN ISO 17892-3"),
    "loi": ("Glühverlust", "DIN 18128"),
    "uniaxial": ("Einaxialer Druckversuch", "DIN EN ISO 17892-7"),
}


@dataclass
class Evaluation:
    lead: str
    answer: str
    values: list[tuple[str, str]]
    trace: Trace
    notes: list[str] = field(default_factory=list)
    apply: dict[str, float] = field(default_factory=dict)  # parameters for a unit
    figure: dict = field(default_factory=dict)             # what the drawing needs
    checks: list = field(default_factory=list)             # none; same shape as the results of the calculations


def _rows(rows, columns: int, least: int) -> list[list[float]]:
    """The complete rows; a row with a gap is left out."""
    out = [r[:columns] for r in rows if len(r) >= columns and all(v is not None for v in r[:columns])]
    if len(out) < least:
        raise Refusal(t("Mindestens {n} vollständige Zeilen eingeben.", n=least))
    return out


def line(xy: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Straight line by least squares: slope, intercept, coefficient of determination."""
    x, y = np.array(xy, float).T
    if np.ptp(x) < 1e-9:
        raise Refusal(t("Die Normalspannungen müssen sich unterscheiden."))
    m, b = np.polyfit(x, y, 1)
    rest, total = ((y - m * x - b) ** 2).sum(), ((y - y.mean()) ** 2).sum()
    return float(m), float(b), float(1 - rest / total) if total > 0 else 1.0


def envelope(xy: list[tuple[float, float]]) -> tuple[float, float, float, bool]:
    """phi' [°], c' [kN/m²], R², and whether the line was forced through the origin because c' would be negative."""
    m, c, r2 = line(xy)
    forced = c < -1e-9
    if forced:
        x, y = np.array(xy, float).T
        m, c = float((x * y).sum() / (x * x).sum()), 0.0
    if m <= 0:
        raise Refusal(t("Die Scherspannung muss mit der Normalspannung zunehmen."))
    return math.degrees(math.atan(m)), max(c, 0.0), r2, forced


def shear(rows: list[list[float | None]]) -> Evaluation:
    """Rows: normal stress, peak shear stress, residual shear stress (may be missing) [kN/m²]."""
    peak = [(a, b) for a, b in _rows(rows, 2, 2)]
    if any(a <= 0 or b < 0 for a, b in peak):
        raise Refusal(t("Spannungen müssen positiv sein."))
    rest = [(r[0], r[2]) for r in rows if len(r) > 2 and None not in (r[0], r[2])]
    phi, c, r2, forced = envelope(peak)
    tr, notes = Trace(), []
    tr.head(t("Bruchgerade durch kleinste Fehlerquadrate"))
    for a, b in peak:
        tr.add(f"σ' = {num(a, 1)} kN/m²", f"{num(c, 2)} + {num(a, 1)} · tan {num(phi, 2)}°", c + a * math.tan(math.radians(phi)), "kN/m²", 1)
    tr.add("φ'", "arctan (Δτ / Δσ')", phi, "°"), tr.add("c'", "τ (σ' = 0)", c, "kN/m²"), tr.add("R²", "", r2, "", 4)
    values = [("φ'", f"{num(phi, 1)}°"), ("c'", f"{num(c, 1)} kN/m²"), ("R²", num(r2, 3))]
    figure = {"peak": peak, "line": (phi, c), "rest": rest}
    if len({r[0] for r in rest}) >= 2:
        pr, cr, *_ = envelope(rest)
        values += [("φ'R", f"{num(pr, 1)}°"), ("c'R", f"{num(cr, 1)} kN/m²")]
        tr.add("φ'R; c'R", t("Restscherfestigkeit"), f"{num(pr, 2)}°; {num(cr, 2)} kN/m²")
        figure["rest_line"] = (pr, cr)
        if pr > phi + .5:
            notes.append(t("Der Restscherwinkel ist größer als der Winkel im Bruch: Messwerte prüfen."))
    if forced:
        notes.append(t("Die Ausgleichsgerade hätte eine negative Kohäsion: Sie wurde durch den Ursprung gelegt."))
    if len(peak) < 3:
        notes.append(t("Nur zwei Versuche: Die Streuung ist nicht erkennbar. Üblich sind mindestens drei."))
    if r2 < .97:
        notes.append(t("Die Punkte streuen stark um die Gerade: Versuche prüfen."))
    notes.append(t("Ergebnis des Versuchs, kein charakteristischer Wert. Gültig im untersuchten Spannungsbereich {a:.0f} bis {b:.0f} kN/m².",
                   a=min(a for a, _ in peak), b=max(a for a, _ in peak)))
    return Evaluation(t("Scherparameter"), f"φ' = {num(phi, 1)}°, c' = {num(c, 1)} kN/m²", values, tr, notes,
                      {"phi": round(phi, 1), "c": round(c, 1)}, figure)


def proctor_curve(pts: list[tuple[float, float]]):
    """Smooth curve through the points: natural cubic spline, with fewer than four points a parabola."""
    x, y = np.array(pts, float).T
    if len(pts) < 4:
        return np.poly1d(np.polyfit(x, y, 2))
    from scipy.interpolate import CubicSpline
    return CubicSpline(x, y, bc_type="natural")


def proctor(rows: list[list[float | None]], rho_s: float | None = None, field_rho: float | None = None) -> Evaluation:
    """Rows: water content [%], dry density or, where that is missing, moist density [g/cm³]."""
    pts, tr, notes = [], Trace(), []
    tr.head(t("Versuchspunkte"))
    for r in rows:
        w, dry, moist = (list(r) + [None] * 3)[:3]
        if w is None or dry is None and moist is None:
            continue
        rho = dry if dry is not None else moist / (1 + w / 100)
        tr.add(f"w = {num(w, 1)} %", t("ρd eingegeben") if dry is not None else f"{num(moist, 3)} / (1 + {num(w / 100, 3)})", rho, "g/cm³", 3)
        pts.append((w, rho))
    pts.sort()
    if len(pts) < 3 or len({w for w, _ in pts}) < len(pts):
        raise Refusal(t("Mindestens drei Punkte mit verschiedenen Wassergehalten eingeben."))
    if any(w <= 0 or not .5 < r < 3 for w, r in pts):
        raise Refusal(t("Wassergehalt in % und Dichte in g/cm³ prüfen."))
    f = proctor_curve(pts)
    x = np.linspace(pts[0][0], pts[-1][0], 20001)
    y = f(x)
    i = int(np.argmax(y))
    if i in (0, len(x) - 1):
        raise Refusal(t("Die höchste Trockendichte liegt am Rand der Messreihe: Das Optimum ist nicht erfasst."))
    w_pr, rho_pr = float(x[i]), float(y[i])
    tr.head(t("Optimum"))
    tr.add("w_Pr", t("Ausgleichskurve durch die Punkte"), w_pr, "%"), tr.add("ρ_Pr", "", rho_pr, "g/cm³", 3)
    a, b, c = np.polyfit(*np.array(pts).T, 2)
    second = -b / 2 / a if a < 0 else None
    if second is not None:
        tr.add(t("Vergleich: Parabel"), "w; ρd", f"{num(second)} %; {num(c - b * b / 4 / a, 3)} g/cm³")
        if abs(second - w_pr) > .5:
            notes.append(t("Eine Parabel ergäbe das Optimum bei {w:.1f} %. Der Unterschied ist groß: Kurve ansehen, eventuell Punkte ergänzen.", w=second))
    if len(pts) < 5:
        notes.append(t("Nach Norm sind mindestens fünf Versuchspunkte üblich."))
    values = [("w_Pr", f"{num(w_pr, 1)} %"), ("ρ_Pr", f"{num(rho_pr, 3)} g/cm³")]
    for share in (.97, .95):
        inside = x[y >= share * rho_pr]
        ends = ["" if inside[0] > x[0] + 1e-9 else "≤ ", "" if inside[-1] < x[-1] - 1e-9 else "≥ "]
        text = f"{ends[0]}{num(inside[0], 1)} … {ends[1]}{num(inside[-1], 1)} %"
        values.append((f"w ({num(share * 100, 0)} % D_Pr)", text))
        tr.add(f"{num(share * 100, 0)} % · ρ_Pr", f"ρd ≥ {num(share * rho_pr, 3)} g/cm³", text)
    if rho_s:
        over = [w for w, r in pts if r > rho_s / (1 + w / 100 * rho_s) + 1e-6]
        if over:
            notes.append(t("Punkte rechts der Sättigungslinie (w = {w} %) sind nicht möglich: Messwerte oder Korndichte prüfen.",
                           w=", ".join(num(w, 1) for w in over)))
        tr.add("Sr (Optimum)", "w · ρs / (e · ρw)", w_pr / 100 * rho_s / (rho_s / rho_pr - 1) * 100, "%", 0)
    if field_rho:
        dpr = field_rho / rho_pr * 100
        values.append(("D_Pr", f"{num(dpr, 1)} %"))
        tr.add("D_Pr", f"{num(field_rho, 3)} / {num(rho_pr, 3)}", dpr, "%", 1)
    return Evaluation(t("Optimum"), f"w_Pr = {num(w_pr, 1)} %, ρ_Pr = {num(rho_pr, 2)} g/cm³", values, tr, notes, {},
                      {"points": pts, "curve": (x[::200].tolist(), y[::200].tolist()), "opt": (w_pr, rho_pr), "rho_s": rho_s, "field": field_rho})


def oedometer(rows: list[list[float | None]], h0: float | None, s0: float | None = None, s1: float | None = None,
              rho_d: float | None = None, rho_s: float | None = None) -> Evaluation:
    """Rows in the order of the trial: stress [kN/m²], settlement [mm] since the start. h0 = initial height [mm]. Moduli refer
    to the initial height."""
    pts = [(a, b) for a, b in _rows(rows, 2, 3)]
    if not h0 or h0 <= 0:
        raise Refusal(t("Die Anfangshöhe fehlt."))
    if any(a < 0 or not -h0 < b < h0 for a, b in pts):
        raise Refusal(t("Spannungen und Setzungen prüfen."))
    tr, notes, moduli = Trace(), [], []
    tr.head(t("Steifemodul je Stufe, bezogen auf die Anfangshöhe"))
    top = -1.0
    first = []  # points of the first loading
    for a, b in pts:
        if a > top:
            first.append((a, b))
            top = a
    for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
        if a1 == a0:
            continue
        name = t("Belastung") if a1 > a0 else t("Entlastung")
        if (b1 - b0) * (a1 - a0) <= 0:
            notes.append(t("Stufe {a:.0f} auf {b:.0f} kN/m²: Die Setzung passt nicht zur Richtung der Belastung.", a=a0, b=a1))
            continue
        es = (a1 - a0) / ((b1 - b0) / h0) / 1000
        first_load = (a0, b0) in first and (a1, b1) in first and first.index((a1, b1)) == first.index((a0, b0)) + 1
        moduli.append((a0, a1, es, first_load))
        tr.add(f"{num(a0, 0)} → {num(a1, 0)} kN/m² ({name})", f"{num(a1 - a0, 0)} · {num(h0, 1)} / {num(b1 - b0, 3)}", es, "MN/m²")
    if not moduli:
        raise Refusal(t("Aus den Messwerten lässt sich kein Steifemodul berechnen."))
    values = [(f"Es {num(a, 0)}–{num(b, 0)}" + ("" if ok else f" ({t('Ent-/Wiederbelastung')})"), f"{num(e, 1)} MN/m²") for a, b, e, ok in moduli]
    lead, answer, apply = t("Steifemodul der letzten Laststufe"), "", {}
    loading = [m for m in moduli if m[3]]
    if loading:
        answer = f"Es = {num(loading[-1][2], 1)} MN/m² ({num(loading[-1][0], 0)}–{num(loading[-1][1], 0)} kN/m²)"
    else:
        answer = f"Es = {num(moduli[-1][2], 1)} MN/m²"
    if s0 is not None and s1 is not None:
        if not first[0][0] <= s0 < s1 <= first[-1][0]:
            notes.append(t("Der gewünschte Spannungsbereich liegt außerhalb der Erstbelastung ({a:.0f} bis {b:.0f} kN/m²).", a=first[0][0], b=first[-1][0]))
        else:
            d = settlement_between(first, s0, s1)
            if d > 0:
                es = (s1 - s0) * h0 / d / 1000
                lead, answer = t("Steifemodul im gewählten Spannungsbereich"), f"Es = {num(es, 1)} MN/m² ({num(s0, 0)}–{num(s1, 0)} kN/m²)"
                tr.add(f"Es {num(s0, 0)}–{num(s1, 0)} kN/m²", f"{num(s1 - s0, 0)} · {num(h0, 1)} / {num(d, 3)}", es, "MN/m²")
                apply = {"es": round(es, 1)}
    figure = {"points": [(a, b / h0 * 100) for a, b in pts], "moduli": moduli}
    if rho_d and rho_s and rho_s > rho_d:
        e0 = rho_s / rho_d - 1
        values.append(("e0", num(e0, 3)))
        tr.head(t("Druck-Porenzahl-Linie"))
        tr.add("e0", f"{num(rho_s, 2)} / {num(rho_d, 2)} − 1", e0, "", 3)
        usable = [(a, b) for a, b in first if a > 0]
        if len(usable) >= 2:
            (a0, b0), (a1, b1) = usable[-2:]
            cc = (b1 - b0) / h0 * (1 + e0) / math.log10(a1 / a0)
            values.append(("Cc", num(cc, 3)))
            tr.add("Cc", t("letzte Stufe der Erstbelastung, Δe / Δ lg σ'"), cc, "", 3)
    notes.append(t("Ergebnis des Versuchs, kein charakteristischer Wert. Probenstörung macht den Boden im Versuch meist weicher."))
    return Evaluation(lead, answer, values, tr, notes, apply, figure)


def settlement_between(first: list[tuple[float, float]], s0: float, s1: float) -> float:
    """Settlement between two stresses on the first loading, linear over the logarithm of the stress (below the first positive
    stress linear over the stress)."""
    def at(s):
        for (a0, b0), (a1, b1) in zip(first, first[1:]):
            if a0 <= s <= a1:
                u = (s - a0) / (a1 - a0) if a0 <= 0 else math.log(s / a0) / math.log(a1 / a0)
                return b0 + (b1 - b0) * u
        return first[-1][1]
    return at(s1) - at(s0)


def density(volume: float | None, mass: float | None, w: float | None, rho_s: float | None = None, loose: float | None = None,
            dense: float | None = None, rho_pr: float | None = None) -> Evaluation:
    """Volume [cm³], moist mass [g], water content [%], densities [g/cm³]. ``loose``/``dense``: dry density in loosest and densest
    packing."""
    if not volume or not mass or w is None or min(volume, mass) <= 0 or w < 0:
        raise Refusal(t("Volumen, Feuchtmasse und Wassergehalt eingeben."))
    tr, notes = Trace(), []
    rho = mass / volume
    dry = rho / (1 + w / 100)
    tr.add("ρ", f"{num(mass, 1)} / {num(volume, 1)}", rho, "g/cm³", 3), tr.add("ρd", f"{num(rho, 3)} / (1 + {num(w / 100, 3)})", dry, "g/cm³", 3)
    if not 1.0 <= rho <= 2.7:
        notes.append(t("Die Dichte ist ungewöhnlich: Volumen in cm³ und Masse in g prüfen."))
    values, apply = [("ρ", f"{num(rho, 3)} g/cm³"), ("ρd", f"{num(dry, 3)} g/cm³"), ("γ", f"{num(rho * G, 1)} kN/m³")], {"gamma": round(rho * G, 1)}
    tr.add("γ", f"{num(rho, 3)} · {num(G)}", rho * G, "kN/m³", 1)
    if rho_s:
        if rho_s <= dry:
            raise Refusal(t("Die Korndichte muss größer als die Trockendichte sein."))
        n = 1 - dry / rho_s
        e = n / (1 - n)
        sr = w / 100 * dry / n
        sat = (dry + n) * G
        tr.add("n", f"1 − {num(dry, 3)} / {num(rho_s, 3)}", n, "", 3), tr.add("e", "n / (1 − n)", e, "", 3)
        tr.add("Sr", "w · ρd / (n · ρw)", sr * 100, "%", 0), tr.add("γr", "(ρd + n · ρw) · g", sat, "kN/m³", 1)
        tr.add("γ'", f"{num(sat, 1)} − {num(WATER, 1)}", sat - WATER, "kN/m³", 1)
        values += [("n", num(n, 3)), ("e", num(e, 3)), ("Sr", f"{num(sr * 100, 0)} %"), ("γ'", f"{num(sat - WATER, 1)} kN/m³")]
        apply["gamma_sub"] = round(sat - WATER, 1)
        if sr > 1.03:
            notes.append(t("Die Sättigung liegt über 100 %: Volumen, Wassergehalt oder Korndichte prüfen."))
        if loose and dense:
            if not loose < dense < rho_s:
                raise Refusal(t("Lockerste und dichteste Lagerung prüfen."))
            e_max, e_min = rho_s / loose - 1, rho_s / dense - 1
            i_d, d = (e_max - e) / (e_max - e_min), (dry - loose) / (dense - loose)
            tr.add("I_D", "(max e − e) / (max e − min e)", i_d, "", 2), tr.add("D", "(max n − n) / (max n − min n)", d, "", 2)
            values += [("I_D", num(i_d)), ("D", num(d)), (t("Lagerung"), t(density_name(max(0.0, min(i_d, 1.0)))))]
            if not 0 <= i_d <= 1:
                notes.append(t("Die Dichte liegt außerhalb von lockerster und dichtester Lagerung: Versuche prüfen."))
    if rho_pr:
        tr.add("D_Pr", f"{num(dry, 3)} / {num(rho_pr, 3)}", dry / rho_pr * 100, "%", 1)
        values.append(("D_Pr", f"{num(dry / rho_pr * 100, 1)} %"))
    return Evaluation(t("Dichte und Wichte"), f"ρd = {num(dry, 2)} g/cm³, γ = {num(rho * G, 1)} kN/m³", values, tr, notes, apply,
                      {"dry": dry, "rho_s": rho_s, "w": w})


def _mean(kind: str, singles: list[float], unit: str, digits: int, tr: Trace, limit: float) -> tuple[float, list[str]]:
    mean = sum(singles) / len(singles)
    tr.add(t("Mittelwert"), f"Σ / {len(singles)}", mean, unit, digits)
    notes = [t("Die Einzelwerte weichen stark voneinander ab: Versuch wiederholen.")] if max(singles) - min(singles) > limit else []
    return mean, notes


def water(rows: list[list[float | None]]) -> Evaluation:
    """Rows: container, container + moist soil, container + dry soil [g]."""
    tr, singles = Trace(), []
    for i, (b, wet, dry) in enumerate(_rows(rows, 3, 1), 1):
        if not 0 <= b < dry <= wet:
            raise Refusal(t("Zeile {i}: Es muss gelten: Behälter < trocken ≤ feucht.", i=i))
        singles.append((wet - dry) / (dry - b) * 100)
        tr.add(f"w{i}", f"({num(wet)} − {num(dry)}) / ({num(dry)} − {num(b)})", singles[-1], "%")
    w, notes = _mean("w", singles, "%", 2, tr, max(1.0, .1 * max(singles)))
    return Evaluation(t("Wassergehalt"), f"w = {num(w, 1)} %", [(f"w{i}", f"{num(v, 1)} %") for i, v in enumerate(singles, 1)], tr, notes,
                      figure={"w": w})


def grain(rows: list[list[float | None]], rho_w: float | None = .9982) -> Evaluation:
    """Rows: pycnometer, with dry soil, with soil and water, with water only [g]. rho_w = density of water at trial temperature."""
    if not rho_w or not .95 < rho_w <= 1.0:
        raise Refusal(t("Dichte des Wassers prüfen (0,95 bis 1,00 g/cm³)."))
    tr, singles = Trace(), []
    for i, (p, ps, psw, pw) in enumerate(_rows(rows, 4, 1), 1):
        solid = ps - p
        displaced = solid + pw - psw
        if solid <= 0 or displaced <= 0 or pw <= p or psw <= pw:
            raise Refusal(t("Zeile {i}: Massen prüfen.", i=i))
        singles.append(solid * rho_w / displaced)
        tr.add(f"ρs{i}", f"{num(solid)} · {num(rho_w, 4)} / ({num(solid)} + {num(pw)} − {num(psw)})", singles[-1], "g/cm³", 3)
    rho, notes = _mean("rho", singles, "g/cm³", 3, tr, .03)
    if not 2.4 <= rho <= 3.0:
        notes.append(t("Ungewöhnliche Korndichte: Massen prüfen. Üblich sind 2,60 bis 2,80 g/cm³, bei organischem Boden weniger."))
    return Evaluation(t("Korndichte"), f"ρs = {num(rho, 3)} g/cm³", [(f"ρs{i}", f"{num(v, 3)} g/cm³") for i, v in enumerate(singles, 1)], tr, notes)


def loi(rows: list[list[float | None]]) -> Evaluation:
    """Rows: crucible, crucible + dry soil, crucible + ignited soil [g]."""
    tr, singles = Trace(), []
    for i, (c, dry, burnt) in enumerate(_rows(rows, 3, 1), 1):
        if not 0 <= c < burnt <= dry:
            raise Refusal(t("Zeile {i}: Es muss gelten: Tiegel < geglüht ≤ trocken.", i=i))
        singles.append((dry - burnt) / (dry - c) * 100)
        tr.add(f"V_gl{i}", f"({num(dry)} − {num(burnt)}) / ({num(dry)} − {num(c)})", singles[-1], "%")
    v, notes = _mean("loi", singles, "%", 2, tr, max(.5, .15 * max(singles)))
    notes.append(t("Auch gebundenes Wasser und Kalk verlieren beim Glühen Masse: Der Glühverlust überschätzt den organischen Anteil, vor allem bei Ton."))
    return Evaluation(t("Glühverlust"), f"V_gl = {num(v, 1)} %", [(f"V_gl{i}", f"{num(x, 1)} %") for i, x in enumerate(singles, 1)], tr, notes)


def uniaxial(rows: list[list[float | None]], h0: float | None, d0: float | None, limit: float | None = 15.0) -> Evaluation:
    """Rows: shortening [mm], axial force [N]. h0, d0 [mm]. Without a peak the stress at the strain ``limit`` [%] counts."""
    if not h0 or not d0 or not limit:
        raise Refusal(t("Höhe, Durchmesser und Grenzdehnung eingeben."))
    pts = sorted((a, b) for a, b in _rows(rows, 2, 3))
    area = math.pi * d0 ** 2 / 4  # mm²
    if any(a < 0 or b < 0 or a >= h0 for a, b in pts):
        raise Refusal(t("Stauchung und Kraft prüfen."))
    curve = [(a / h0 * 100, b * (1 - a / h0) / area * 1000) for a, b in pts]  # N/mm² -> kN/m²
    inside = [v for v in curve if v[0] <= limit + 1e-9]
    after = [v for v in curve if v[0] > limit + 1e-9]
    if inside and after:
        (x0, y0), (x1, y1) = inside[-1], after[0]
        inside.append((limit, y0 + (y1 - y0) * (limit - x0) / (x1 - x0)))
    if not inside:
        raise Refusal(t("Kein Messwert bis zur Grenzdehnung."))
    strain, qu = max(inside, key=lambda v: v[1])
    if qu <= 0:
        raise Refusal(t("Stauchung und Kraft prüfen."))
    tr, notes = Trace(), []
    tr.add("A0", f"π · {num(d0, 1)}² / 4", area / 100, "cm²")
    tr.add("ε", t("beim größten Wert von σ, höchstens {v:.0f} %", v=limit), strain, "%")
    tr.add("qu", "max F · (1 − ε) / A0", qu, "kN/m²", 1), tr.add("cu", "qu / 2", qu / 2, "kN/m²", 1)
    if (strain, qu) == curve[-1] and strain < limit - 1e-9:
        notes.append(t("Der Versuch endet vor dem Bruch: Die Festigkeit ist mindestens so groß."))
    if not 1.8 <= h0 / d0 <= 2.5:
        notes.append(t("Höhe zu Durchmesser = {v:.1f}: Üblich ist etwa 2.", v=h0 / d0))
    notes.append(t("cu = qu / 2 gilt nur für wassergesättigten bindigen Boden im undränierten Zustand."))
    return Evaluation(t("Einaxiale Druckfestigkeit"), f"qu = {num(qu, 0)} kN/m², cu = {num(qu / 2, 0)} kN/m²",
                      [("qu", f"{num(qu, 1)} kN/m²"), ("cu", f"{num(qu / 2, 1)} kN/m²"), ("ε", f"{num(strain, 1)} %")], tr, notes,
                      {"cu": round(qu / 2, 0)}, {"curve": curve, "peak": (strain, qu)})


@dataclass
class Spec:
    """Input of a trial: columns (key, label, format) and single values (key, label, unit, default, digits)."""
    columns: tuple
    singles: tuple
    run: object


SPECS = {
    "shear": Spec((("s", "σ' [kN/m²]", "%.1f"), ("p", "τ_f [kN/m²]", "%.1f"), ("r", "τ_R [kN/m²]", "%.1f")), (), shear),
    "proctor": Spec((("w", "w [%]", "%.2f"), ("d", "ρd [g/cm³]", "%.3f"), ("m", "ρ [g/cm³]", "%.3f")),
                    (("rho_s", "Korndichte ρs", "g/cm³", 2.65, 3), ("field_rho", "ρd im Feld", "g/cm³", None, 3)), proctor),
    "oedometer": Spec((("s", "σ' [kN/m²]", "%.1f"), ("d", "Setzung [mm]", "%.3f")),
                      (("h0", "Anfangshöhe", "mm", 20.0, 1), ("s0", "Es von σ'", "kN/m²", 100.0, 0), ("s1", "Es bis σ'", "kN/m²", 200.0, 0),
                       ("rho_d", "Trockendichte ρd", "g/cm³", None, 3), ("rho_s", "Korndichte ρs", "g/cm³", None, 3)), oedometer),
    "density": Spec((), (("volume", "Volumen", "cm³", None, 1), ("mass", "Feuchtmasse", "g", None, 1), ("w", "Wassergehalt", "%", None, 1),
                         ("rho_s", "Korndichte ρs", "g/cm³", 2.65, 3), ("loose", "ρd lockerste Lagerung", "g/cm³", None, 3),
                         ("dense", "ρd dichteste Lagerung", "g/cm³", None, 3), ("rho_pr", "Proctordichte", "g/cm³", None, 3)), density),
    "water": Spec((("b", "Behälter [g]", "%.2f"), ("m", "Behälter + feucht [g]", "%.2f"), ("d", "Behälter + trocken [g]", "%.2f")), (), water),
    "grain": Spec((("p", "Pyknometer [g]", "%.2f"), ("s", "+ Probe trocken [g]", "%.2f"), ("sw", "+ Probe + Wasser [g]", "%.2f"),
                   ("w", "nur mit Wasser [g]", "%.2f")), (("rho_w", "Dichte des Wassers", "g/cm³", .9982, 4),), grain),
    "loi": Spec((("c", "Tiegel [g]", "%.3f"), ("d", "Tiegel + trocken [g]", "%.3f"), ("b", "Tiegel + geglüht [g]", "%.3f")), (), loi),
    "uniaxial": Spec((("s", "Stauchung [mm]", "%.2f"), ("f", "Kraft [N]", "%.1f")),
                     (("h0", "Probenhöhe", "mm", 100.0, 1), ("d0", "Durchmesser", "mm", 50.0, 1), ("limit", "Grenzdehnung", "%", 15.0, 0)), uniaxial),
}


def evaluate(kind: str, data: dict) -> Evaluation:
    """Runs the evaluation of a trial on its stored input."""
    spec = SPECS[kind]
    values = {key: data.get(key, default) for key, _, _, default, _ in spec.singles}
    return spec.run(data.get("rows", []), **values) if spec.columns else spec.run(**values)
