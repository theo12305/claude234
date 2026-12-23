"""Field trials: plate load test, pumping test (steady and transient) and slug test. No Streamlit."""
from __future__ import annotations

import math

import numpy as np

from geo.calc.trace import Refusal, Trace
from geo.evaluation import Evaluation, Spec, full_rows
from geo.i18n import num, t

KINDS = {
    "plate": ("Plattendruckversuch", "DIN 18134"),
    "thiem": ("Pumpversuch, stationär", "Thiem, DIN EN ISO 22282-4"),
    "pump": ("Pumpversuch, instationär", "Theis, Cooper-Jacob, DIN EN ISO 22282-4"),
    "slug": ("Slugtest", "Hvorslev, DIN EN ISO 22282-2"),
}


# ---------------------------------------------------------------- plate load test

def _parabola(pts) -> tuple[float, float, float]:
    x, y = np.array(pts, float).T
    a2, a1, a0 = np.polyfit(x, y, 2)
    return float(a0), float(a1), float(a2)


def plate(rows, dia: float | None = 300.0, need_ev2: float | None = None, ratio: float | None = None) -> Evaluation:
    """Rows in the order of the trial: mean stress [MN/m²], settlement [mm]. First loading up to the largest stress, unloading, second loading."""
    if not dia or dia <= 0:
        raise Refusal(t("Plattendurchmesser eingeben."))
    pts = full_rows(rows, 2, 4)
    if any(a < 0 for a, _ in pts):
        raise Refusal(t("Spannungen müssen positiv sein."))
    if max(a for a, _ in pts) > 5:
        raise Refusal(t("Die Spannung gehört in MN/m² in die Tabelle (0,5 MN/m² = 500 kN/m²)."))
    top = next((i for i in range(len(pts) - 1) if pts[i + 1][0] < pts[i][0]), len(pts) - 1)
    first = [v for v in pts[:top + 1] if v[1] > 0]
    low = top
    while low + 1 < len(pts) and pts[low + 1][0] <= pts[low][0]:
        low += 1
    second = pts[low:]
    if len(first) < 3:
        raise Refusal(t("Die Erstbelastung braucht mindestens drei Laststufen mit einer Setzung über 0."))
    s_max, r = pts[top][0], dia / 2
    tr, notes, values, found = Trace(), [], [], []
    for name, part in (("Ev1", first), ("Ev2", second if len(second) >= 3 else [])):
        if not part:
            continue
        a0, a1, a2 = _parabola(part)
        slope = a1 + a2 * s_max
        if slope <= 0:
            raise Refusal(t("Die Ausgleichskurve von {name} ist nicht brauchbar: Messwerte prüfen.", name=name))
        ev = 1.5 * r / slope
        tr.head(t("Erstbelastung") if name == "Ev1" else t("Zweitbelastung"))
        tr.add("a0; a1; a2", "s = a0 + a1 · σ + a2 · σ²", f"{num(a0, 3)}; {num(a1, 3)}; {num(a2, 3)}")
        tr.add(name, f"1,5 · {num(r, 0)} / ({num(a1, 3)} + {num(a2, 3)} · {num(s_max, 3)})" if num(.5, 1) == "0,5" else f"1.5 · {num(r, 0)} / ({num(a1, 3)} + {num(a2, 3)} · {num(s_max, 3)})", ev, "MN/m²", 1)
        values.append((name, f"{num(ev, 1)} MN/m²"))
        found.append((ev, (a0, a1, a2), part))
    lead, answer = t("Verformungsmodul"), f"Ev1 = {num(found[0][0], 1)} MN/m²"
    if len(found) > 1:
        rel = found[1][0] / found[0][0]
        tr.add("Ev2 / Ev1", "", rel)
        values.append(("Ev2 / Ev1", num(rel)))
        answer = f"Ev2 = {num(found[1][0], 1)} MN/m², Ev2/Ev1 = {num(rel)}"
        if need_ev2:
            values.append((t("Ev2 gefordert"), f"{num(need_ev2, 0)} MN/m²: {t('erfüllt') if found[1][0] >= need_ev2 else t('nicht erfüllt')}"))
        if ratio:
            values.append((t("Ev2/Ev1 höchstens"), f"{num(ratio)}: {t('erfüllt') if rel <= ratio else t('nicht erfüllt')}"))
    else:
        notes.append(t("Ohne Zweitbelastung gibt es kein Ev2."))
    if abs(dia - 300) > 1:
        notes.append(t("Anforderungen im Straßenbau gelten für die Platte mit 300 mm Durchmesser."))
    notes.append(t("Der Versuch erfasst nur etwa die anderthalb- bis zweifache Plattenbreite unter der Oberfläche. Ev ist nicht der Steifemodul Es."))
    return Evaluation(lead, answer, values, tr, notes, {}, {"points": pts, "fits": [(f[1], f[2]) for f in found], "names": ["Ev1", "Ev2"]})


