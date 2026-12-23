"""Reading raw survey data: tables (CSV, Excel, pasted cells) and layer lists as text. Every row that cannot be used
is reported with its reason; nothing is dropped or guessed silently. No Streamlit."""
from __future__ import annotations

import csv
import io
import re
import warnings

from geo import soils
from geo.i18n import EN, language, t
from geo.model import HOLE_KINDS, Hole, Layer, Project, Water, new_id

COLUMNS = {
    "hole": ("bohrung", "aufschluss", "name", "bohrungsname", "borehole", "hole", "id"),
    "x": ("x", "rechtswert", "ostwert", "easting", "e", "ost"),
    "y": ("y", "hochwert", "nordwert", "northing", "n", "nord"),
    "z": ("z", "ansatzhöhe", "ansatzhoehe", "höhe", "hoehe", "gok", "mnhn", "m nhn", "elevation", "level", "ground level"),
    "kind": ("art", "typ", "type", "kind"),
    "top": ("von", "ok", "oberkante", "from", "top"),
    "bottom": ("bis", "uk", "unterkante", "tiefe", "to", "bottom", "base", "depth"),
    "text": ("beschreibung", "bodenart", "benennung", "description", "text", "soil"),
    "code": ("kurzzeichen", "code", "kurzform", "petrographie", "short form", "symbol"),
    "state": ("konsistenz", "lagerungsdichte", "zustand", "lagerung", "state", "consistency", "density"),
    "group": ("bodengruppe", "gruppe", "din 18196", "group", "soil group"),
    "colour": ("farbe", "colour", "color"),
    "lime": ("kalk", "kalkgehalt", "lime"),
    "water": ("grundwasser", "gw", "wasser", "wasserstand", "ruhewasser", "groundwater", "water"),
    "date": ("datum", "date"),
}
TEMPLATE = """Bohrung;Art;Rechtswert;Hochwert;Ansatzhöhe;Datum;Grundwasser;von;bis;Beschreibung;Kurzzeichen;Zustand;Bodengruppe;Farbe;Kalk
BK1;BK;500000,00;5700000,00;52,40;2026-03-02;3,10;0,00;0,40;Mutterboden;Mu;;;dunkelbraun;
BK1;BK;500000,00;5700000,00;52,40;2026-03-02;3,10;0,40;2,80;Feinsand, schwach schluffig;fS,u';mitteldicht;SU;braun;o
BK1;BK;500000,00;5700000,00;52,40;2026-03-02;3,10;2,80;6,50;Ton, schluffig;T,u;steif;TL;grau;+
"""
TEMPLATE_EN = """Borehole;Type;Easting;Northing;Ground level;Date;Groundwater;From;To;Description;Short form;State;Soil group;Colour;Lime
BK1;BK;500000.00;5700000.00;52.40;2026-03-02;3.10;0.00;0.40;Topsoil;Mu;;;dark brown;
BK1;BK;500000.00;5700000.00;52.40;2026-03-02;3.10;0.40;2.80;Fine sand, slightly silty;fS,u';medium dense;SU;brown;o
BK1;BK;500000.00;5700000.00;52.40;2026-03-02;3.10;2.80;6.50;Clay, silty;T,u;stiff;TL;grey;+
"""


def template() -> str:
    return TEMPLATE if language() == "de" else TEMPLATE_EN


def number(value) -> float | None:
    """A number with decimal comma or point. None for an empty cell; ValueError for text or an ambiguous number."""
    if value is None or isinstance(value, float) and value != value:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    s = str(value).strip().replace("\u00a0", "").replace(" ", "").replace("−", "-")
    s = re.sub(r"(mNHN|mNN|müNN|m)$", "", s)
    if s in ("", "-", "–"):
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)", s):
        raise ValueError(str(value))
    return float(s)


