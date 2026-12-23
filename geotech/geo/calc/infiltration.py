"""Infiltration of rain water: trough, trench (Rigole), shaft and area, after DWA-A 138 (2005, unsaturated soil kf/2) and DWA-A 138-1
(2024, infiltration rate ki = kf · f_Ort · f_Methode). The text of the new standard was not at hand: its formulas and factors are taken
from published design reports and reproduce their results. No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from geo.calc.trace import Check, Refusal, Trace
from geo.i18n import num, t

DURATIONS = (5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, 360, 540, 720, 1080, 1440, 2880, 4320)  # min, as in KOSTRA
# DWA-A 138-1: factor of the method by which kf was found (secondary sources, see the module text)
METHODS = {"grading": ("Sieblinie", .1), "lab": ("Durchlässigkeitsversuch im Labor", .7), "small": ("kleinflächiger Feldversuch", .8),
           "large": ("großflächiger Feldversuch", 1.0)}
KINDS = {"trough": "Mulde", "trench": "Rigole", "shaft": "Schacht", "area": "Fläche"}


@dataclass
class Rate:
    """What the soil takes in per m²: ``ki`` [m/s]. With ``old`` the trench counts half of its side walls, as in the 2005 edition."""
    ki: float
    old: bool


@dataclass
class Row:
    duration: float   # min
    rain: float       # l/(s ha)
    size: float       # governing quantity of the kind


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    lead: str
    answer: str
    rows: list[Row]
    values: list[tuple[str, str]]
    figure: dict = field(default_factory=dict)


def rate(kf: float, old: bool, f_place: float = 1.0, f_method: float = 1.0) -> Rate:
    return Rate(kf / 2 if old else kf * f_place * f_method, old)


def trough_volume(au: float, area: float, ki: float, d: float, r: float, fz: float) -> float:
    """Storage volume [m³] of a trough of given mean infiltration area [m²]; rain falls on the trough too."""
    return ((au + area) * 1e-7 * r - area * ki) * d * 60 * fz


def trough_area(au: float, depth: float, ki: float, d: float, r: float, fz: float, rain_on_it: bool = True) -> float:
    """Area [m²] at which the water stands ``depth`` [m] deep; infinite when the rain on the trough itself is too much."""
    rest = depth / (d * 60 * fz) + ki - (r * 1e-7 if rain_on_it else 0)
    return au * 1e-7 * r / rest if rest > 0 else math.inf


def storage(b: float, h: float, s: float, di: float = 0.0, da: float = 0.0, pipes: int = 0) -> float:
    """Mean storage coefficient of a trench with pipes (inner and outer diameter in m)."""
    return s / (b * h) * (b * h + pipes * math.pi / 4 * (di ** 2 / s - da ** 2))


def trench_length(au: float, b: float, h: float, s: float, r8: Rate, d: float, r: float, fz: float, drain: float = 0.0) -> float:
    """Length [m] of a trench. ``drain``: throttled outflow [m³/s]."""
    side, base = (h / 2, 0.0) if r8.old else (h, b * h * r8.ki)  # 138-1 also counts the two end faces
    return max(0.0, (au * 1e-7 * r - base - drain) / (b * h * s / (d * 60 * fz) + (b + side) * r8.ki))


def shaft_depth(au: float, di: float, da: float, ki: float, d: float, r: float, fz: float) -> float:
    """Water depth [m] above the base of a shaft."""
    return max(0.0, (au * 1e-7 * r - math.pi * da ** 2 / 4 * ki) / (di ** 2 * math.pi / (4 * d * 60 * fz) + da * math.pi * ki / 2))


def _rain(rain: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out = sorted((d, r) for d, r in rain if d and r)
    if len(out) < 3:
        raise Refusal(t("Regenspenden für mindestens drei Dauerstufen eingeben (KOSTRA-DWD, passende Wiederkehrzeit)."))
    if any(b[1] >= a[1] for a, b in zip(out, out[1:])):
        raise Refusal(t("Die Regenspende muss mit der Dauer abnehmen."))
    return out


def hours(value: float) -> str:
    return num(value, 1) if value < 1000 else "> 1000"


def design(kind: str, rain: list[tuple[float, float]], au: float, kf: float, r8: Rate, fz: float = 1.2, area: float | None = None,
           z_max: float = .3, b: float = 1.0, h: float = 1.0, s: float = .35, di: float = 0.0, da: float = 0.0, pipes: int = 0, depth: float | None = None,
           ground_water: float | None = None, bottom: float = 0.0, t_max: float = 24.0) -> Result:
    """``ground_water``: depth of the mean highest groundwater, ``bottom``: depth of the infiltration base, both below ground."""
    rain = _rain(rain)
    if au <= 0 or kf <= 0 or not 1.0 <= fz <= 2.0:
        raise Refusal(t("Angeschlossene Fläche, kf-Wert und Zuschlagsfaktor prüfen."))
    tr, notes, checks, values = Trace(), [], [], []
    ki = r8.ki
    tr.head(t("Versickerungsrate"))
    tr.add("kf / 2" if r8.old else "ki = kf · f_Ort · f_Methode", f"kf = {kf:.1e} m/s", f"{ki:.2e} m/s")
    tr.head(t("Maßgebende Regendauer"))
    figure: dict = {"kind": kind, "bottom": bottom, "gw": ground_water}
    if kind == "trough":
        if area is None or area <= 0 or z_max <= 0:
            raise Refusal(t("Mittlere Versickerungsfläche und zulässige Einstauhöhe eingeben."))
        rows = [Row(d, r, trough_volume(au, area, ki, d, r, fz)) for d, r in rain]
        top = max(rows, key=lambda v: v.size)
        vol = max(top.size, 0.0)
        z = vol / area
        te = z / ki / 3600
        tr.add("V", f"(({num(au, 0)} + {num(area, 1)}) · 10⁻⁷ · {num(top.rain, 1)} − {num(area, 1)} · {ki:.2e}) · {num(top.duration, 0)} · 60 · {num(fz)}", vol, "m³")
        tr.add("z", "V / A_S", z, "m"), tr.add("t_E", f"z / {ki:.1e}", te, "h", 1)
        needed = max(trough_area(au, z_max, ki, d, r, fz) for d, r in rain)
        tr.add(t("erforderliche Fläche"), f"z = {num(z_max)} m", needed if math.isfinite(needed) else "∞", "m²", 1)
        checks.append(Check(t("Einstauhöhe"), z / z_max, f"{num(z)} ≤ {num(z_max)} m")), checks.append(Check(t("Entleerungszeit"), te / t_max, f"{hours(te)} ≤ {num(t_max, 0)} h"))
        lead, answer = t("Speichervolumen der Mulde"), f"V = {num(vol, 1)} m³, z = {num(z)} m"
        values += [("V", f"{num(vol, 1)} m³"), ("z", f"{num(z)} m"), ("t_E", f"{hours(te)} h"), (f"A_S ({t('für')} z = {num(z_max)} m)", f"{num(needed, 0)} m²" if math.isfinite(needed) else "∞")]
        figure.update(size=(area, z), unit="V [m³]")
        notes.append(t("Der Nachweis der Entleerungszeit gilt für ein häufiges Ereignis (n = 1/a). Mit den Regenspenden eines seltenen Ereignisses liegt er auf der sicheren Seite."))
    elif kind == "trench":
        if min(b, h) <= 0 or not 0 < s <= 1:
            raise Refusal(t("Breite, Höhe und Speicherkoeffizient der Rigole prüfen."))
        if pipes and not 0 < di < da < min(b, h):
            raise Refusal(t("Rohrdurchmesser prüfen."))
        mean = storage(b, h, s, di, da, pipes)
        tr.add("s_RR", f"{num(s)}, {pipes} × DN {num(di * 1000, 0)}" if pipes else t("ohne Rohr"), mean, "", 3)
        rows = [Row(d, r, trench_length(au, b, h, mean, r8, d, r, fz)) for d, r in rain]
        top = max(rows, key=lambda v: v.size)
        vol = top.size * b * h * mean
        side = "h/2" if r8.old else "h"
        tr.add("L", (t("D = {d:.0f} min, r = {r:.1f} l/(s·ha), Sohle und Seitenwände (b + {side})", d=top.duration, r=top.rain, side=side)), top.size, "m", 1)
        tr.add("V", f"{num(top.size, 1)} · {num(b)} · {num(h)} · {num(mean, 3)}", vol, "m³", 1)
        te = h * mean * b / ((b + (h / 2 if r8.old else h)) * ki) / 3600
        tr.add("t_E", t("Speicher je Meter durch die Versickerung bei vollem Einstau"), te, "h", 1)
        lead, answer = t("Länge der Rigole"), f"L = {num(top.size, 1)} m, V = {num(vol, 1)} m³"
        values += [("L", f"{num(top.size, 1)} m"), ("V", f"{num(vol, 1)} m³"), ("s_RR", num(mean, 3)), ("t_E", f"{hours(te)} h")]
        checks.append(Check(t("Entleerungszeit"), te / t_max, f"{hours(te)} ≤ {num(t_max, 0)} h"))
        figure.update(size=(b, h, top.size), unit="L [m]")
    elif kind == "shaft":
        if not 0 < di <= da:
            raise Refusal(t("Schachtdurchmesser prüfen."))
        rows = [Row(d, r, shaft_depth(au, di, da, ki, d, r, fz)) for d, r in rain]
        top = max(rows, key=lambda v: v.size)
        z = top.size
        tr.add("z", t("D = {d:.0f} min, r = {r:.1f} l/(s·ha), Sohle und halbe Wandfläche", d=top.duration, r=top.rain), z, "m")
        lead, answer = t("Einstauhöhe im Schacht"), f"z = {num(z)} m"
        values += [("z", f"{num(z)} m"), ("V", f"{num(z * math.pi * di ** 2 / 4, 1)} m³")]
        if depth:
            checks.append(Check(t("Einstauhöhe"), z / depth, f"{num(z)} ≤ {num(depth)} m"))
        if not r8.old:
            notes.append(t("Schacht: ki sinngemäß in die Formel von 2005 eingesetzt. Für diese Form ist die neue Ausgabe nicht verglichen."))
        notes.append(t("Schachtversickerung braucht eine Vorbehandlung und ist wasserrechtlich oft nur als Ausnahme zulässig."))
        figure.update(size=(di, da, z, depth or z), unit="z [m]")
    else:
        rows = [Row(d, r, au / (ki * 1e7 / r - 1) if ki * 1e7 > r else math.inf) for d, r in rain]
        top = rows[0] if math.isinf(rows[0].size) else max(rows, key=lambda v: v.size)
        if math.isinf(top.size):
            d_ok = next((d for d, r in rain if ki * 1e7 > r), None)
            raise Refusal(t("Der Regen ist stärker als die Versickerungsrate: Flächenversickerung ohne Speicher ist nicht möglich.")
                          + (t(" Erst ab {d:.0f} min Dauer nimmt der Boden den Regen auf.", d=d_ok) if d_ok else ""))
        tr.add("A_S", f"{num(au, 0)} / ({ki:.1e} · 10⁷ / {num(top.rain, 1)} − 1)", top.size, "m²", 1)
        lead, answer = t("Versickerungsfläche"), f"A_S = {num(top.size, 0)} m²"
        values.append(("A_S", f"{num(top.size, 1)} m²"))
        if area:
            checks.append(Check(t("Versickerungsfläche"), top.size / area, f"{num(top.size, 0)} ≤ {num(area, 0)} m²"))
        figure.update(size=(area or top.size,), unit="A_S [m²]")
    values.insert(0, (t("Regendauer D"), f"{num(top.duration, 0)} min"))
    if top is rows[0] or top is rows[-1]:
        notes.append(t("Die maßgebende Dauer liegt am Rand der Regentabelle: weitere Dauerstufen eingeben."))
    if ground_water is not None:
        gap = ground_water - bottom
        checks.append(Check(t("Abstand zum Grundwasser"), 1.0 / gap if gap > 0 else 99.0, t("{a:.2f} m, gefordert mindestens 1,00 m", a=gap)))
    else:
        notes.append(t("Ohne Grundwasser gerechnet: Der Abstand zum mittleren höchsten Grundwasserstand ist nicht geprüft."))
    if not 1e-6 <= kf <= 1e-3:
        checks.append(Check(t("Durchlässigkeit des Bodens"), 99.0, t("kf = {v} m/s liegt außerhalb von 10⁻⁶ bis 10⁻³ m/s", v=f"{kf:.1e}")))
    if not r8.old:
        notes.append(t("Formeln und Beiwerte der Ausgabe 2024 stammen aus veröffentlichten Bemessungen, nicht aus dem Normtext: vor der Verwendung mit DWA-A 138-1 abgleichen."))
    notes.append(t("Regenspenden für den Ort und die geforderte Wiederkehrzeit aus KOSTRA-DWD eintragen. Behandlung des Regenwassers (DWA-A 102, DWA-M 153) ist nicht geprüft."))
    figure["rows"] = [(v.duration, v.rain, v.size) for v in rows]
    figure["top"] = top.duration
    return Result(checks, tr, notes, lead, answer, rows, values, figure)