# ---------------------------------------------------------------- pumping tests

def _flow(q: float | None) -> float:
    if not q or q <= 0:
        raise Refusal(t("Förderrate Q eingeben."))
    return q / 1000


def thiem(rows, q: float | None, thick: float | None = None, depth: float | None = None) -> Evaluation:
    """Rows: distance r [m], drawdown s [m] in the steady state. Confined: ``thick`` = thickness of the aquifer; unconfined: ``depth`` = height of the
    undisturbed water level above the aquifer's base, drawdown corrected after Jacob s' = s - s² / 2H."""
    flow = _flow(q)
    if (not thick) == (not depth):
        raise Refusal(t("Entweder die Mächtigkeit M (gespannt) oder die Wasserhöhe H (ungespannt) eingeben."))
    pts = sorted(full_rows(rows, 2, 2))
    if any(r <= 0 or s <= 0 for r, s in pts) or depth and any(s >= depth for _, s in pts):
        raise Refusal(t("Abstände und Absenkungen prüfen."))
    x = np.log([r for r, _ in pts])
    y = np.array([s - s * s / (2 * depth) if depth else s for _, s in pts])
    if np.ptp(x) < 1e-9:
        raise Refusal(t("Mindestens zwei verschiedene Abstände eingeben."))
    m, b = np.polyfit(x, y, 1)
    if m >= 0:
        raise Refusal(t("Die Absenkung muss mit dem Abstand abnehmen."))
    trans = flow / (2 * math.pi * -m)
    k = trans / (thick or depth)
    reach = math.exp(-b / m)
    tr, notes = Trace(), []
    if depth:
        for (r, s), v in zip(pts, y):
            tr.add(f"s' (r = {num(r, 1)} m)", f"{num(s, 3)} − {num(s, 3)}² / (2 · {num(depth)})", float(v), "m", 3)
    tr.add("Δs / Δ ln r", t("Ausgleichsgerade") if len(pts) > 2 else f"({num(y[0], 3)} − {num(y[-1], 3)}) / ln ({num(pts[-1][0], 1)} / {num(pts[0][0], 1)})", float(-m), "m", 4)
    tr.add("T", "Q / (2π · Δs / Δ ln r)", f"{trans:.2e}", "m²/s"), tr.add("kf", f"T / {num(thick or depth)}", f"{k:.2e}", "m/s")
    tr.add("R", t("s = 0 auf der Geraden"), reach, "m", 0)
    if depth and max(s for _, s in pts) > .25 * depth:
        notes.append(t("Absenkung über einem Viertel der Wasserhöhe: Die Näherung nach Dupuit wird ungenau."))
    if len(pts) == 2:
        notes.append(t("Nur zwei Messstellen: Die Streuung ist nicht erkennbar."))
    notes.append(t("Nur Messstellen verwenden, keinen Förderbrunnen: Dort kommt der Eintrittsverlust dazu. Der Beharrungszustand muss erreicht sein."))
    return Evaluation(t("Durchlässigkeitsbeiwert"), f"kf = {k:.1e} m/s", [("T", f"{trans:.2e} m²/s"), ("", f"{num(trans * 86400, 0)} m²/d"), ("kf", f"{k:.2e} m/s"), ("R", f"{num(reach, 0)} m")], tr,
                      notes, {"kf": float(f"{k:.2g}")}, {"points": [(r, float(v)) for (r, _), v in zip(pts, y)], "fit": (float(m), float(b)), "reach": reach})


def theis(trans: float, stor: float, flow: float, r: float, sec) -> np.ndarray:
    """Drawdown [m] after the time [s] at the distance r."""
    from scipy.special import exp1
    return flow / (4 * math.pi * trans) * exp1(r * r * stor / (4 * trans * np.asarray(sec, float)))