def read_rows(name: str, content: bytes) -> list[list]:
    """The cells of a CSV or Excel file (first sheet)."""
    if name.lower().endswith((".xlsx", ".xlsm")):
        import openpyxl
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ws = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True).worksheets[0]
                return [list(r) for r in ws.iter_rows(values_only=True)]
        except Exception as e:
            raise ValueError(t("Die Excel-Datei lässt sich nicht lesen.")) from e
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return text_rows(content.decode(enc))
        except UnicodeDecodeError:
            continue
    raise ValueError(t("Die Datei lässt sich nicht lesen."))


def text_rows(text: str) -> list[list]:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []
    sep = max("\t;", key=lambda c: lines[0].count(c))
    if not lines[0].count(sep):
        sep = ","
    return list(csv.reader(lines, delimiter=sep))


def header(row: list) -> dict[str, int]:
    out = {}
    for i, cell in enumerate(row):
        label = re.sub(r"\s*[\[(].*?[\])]\s*", "", str(cell or "")).strip().lower()
        for key, names in COLUMNS.items():
            if label in names and key not in out:
                out[key] = i
    return out


def _state(value: str) -> str:
    v = value.strip().lower()
    return next((s for s in soils.STATES if v in (s, EN[s])), "")


def read_table(rows: list[list], taken: list[Hole] = ()) -> tuple[list[Hole], list[str]]:
    """Boreholes from a table with one row per layer and the messages about rows that were left out."""
    if not rows:
        return [], [t("Die Tabelle ist leer.")]
    cols = header(rows[0])
    missing = [n for k, n in (("hole", t("Bohrung")), ("bottom", t("bis"))) if k not in cols]
    if "text" not in cols and "code" not in cols:
        missing.append(t("Beschreibung") + " / " + t("Kurzzeichen"))
    if missing:
        return [], [t("Spalten fehlen in der Kopfzeile: {cols}", cols=", ".join(missing))]
    holes: dict[str, Hole] = {}
    broken: set[str] = set()
    notes: list[str] = []
    ids = {h.id for h in taken}
    for n, row in enumerate(rows[1:], 2):
        def cell(key, _row=row):
            i = cols.get(key)
            return "" if i is None or i >= len(_row) or _row[i] is None else _row[i]
        name = str(cell("hole")).strip()
        if not any(str(c or "").strip() for c in row):
            continue
        if not name:
            notes.append(t("Zeile {n}: ohne Bohrungsname, ausgelassen.", n=n))
            continue
        nums, bad = {}, []
        for key in ("x", "y", "z", "top", "bottom", "water"):
            try:
                nums[key] = number(cell(key))
            except ValueError:
                nums[key] = None
                bad.append(f"{key} = {cell(key)}")
        if name not in holes:
            kind = str(cell("kind")).strip().upper()
            hid = new_id("h", ids)
            ids.add(hid)
            holes[name] = Hole(hid, name, kind if kind in HOLE_KINDS and kind not in ("DPH", "DPL", "CPT") else "BK",
                               nums["x"], nums["y"], nums["z"], str(cell("date")).strip()[:10])
        h = holes[name]
        for key in ("x", "y", "z"):
            if getattr(h, key) is None:
                setattr(h, key, nums[key])
            elif nums[key] is not None and abs(nums[key] - getattr(h, key)) > 0.005:
                notes.append(t("Zeile {n}: {key} von {name} weicht von der ersten Angabe ab, erste Angabe gilt.",
                               n=n, key=key, name=name))
        if nums["water"] is not None and not h.water:
            h.water.append(Water(nums["water"], "ruhe", h.date))
            h.water_status = "ja"
        if bad:
            notes.append(t("Zeile {n}: keine Zahl: {bad}", n=n, bad="; ".join(bad)))
        bottom = nums["bottom"]
        if bottom is None:
            notes.append(t("Zeile {n}: Unterkante (bis) fehlt, Schicht ausgelassen.", n=n))
            broken.add(name)
            continue
        last = h.layers[-1].bottom if h.layers else 0.0
        if bottom <= last:
            notes.append(t("Zeile {n}: {name} bis {b:.2f} m liegt nicht unter {a:.2f} m, Schicht ausgelassen.",
                           n=n, name=name, b=bottom, a=last))
            broken.add(name)
            continue
        if nums["top"] is not None and abs(nums["top"] - last) > 0.005:
            notes.append(t("Zeile {n}: {name} hat zwischen {a:.2f} m und {b:.2f} m eine Lücke oder Überschneidung; "
                           "die Schicht beginnt bei {a:.2f} m.", n=n, name=name, a=last, b=nums["top"]))
        state = _state(str(cell("state")))
        if str(cell("state")).strip() and not state:
            notes.append(t("Zeile {n}: Zustand „{state}“ nicht erkannt.", n=n, state=cell("state")))
        h.layers.append(Layer(bottom, str(cell("text")).strip(), str(cell("code")).strip(), state,
                              str(cell("group")).strip().replace("GU_", "GU*"), str(cell("colour")).strip(),
                              str(cell("lime")).strip()))
    if broken:
        notes.append(t("Bitte prüfen: {names}", names=", ".join(sorted(broken))))
    return [h for h in holes.values()], notes


