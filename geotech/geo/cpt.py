"""Cone penetration test: reading GEF files and tables, and the evaluation after Robertson (soil behaviour type, strength, stiffness,
permeability). Depths m, qc MN/m², fs and u2 kN/m². No Streamlit."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np

from geo.calc.trace import WATER, Refusal
from geo.i18n import t
from geo.tables import number, read_rows

PA = 100.0  # kN/m²
# zone: upper limit of Ic, name, colour (Robertson 2009; zones 1, 8 and 9 do not follow from Ic)
ZONES = ((7, 1.31, "Kies bis kiesiger Sand", "#d98b4a"), (6, 2.05, "Sand bis schluffiger Sand", "#e8c477"), (5, 2.60, "schluffiger Sand bis sandiger Schluff", "#cfd3a0"),
         (4, 2.95, "toniger Schluff bis schluffiger Ton", "#8fb996"), (3, 3.60, "schluffiger Ton bis Ton", "#6d9dc5"), (2, 99.0, "organischer Boden, Torf", "#9a7b5f"))
NAMES = {z: name for z, _, name, _ in ZONES}
COLOURS = {z: colour for z, _, _, colour in ZONES}


# ---------------------------------------------------------------- reading

def read(name: str, content: bytes) -> tuple[list[list[float | None]], list[str]]:
    """Rows [depth, qc, fs, u2] and messages."""
    head = content[:4000].decode("latin-1", "replace").upper()
    if "#GEFID" in head or "#COLUMNINFO" in head:
        return read_gef(content.decode("latin-1", "replace"))
    return read_table(read_rows(name, content))


def read_gef(text: str) -> tuple[list[list[float | None]], list[str]]:
    """GEF-CPT: columns by their quantity number (1 length, 2 qc, 3 fs, 6 u2, 11 corrected depth)."""
    parts = re.split(r"(?im)^\s*#EOH\s*=.*$", text, maxsplit=1)
    if len(parts) < 2:
        raise ValueError(t("Die GEF-Datei hat keinen vollständigen Kopf (#EOH fehlt)."))
    columns, units, void, sep, end, start, notes = {}, {}, {}, None, None, 0.0, []
    for line in parts[0].splitlines():
        m = re.match(r"\s*#(\w+)\s*=\s*(.*)$", line)
        if not m:
            continue
        key, value = m.group(1).upper(), m.group(2).strip()
        cells = [c.strip() for c in value.split(",")]
        if key == "COLUMNINFO" and len(cells) >= 4:
            columns.setdefault(int(float(cells[3])), int(cells[0]) - 1)
            units[int(float(cells[3]))] = cells[1].lower()
        elif key == "COLUMNVOID" and len(cells) >= 2:
            void[int(cells[0]) - 1] = float(cells[1])
        elif key == "COLUMNSEPARATOR":
            sep = value.strip() or None
        elif key == "RECORDSEPARATOR":
            end = value.strip() or None
        elif key == "MEASUREMENTVAR" and cells[0] == "13" and len(cells) > 1:
            start = float(cells[1] or 0)
    depth = columns.get(11, columns.get(1))
    if depth is None or 2 not in columns:
        raise ValueError(t("Die GEF-Datei enthält keine Spalten für Tiefe und Spitzenwiderstand."))
    if 11 not in columns:
        notes.append(t("Tiefe = Sondierlänge: Eine Neigungskorrektur ist nicht enthalten."))
    if start:
        notes.append(t("Vorgebohrt bis {z:.2f} m.", z=start))
    factor = {k: 1000.0 if "mpa" in u or "mn" in u else 1.0 for k, u in units.items()}
    out = []
    for line in parts[1].splitlines():
        line = line.replace(end, " ") if end else line
        cells = [c for c in (line.split(sep) if sep else line.split()) if c.strip()]
        try:
            row = [float(c) for c in cells]
        except ValueError:
            continue

        def at(kind):
            i = columns.get(kind)
            return None if i is None or i >= len(row) or i in void and abs(row[i] - void[i]) < 1e-6 else row[i]
        z = at(11) if at(11) is not None else row[columns[1]] if 1 in columns and columns[1] < len(row) else None
        qc = at(2)
        if z is None or qc is None or z <= 0:
            continue
        fs, u2 = at(3), at(6)
        out.append([abs(z), qc * factor[2] / 1000, None if fs is None else fs * factor[3], None if u2 is None else u2 * factor[6]])
    return _tidy(out, notes)


NAMES_IN = {"depth": ("tiefe", "depth", "z", "sondiertiefe", "teufe", "t"), "qc": ("qc", "spitzenwiderstand", "spitzendruck", "cone resistance", "qt"),
            "fs": ("fs", "mantelreibung", "lokale mantelreibung", "sleeve friction"), "u2": ("u2", "u", "porenwasserdruck", "pore pressure")}


def read_table(rows: list[list]) -> tuple[list[list[float | None]], list[str]]:
    """Table with a header (units in brackets, else MN/m² for qc and kN/m² for fs and u2) or plain columns depth, qc, fs, u2."""
    if not rows:
        raise ValueError(t("Die Tabelle ist leer."))
    cols, factor = {}, {"qc": 1.0, "fs": 1.0, "u2": 1.0}
    for i, cell in enumerate(rows[0]):
        text = str(cell or "").lower()
        label = re.sub(r"[\[(].*", "", text).strip()
        for key, names in NAMES_IN.items():
            if label in names and key not in cols:
                cols[key] = i
                mega = bool(re.search(r"mpa|mn/m", text))
                if key == "qc":
                    factor[key] = 1.0 if mega or not re.search(r"kpa|kn/m", text) else .001
                elif key != "depth":
                    factor[key] = 1000.0 if mega else 1.0
    if "depth" in cols and "qc" in cols:
        body = rows[1:]
    else:
        cols, body = {k: i for i, k in enumerate(("depth", "qc", "fs", "u2"))}, rows
    out, notes, bad = [], [], []
    for n, row in enumerate(body, 1 + len(rows) - len(body)):
        def cell(key, _row=row):
            i = cols.get(key)
            return number(_row[i]) if i is not None and i < len(_row) else None
        try:
            z, qc = cell("depth"), cell("qc")
            rest = [None if cell(k) is None else cell(k) * factor[k] for k in ("fs", "u2")]
        except ValueError:
            bad.append(n)
            continue
        if z is None or qc is None or z <= 0:
            if any(str(c or "").strip() for c in row):
                bad.append(n)
            continue
        out.append([z, qc * factor["qc"], *rest])
    if bad:
        notes.append(t("Ohne Tiefe oder Spitzenwiderstand, ausgelassen: Zeile {rows}", rows=", ".join(map(str, bad[:12])) + (" …" if len(bad) > 12 else "")))
    return _tidy(out, notes)


def _tidy(rows, notes):
    if not rows:
        raise ValueError(t("Keine Messwerte gefunden."))
    n = len(rows)
    rows = sorted((r for r in rows if r[1] >= 0), key=lambda r: r[0])
    rows = [r for i, r in enumerate(rows) if not i or r[0] > rows[i - 1][0] + 1e-6]
    if len(rows) < n:
        notes.append(t("{n} Zeilen mit doppelter Tiefe oder negativem Spitzenwiderstand ausgelassen.", n=n - len(rows)))
    if max(r[1] for r in rows) > 150:
        notes.append(t("Der Spitzenwiderstand ist sehr hoch: Einheit prüfen (MN/m² = MPa)."))
    ratio = [r[2] / r[1] / 10 for r in rows if r[2] is not None and r[1] > 0]
    if ratio and not .05 < float(np.median(ratio)) < 15:
        notes.append(t("Das Reibungsverhältnis ist ungewöhnlich: Einheit der Mantelreibung prüfen (kN/m²)."))
    return rows, notes


# ---------------------------------------------------------------- evaluation

@dataclass
class Layer:
    top: float
    bottom: float
    zone: int
    qc: float
    rf: float
    ic: float
    phi: float | None       # sand
    cu: float | None        # clay
    m: float                # constrained modulus [MN/m²]
    kf: float


@dataclass
class Result:
    z: np.ndarray
    qc: np.ndarray
    qt: np.ndarray
    fs: np.ndarray
    u2: np.ndarray | None
    rf: np.ndarray
    ic: np.ndarray
    qtn: np.ndarray
    n: np.ndarray
    zone: np.ndarray
    layers: list[Layer]
    notes: list[str] = field(default_factory=list)


def index(qt, fs, sv, sve):
    """Robertson 2009: Qtn, exponent n and Ic by iteration; stresses in kN/m²."""
    qn = np.maximum(qt - sv, 1.0)
    fr = np.clip(100 * fs / qn, .1, 10.0)
    n = np.ones_like(qn)
    for _ in range(200):
        q = np.maximum(qn / PA * (PA / sve) ** n, 1.0)
        ic = np.sqrt((3.47 - np.log10(q)) ** 2 + (np.log10(fr) + 1.22) ** 2)
        new = np.clip(.381 * ic + .05 * sve / PA - .15, .3, 1.0)
        if np.abs(new - n).max() < 1e-7:
            break
        n = .5 * (n + new)
    return q, n, ic


def zone_of(ic: float) -> int:
    return next(z for z, top, *_ in ZONES if ic < top)


def permeability(ic: float) -> float:
    """m/s, Robertson 2010."""
    return 10 ** (.952 - 3.04 * ic) if ic <= 3.27 else 10 ** (-4.52 - 1.37 * min(ic, 4.0))


def modulus(qt: float, sv: float, qtn: float, ic: float) -> float:
    """Constrained modulus [MN/m²], Robertson 2009."""
    alpha = min(qtn, 8.0) if ic > 2.2 else min(.0188 * 10 ** (.55 * ic + 1.68), 8.0)
    return alpha * (qt - sv) / 1000


def evaluate(rows, water: float | None, nkt: float = 16.0, area: float = .8, thin: float = .5) -> Result:
    """``rows`` [depth, qc, fs, u2]; ``area``: net area ratio of the cone; ``thin``: thinnest layer that is kept [m]."""
    rows = [r for r in rows if r[2] is not None]
    if len(rows) < 5:
        raise Refusal(t("Für die Auswertung braucht es Spitzenwiderstand und Mantelreibung (mindestens fünf Tiefen)."))
    if not 5 <= nkt <= 30 or not .3 < area <= 1 or thin <= 0:
        raise Refusal(t("Nkt (5 bis 30), Flächenverhältnis (0,3 bis 1) und Mindestdicke prüfen."))
    z, qc, fs = (np.array([r[i] for r in rows], float) for i in (0, 1, 2))
    have_u = all(r[3] is not None for r in rows)
    u2 = np.array([r[3] for r in rows], float) if have_u else None
    u0 = np.maximum(z - water, 0) * WATER if water is not None else np.zeros_like(z)
    qt = qc * 1000 + (u2 if have_u else u0) * (1 - area)
    fs = np.maximum(fs, .01)
    rf = 100 * fs / np.maximum(qt, 1)
    # unit weight after Robertson and Cabal 2010, summed up from the ground level
    gamma = np.clip((.27 * np.log10(np.clip(rf, .1, 10)) + .36 * np.log10(np.maximum(qt, 10) / PA) + 1.236) * WATER, 11, 23)
    sv = np.cumsum(gamma * np.diff(z, prepend=0.0))
    sve = np.maximum(sv - u0, 1.0)
    qtn, n, ic = index(qt, fs, sv, sve)
    zone = np.array([zone_of(v) for v in ic])
    layers = []
    for a, b in _group(z, ic, thin):
        lim_top = 0.0 if a == 0 else (z[a] + z[a - 1]) / 2
        lim_bot = float(z[b - 1]) if b == len(z) else (z[b] + z[b - 1]) / 2
        mean_ic = float(np.mean(ic[a:b]))
        zn, mid_qt, mid_sv, q = zone_of(mean_ic), float(np.mean(qt[a:b])), float(np.mean(sv[a:b])), float(np.mean(qtn[a:b]))
        layers.append(Layer(float(lim_top), float(lim_bot), zn, float(np.mean(qc[a:b])), float(np.mean(rf[a:b])), mean_ic,
                            17.6 + 11 * math.log10(max(q, 1)) if zn in (6, 7) else None, max(mid_qt - mid_sv, 0) / nkt if zn in (2, 3, 4) else None,
                            modulus(mid_qt, mid_sv, q, mean_ic), permeability(mean_ic)))
    notes = []
    if not have_u:
        notes.append(t("Ohne u2: Der Spitzenwiderstand ist mit dem hydrostatischen Wasserdruck korrigiert. In weichem Ton wird cu dadurch ungenau."))
    notes += [t("Der Bodenverhaltenstyp beschreibt, wie sich der Boden an der Sonde verhält. Er ist keine Bodenart nach DIN 4022 und ersetzt keine Bohrung."),
              t("φ', cu, Steifemodul und kf sind Korrelationen (Robertson, Kulhawy und Mayne) und Näherungen. Der kf-Wert trifft nur die Zehnerpotenz.")]
    return Result(z, qc, qt, fs, u2, rf, ic, qtn, n, zone, layers, notes)


def _group(z, ic, thin: float) -> list[tuple[int, int]]:
    """Runs of the same zone; the thinnest run joins the neighbour with the closer Ic until all are at least ``thin`` thick."""
    zones = [zone_of(v) for v in ic]
    cut = [0] + [i for i in range(1, len(z)) if zones[i] != zones[i - 1]] + [len(z)]
    runs = [[a, b] for a, b in zip(cut, cut[1:])]
    edge = np.concatenate([[0.0], (z[1:] + z[:-1]) / 2, [z[-1]]])
    total = np.concatenate([[0.0], np.cumsum(ic)])

    def mean(r):
        return (total[r[1]] - total[r[0]]) / (r[1] - r[0])
    while len(runs) > 1:
        thick = [edge[b] - edge[a] for a, b in runs]
        i = int(np.argmin(thick))
        same = next((j for j in range(len(runs) - 1) if zone_of(mean(runs[j])) == zone_of(mean(runs[j + 1]))), None)
        if same is not None:
            runs[same][1] = runs.pop(same + 1)[1]
            continue
        if thick[i] >= thin - 1e-9:
            break
        near = [j for j in (i - 1, i + 1) if 0 <= j < len(runs)]
        j = min(near, key=lambda k: abs(mean(runs[k]) - mean(runs[i])))
        a, b = min(i, j), max(i, j)
        runs[a][1] = runs.pop(b)[1]
    return [tuple(r) for r in runs]


def means(rows, layers) -> list[tuple[object, float, int]]:
    """Mean qc per unit: ``layers`` = (unit, top, bottom) in depths of the sounding. Units without readings are left out."""
    out: dict[int, list] = {}
    for unit, a, b in layers:
        part = [r[1] for r in rows if a < r[0] <= b]
        if part:
            out.setdefault(id(unit), [unit, []])[1].extend(part)
    return [(u, sum(v) / len(v), len(v)) for u, v in out.values()]