def pump(rows, q: float | None, r: float | None, thick: float | None = None) -> Evaluation:
    """Rows: time [min] since the start of pumping, drawdown [m] in an observation well at the distance r. Theis by least squares, Cooper-Jacob as a
    straight line through the points with u < 0.05."""
    from scipy.optimize import least_squares
    flow = _flow(q)
    if not r or r <= 0:
        raise Refusal(t("Abstand der Messstelle vom Brunnen eingeben."))
    pts = sorted(v for v in full_rows(rows, 2, 4) if v[0] > 0)
    if len(pts) < 4 or any(s < 0 for _, s in pts):
        raise Refusal(t("Zeiten und Absenkungen prüfen: mindestens vier Werte nach Pumpbeginn."))
    sec, s = np.array([a * 60 for a, _ in pts]), np.array([b for _, b in pts])
    if s.max() <= 0 or s[-1] <= s[0]:
        raise Refusal(t("Die Absenkung muss mit der Zeit zunehmen."))
    # start: Jacob's line through the later half
    half = len(s) // 2
    m, b = np.polyfit(np.log(sec[half:]), s[half:], 1) if s[-1] > s[half] else np.polyfit(np.log(sec), s, 1)
    t0 = flow / (4 * math.pi * max(m, 1e-6))
    s0 = 2.25 * t0 * math.exp(-b / max(m, 1e-6)) / r ** 2
    s0 = min(max(s0, 1e-7), .5)
    fit = least_squares(lambda v: theis(math.exp(v[0]), math.exp(v[1]), flow, r, sec) - s, [math.log(t0), math.log(s0)], x_scale=[1, 1])
    trans, stor = math.exp(fit.x[0]), math.exp(fit.x[1])
    tr, notes = Trace(), []
    rms = float(np.sqrt((fit.fun ** 2).mean()))
    tr.head(t("Theis, kleinste Fehlerquadrate"))
    tr.add("T", "s = Q / (4π·T) · W(u), u = r²·S / (4·T·t)", f"{trans:.2e}", "m²/s"), tr.add("S", "", f"{stor:.1e}"), tr.add(t("mittlere Abweichung"), "", rms * 100, "cm", 1)
    values = [("T (Theis)", f"{trans:.2e} m²/s"), ("", f"{num(trans * 86400, 0)} m²/d"), ("S (Theis)", f"{stor:.1e}")]
    late = r * r * stor / (4 * trans * sec) < .05
    jacob = None
    if late.sum() >= 3:
        m, b = np.polyfit(np.log10(sec[late]), s[late], 1)
        t_j = 2.303 * flow / (4 * math.pi * m)
        zero = 10 ** (-b / m)
        s_j = 2.25 * t_j * zero / r ** 2
        jacob = (float(m), float(b), float(sec[late].min() / 60))
        tr.head(t("Cooper-Jacob, Punkte mit u < 0,05"))
        tr.add("Δs", t("je Zehnerpotenz der Zeit"), float(m), "m", 3), tr.add("T", "2,303 · Q / (4π · Δs)" if num(.5, 1) == "0,5" else "2.303 · Q / (4π · Δs)", f"{t_j:.2e}", "m²/s")
        tr.add("t0", t("s = 0 auf der Geraden"), zero, "s", 1), tr.add("S", "2,25 · T · t0 / r²" if num(.5, 1) == "0,5" else "2.25 · T · t0 / r²", f"{s_j:.1e}")
        values += [("T (Cooper-Jacob)", f"{t_j:.2e} m²/s"), ("S (Cooper-Jacob)", f"{s_j:.1e}")]
        if abs(t_j / trans - 1) > .25:
            notes.append(t("Theis und Cooper-Jacob weichen um mehr als 25 % ab: Verlauf ansehen, Randeinfluss oder Zusickerung möglich."))
    else:
        notes.append(t("Für Cooper-Jacob reichen die späten Messwerte nicht (u < 0,05)."))
    if rms > .05 * s.max():
        notes.append(t("Die Messwerte folgen der Theis-Kurve nur grob: Randeinfluss, Zusickerung oder freier Grundwasserspiegel prüfen."))
    if stor > .5 or stor < 1e-6:
        notes.append(t("Der Speicherkoeffizient ist nicht plausibel: Abstand, Zeit und Förderrate prüfen."))
    notes.append(t("Voraussetzung: gespannter, weit ausgedehnter Grundwasserleiter, gleichbleibende Förderrate. Bei freiem Grundwasserspiegel nur bei kleiner Absenkung."))
    apply, lead, answer = {}, t("Transmissivität"), f"T = {trans:.1e} m²/s"
    if thick and thick > 0:
        k = trans / thick
        tr.add("kf", f"T / {num(thick)}", f"{k:.2e}", "m/s")
        values.append(("kf", f"{k:.2e} m/s"))
        lead, answer, apply = t("Durchlässigkeitsbeiwert"), f"kf = {k:.1e} m/s", {"kf": float(f"{k:.2g}")}
    x = np.geomspace(pts[0][0], pts[-1][0], 120)
    return Evaluation(lead, answer, values, tr, notes, apply, {"points": pts, "curve": (x.tolist(), theis(trans, stor, flow, r, x * 60).tolist()), "jacob": jacob})


