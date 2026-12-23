"""Readings over time: water levels, settlements and other values with limits, rate and forecast. No Streamlit."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

from geo.calc.trace import Refusal, Trace
from geo.i18n import num, t
from geo.tables import number, read_rows

# key -> name, unit, digits, does a larger value mean "worse"; levels below ground are drawn downwards
KINDS = {"water": ("Grundwasser unter GOK", "m", 2), "level": ("Grundwasserstand", "m NHN", 2), "settlement": ("Setzung", "mm", 1), "horizontal": ("Horizontalverschiebung", "mm", 1),
         "force": ("Ankerkraft", "kN", 0), "flow": ("Fördermenge", "l/s", 2), "other": ("Sonstiger Messwert", "", 2)}
DOWN = ("water", "settlement")
FORMATS = ("%Y-%m-%d", "%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%d.%m.%Y", "%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S", "%d.%m.%y", "%d.%m.%y %H:%M")


def when(text) -> datetime | None:
    """A date with or without time, German or ISO; None when it cannot be read."""
    if isinstance(text, datetime):
        return text
    s = re.sub(r"\s+", " ", str(text or "").strip())
    for f in FORMATS:
        try:
            return datetime.strptime(s, f)
        except ValueError:
            continue
    return None


def iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%d") if (d.hour, d.minute, d.second) == (0, 0, 0) else d.strftime("%Y-%m-%dT%H:%M")


def read(name: str, content: bytes) -> tuple[list[list], list[str]]:
    """Rows [date, value] of a logger file: the first column that is a date, the first number after it. A separate column for the time is joined."""
    out, bad = [], 0
    for row in read_rows(name, content):
        cells = [c for c in row if c is not None and str(c).strip()]
        i = next((i for i, c in enumerate(cells) if when(c)), None)
        if i is None:
            bad += bool(out)
            continue
        d, rest = when(cells[i]), cells[i + 1:]
        if rest and re.fullmatch(r"\d{1,2}:\d{2}(:\d{2})?", str(rest[0]).strip()):
            h, m = str(rest[0]).split(":")[:2]
            d, rest = d.replace(hour=int(h) % 24, minute=int(m)), rest[1:]
        try:
            value = number(rest[0]) if rest else None
        except ValueError:
            value = None
        if value is None:
            bad += 1
            continue
        out.append([iso(d), value])
    if not out:
        raise ValueError(t("Keine Zeilen mit Datum und Messwert gefunden."))
    out.sort()
    return out, [t("{n} Zeilen ohne Datum oder Messwert ausgelassen.", n=bad)] if bad else []


def thin(rows: list, most: int = 1500) -> list:
    """Long logger files: the smallest and largest value of every interval stay."""
    if len(rows) <= most:
        return rows
    out = []
    for part in np.array_split(np.arange(len(rows)), most // 2):
        lo, hi = min(part, key=lambda i: rows[i][1]), max(part, key=lambda i: rows[i][1])
        out += [rows[i] for i in sorted({int(lo), int(hi)})]
    return out


@dataclass
class Evaluation:
    lead: str
    answer: str
    values: list[tuple[str, str]]
    trace: Trace
    notes: list[str]
    points: list[tuple[datetime, float]]
    forecast: tuple[list[float], list[float]] | None = None     # days since the first reading, value
    level: int = 0                                              # 0 fine, 1 warning, 2 alarm
    checks: list = field(default_factory=list)


def evaluate(kind: str, rows: list[list], warn: float | None = None, alarm: float | None = None) -> Evaluation:
    pts = sorted((when(a), float(b)) for a, b in rows if when(a) and b is not None)
    if len(pts) < 2:
        raise Refusal(t("Mindestens zwei Ablesungen mit Datum eingeben."))
    _, unit, digits = KINDS[kind]
    x = np.array([(d - pts[0][0]).total_seconds() / 86400 for d, _ in pts])
    y = np.array([v for _, v in pts])
    if x[-1] <= 0:
        raise Refusal(t("Die Ablesungen brauchen verschiedene Zeitpunkte."))
    tr, notes = Trace(), []

    def show(v):
        return f"{num(v, digits)} {unit}".strip()

    def day(d):
        return d.strftime("%d.%m.%Y")
    lo, hi = int(np.argmin(y)), int(np.argmax(y))
    values = [(t("letzter Wert"), f"{show(y[-1])} ({day(pts[-1][0])})"), (t("kleinster Wert"), f"{show(y[lo])} ({day(pts[lo][0])})"), (t("größter Wert"), f"{show(y[hi])} ({day(pts[hi][0])})"),
              (t("Mittelwert, zeitlich gewichtet"), show(float(np.trapezoid(y, x) / x[-1])))]
    tr.add(t("Ablesungen"), f"{day(pts[0][0])} – {day(pts[-1][0])}", str(len(pts)))
    span = x[-1] - x
    part = span <= max(30.0, 0)
    if part.sum() < 2:
        part = np.arange(len(x)) >= len(x) - 2
    dt = x[part][-1] - x[part][0]
    if dt > 0:
        rate = (y[part][-1] - y[part][0]) / dt * 30
        values.append((t("Änderung zuletzt"), f"{'+' if rate > 0 else ''}{num(rate, max(digits, 1))} {unit} {t('je 30 Tage')}"))
        tr.add(t("Änderung zuletzt"), t("aus den letzten {n:.0f} Tagen", n=dt), rate, f"{unit} / 30 d", max(digits, 2))
    forecast = None
    if kind == "settlement":
        forecast = _hyperbola(x, y, tr, values, notes)
    level = 0
    worse = (lambda v, lim: v <= lim) if kind == "water" else (lambda v, lim: abs(v) >= abs(lim)) if kind != "level" else (lambda v, lim: v >= lim)
    for lim, n in ((warn, 1), (alarm, 2)):
        if lim is not None and worse(y[-1], lim):
            level = n
    if any(lim is not None and any(worse(v, lim) for v in y) for lim in (warn, alarm)) and not level:
        notes.append(t("Ein Grenzwert war zeitweise überschritten, beim letzten Wert nicht mehr."))
    if level:
        notes.insert(0, t("Alarmwert erreicht.") if level == 2 else t("Warnwert erreicht."))
    if kind in ("water", "level"):
        notes.append(t("Der höchste gemessene Stand ist nicht der Bemessungswasserstand. Dafür braucht es lange Messreihen von Nachbarmessstellen."))
    return Evaluation(t("letzter Wert"), show(y[-1]), values, tr, notes, pts, forecast, level)


def _hyperbola(x, y, tr, values, notes):
    """Final settlement: t / s = a + b t through the later half of the readings, s_end = 1 / b, counted from the first reading."""
    s, d = y - y[0], x
    use = (d > 0) & (np.abs(s) > 1e-9)
    use &= d >= d[-1] / 3
    if use.sum() < 4:
        notes.append(t("Für eine Prognose der Endsetzung reichen die Ablesungen noch nicht (mindestens vier im späteren Teil)."))
        return None
    b, a = np.polyfit(d[use], d[use] / s[use], 1)
    r2 = float(np.corrcoef(d[use], d[use] / s[use])[0, 1] ** 2)
    if b <= 0 or a <= 0 or r2 < .9:
        notes.append(t("Die Setzung klingt noch nicht hyperbolisch ab: keine Prognose der Endsetzung."))
        return None
    end = 1 / b
    done = s[-1] / end * 100
    tr.head(t("Endsetzung nach dem Hyperbelverfahren"))
    tr.add("t / s = a + b · t", t("Ausgleichsgerade ab dem ersten Drittel, R² = {r}", r=num(r2, 3)), f"a = {a:.3g}, b = {b:.3g}"), tr.add("s_∞", "s0 + 1 / b", float(y[0] + end), "mm", 1)
    tr.add(t("bisher eingetreten"), "", float(done), "%", 0)
    values += [(t("Endsetzung, Prognose"), f"{num(float(y[0] + end), 1)} mm"), (t("bisher eingetreten"), f"{num(float(done), 0)} %")]
    notes.append(t("Die Prognose gilt nur, wenn seit der ersten Ablesung keine Last dazukommt. Kriechen ist nicht erfasst."))
    far = np.linspace(0, 2 * d[-1], 80)
    return far.tolist(), (y[0] + far / (a + b * far)).tolist()


def highest(rows: list[list]) -> tuple[str, float] | None:
    """Highest level of a series of depths below ground: date and depth."""
    pts = [(iso(when(a)), float(b)) for a, b in rows if when(a) and b is not None and math.isfinite(b)]
    return min(pts, key=lambda v: v[1]) if pts else None