_LINE = re.compile(r"^\s*(?:(\d+(?:[.,]\d+)?)\s*(?:m)?\s*(?:-|–|—|bis|to)\s*)?(?:bis\s*)?(\d+(?:[.,]\d+)?)\s*m?\s*[:;\t ]\s*"
                   r"(\D.*)$", re.I)


def read_layers(text: str) -> tuple[list[Layer], list[str]]:
    """Layers from a pasted list, one per line: "0,00 - 0,40 m Mutterboden" or "0,40 Mutterboden, braun"."""
    layers, notes = [], []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        m = _LINE.match(line)
        if not m:
            notes.append(t("Zeile {n}: keine Tiefe mit Bodenart erkannt: {line}", n=n, line=line.strip()[:60]))
            continue
        top, bottom = number(m.group(1)), number(m.group(2))
        last = layers[-1].bottom if layers else 0.0
        if bottom <= last:
            notes.append(t("Zeile {n}: {b:.2f} m liegt nicht unter {a:.2f} m, ausgelassen.", n=n, b=bottom, a=last))
            continue
        if top is not None and abs(top - last) > 0.005:
            notes.append(t("Zeile {n}: Lücke oder Überschneidung bei {a:.2f} m.", n=n, a=last))
        words = m.group(3).strip()
        # of a range ("steif bis halbfest") the softer or looser state counts
        state = next((s for s in soils.STATES if re.search(rf"(?<!sehr )\b{s}\b|(?<!very )(?<!medium )\b{EN[s]}\b", words.lower())), "")
        layers.append(Layer(bottom, words, "", state))
    return layers, notes


def read_probe(text: str) -> tuple[list[list[float]], list[str]]:
    """Depth and value per line (N10 or qc), separated by tab, semicolon or blank."""
    out, notes = [], []
    for n, line in enumerate(text.splitlines(), 1):
        parts = [c for c in re.split(r"[\t; ]+", line.strip()) if c]
        if not parts:
            continue
        try:
            depth, value = number(parts[0]), number(parts[1])
            if depth is None or value is None or depth <= 0 or value < 0 or out and depth <= out[-1][0]:
                raise ValueError
            out.append([depth, value])
        except (ValueError, IndexError):
            if n > 1 or any(ch.isdigit() for ch in line):
                notes.append(t("Zeile {n}: ausgelassen: {line}", n=n, line=line.strip()[:60]))
    return out, notes


def merge(p: Project, holes: list[Hole]) -> list[str]:
    """Adds boreholes; one with the name of an existing one replaces it. Returns the replaced names."""
    replaced = []
    for h in holes:
        old = next((i for i, o in enumerate(p.holes) if o.name == h.name), None)
        if old is None:
            p.holes.append(h)
        else:
            h.id = p.holes[old].id
            p.holes[old] = h
            replaced.append(h.name)
    return replaced