# ---------------------------------------------------------------- slug test

def shape(length: float, radius: float) -> float:
    """Hvorslev's ln term for a filter of length L and radius R in uniform ground; tends to ln(L / R) for long filters."""
    v = length / (2 * radius)
    return math.log(v + math.sqrt(1 + v * v))


def slug(rows, rc: float | None, rw: float | None, length: float | None) -> Evaluation:
    """Rows: time [s], displacement of the water level from rest [m] (sign does not matter). rc: radius of the pipe, rw: radius of the filter with gravel
    pack [mm], length of the filter [m]."""
    if not rc or not rw or not length or min(rc, rw, length) <= 0 or rc > rw:
        raise Refusal(t("Rohrradius, Filterradius und Filterlänge prüfen."))
    pts = sorted((a, abs(b)) for a, b in full_rows(rows, 2, 3) if b)
    if len(pts) < 3 or any(a < 0 for a, _ in pts):
        raise Refusal(t("Mindestens drei Messwerte mit einer Auslenkung ungleich 0 eingeben."))
    x, y = np.array(pts, float).T
    m, b = np.polyfit(x, np.log(y), 1)
    if m >= 0:
        raise Refusal(t("Die Auslenkung muss mit der Zeit abnehmen."))
    r, big = rc / 1000, rw / 1000
    form = shape(length, big)
    k = r * r * form / (2 * length) * -m
    tr, notes = Trace(), []
    tr.add("T0", t("Zeit, in der die Auslenkung auf 37 % sinkt: 1 / (Δ ln h / Δt)"), -1 / m, "s", 1)
    tr.add("ln (L/2R + √(1 + (L/2R)²))", f"L / R = {num(length / big, 0)}", form, "", 3)
    tr.add("kf", f"rc² · ln (…) / (2 · L · T0) = {num(r, 4)}² · {num(form, 3)} / (2 · {num(length)} · {num(-1 / m, 1)})", f"{k:.2e}", "m/s")
    r2 = float(np.corrcoef(x, np.log(y))[0, 1] ** 2)
    tr.add("R²", "", r2, "", 4)
    if r2 < .98:
        notes.append(t("Die Messwerte liegen nicht auf einer Geraden. Beginn (Entleerung der Kiespackung) oder Ende (Messgenauigkeit) aus der Tabelle nehmen."))
    if length / big < 8:
        notes.append(t("Kurzer Filter (L/R unter 8): Der Formfaktor ist unsicher."))
    notes.append(t("Der Versuch prüft nur die nächste Umgebung des Filters. Ein Pumpversuch erfasst einen viel größeren Bereich."))
    return Evaluation(t("Durchlässigkeitsbeiwert"), f"kf = {k:.1e} m/s", [("T0", f"{num(-1 / m, 1)} s"), ("kf", f"{k:.2e} m/s")], tr, notes, {"kf": float(f"{k:.2g}")},
                      {"points": pts, "fit": (float(m), float(b)), "x": "t [s]", "y": "h [m]"})


SPECS = {
    "plate": Spec((("s", "σ0 [MN/m²]", "%.4f"), ("d", "s [mm]", "%.2f")), (("dia", "Plattendurchmesser", "mm", 300.0, 0), ("need_ev2", "Ev2 gefordert", "MN/m²", None, 0),
                                                                           ("ratio", "Ev2/Ev1 höchstens", "", None, 2)), plate),
    "thiem": Spec((("r", "r [m]", "%.2f"), ("s", "s [m]", "%.3f")), (("q", "Förderrate Q", "l/s", None, 3), ("thick", "Mächtigkeit M, gespannt", "m", None, 2),
                                                                      ("depth", "Wasserhöhe H, ungespannt", "m", None, 2)), thiem),
    "pump": Spec((("t", "t [min]", "%.2f"), ("s", "s [m]", "%.3f")), (("q", "Förderrate Q", "l/s", None, 3), ("r", "Abstand r", "m", None, 2), ("thick", "Mächtigkeit M", "m", None, 2)), pump),
    "slug": Spec((("t", "t [s]", "%.1f"), ("h", "h [m]", "%.3f")), (("rc", "Rohrradius", "mm", 25.0, 1), ("rw", "Filterradius", "mm", 60.0, 1), ("length", "Filterlänge", "m", 2.0, 2)), slug),
}
