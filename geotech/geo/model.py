"""The project: boreholes, soundings, units (Baugrundschichten), sections and calculation inputs, and its JSON file.

Depths are metres below ground level, positive downwards; heights are m NHN. A missing number is None, never 0.
No Streamlit.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field, fields

from geo import soils
from geo.i18n import t

FORMAT, VERSION = "geotechnik", 1

HOLE_KINDS = {"BK": "Kernbohrung", "KRB": "Kleinrammbohrung", "SCH": "Schurf", "DPH": "Schwere Rammsondierung (DPH)",
              "DPL": "Leichte Rammsondierung (DPL)", "CPT": "Drucksondierung (CPT)"}
PROBES = ("DPH", "DPL", "CPT")
WATER_KINDS = {"angebohrt": "Grundwasser angebohrt", "ruhe": "Ruhewasserstand", "bohrende": "Wasserstand nach Bohrende",
               "sicker": "Schichtwasser"}
WATER_STATUS = {"unbekannt": "nicht gemessen", "kein": "nicht angetroffen", "ja": "angetroffen"}
SAMPLE_KINDS = {"g": "gestörte Probe", "u": "ungestörte Probe (Sonderprobe)", "k": "Kernprobe", "w": "Wasserprobe"}


class ProjectError(ValueError):
    """A project file that cannot be read; the text is meant for the user."""


@dataclass
class Layer:
    bottom: float                 # m below ground
    text: str = ""                # description as in the log
    code: str = ""                # short form; "" = read from the text
    state: str = ""               # density or consistency
    group: str = ""               # DIN 18196; "" = proposal
    colour: str = ""              # colour in words, e.g. "braun"
    lime: str = ""                # "o" none, "+" some, "++" much
    unit: str = ""                # id of the unit

    @property
    def soil(self) -> soils.Soil:
        return soils.parse(self.code) if self.code.strip() else soils.from_text(self.text)

    @property
    def soil_group(self) -> str:
        return self.group or soils.suggest_group(self.soil)


@dataclass
class Water:
    depth: float
    kind: str = "ruhe"
    date: str = ""


@dataclass
class Sample:
    top: float
    bottom: float
    kind: str = "g"
    name: str = ""


@dataclass
class Hole:
    id: str
    name: str
    kind: str = "BK"
    x: float | None = None        # m, easting
    y: float | None = None        # m, northing
    z: float | None = None        # m NHN, ground level
    date: str = ""
    layers: list[Layer] = field(default_factory=list)
    water: list[Water] = field(default_factory=list)
    water_status: str = "unbekannt"
    samples: list[Sample] = field(default_factory=list)
    probe: list[list[float]] = field(default_factory=list)  # [depth, N10] or [depth, qc in MN/m²]
    friction: list[list] = field(default_factory=list)      # CPT: [depth, fs in kN/m², u2 in kN/m²], values may be missing

    @property
    def is_probe(self) -> bool:
        return self.kind in PROBES

    @property
    def depth(self) -> float:
        """Final depth [m]."""
        ends = [la.bottom for la in self.layers] + [p[0] for p in self.probe]
        return max(ends, default=0.0)

    def tops(self) -> list[float]:
        return [0.0] + [la.bottom for la in self.layers[:-1]]

    @property
    def water_level(self) -> float | None:
        """Depth of the level to work with: the highest static level, else the highest other level (not seepage)."""
        for kinds in (("ruhe",), ("bohrende", "angebohrt")):
            found = [w.depth for w in self.water if w.kind in kinds]
            if found:
                return min(found)
        return None

    @property
    def placed(self) -> bool:
        return None not in (self.x, self.y, self.z)


@dataclass
class Unit:
    id: str
    name: str
    code: str = ""
    group: str = ""
    state: str = ""
    colour: str = "#dddddd"
    gamma: float | None = None      # kN/m³
    gamma_sub: float | None = None  # kN/m³
    phi: float | None = None        # °
    c: float | None = None          # kN/m²
    cu: float | None = None         # kN/m²
    es: float | None = None         # MN/m²
    ve: float | None = None
    we: float | None = None
    kf: float | None = None         # m/s
    qc: float | None = None         # MN/m², mean cone resistance
    source: str = ""
    confirmed: bool = False

    @property
    def cohesive(self) -> bool:
        soil = soils.parse(self.code)
        if soil.mains:
            return soil.cohesive
        return self.group.strip("[]")[:1] in ("U", "T", "O", "H", "F")


@dataclass
class Section:
    id: str
    name: str
    holes: list[str] = field(default_factory=list)  # ids in order along the line
    exaggeration: float = 5.0


@dataclass
class LabTest:
    id: str
    name: str
    hole: str = ""
    depth: float | None = None
    curve: list[list[float]] = field(default_factory=list)  # [d in mm, percent passing]
    w: float | None = None
    wl: float | None = None
    wp: float | None = None


@dataclass
class Trial:
    """A further laboratory or field trial; ``data`` holds its input as trials.py reads it."""
    id: str
    name: str
    kind: str
    hole: str = ""
    depth: float | None = None
    data: dict = field(default_factory=dict)


@dataclass
class Series:
    """Readings over time."""
    id: str
    name: str
    kind: str = "water"           # key of series.KINDS
    hole: str = ""
    rows: list[list] = field(default_factory=list)  # [date or date and time as ISO text, value]
    warn: float | None = None
    alarm: float | None = None


@dataclass
class Project:
    name: str = ""
    number: str = ""
    client: str = ""
    author: str = ""
    crs: str = "ETRS89 / UTM 32N (EPSG:25832)"
    height_system: str = "DHHN2016"
    holes: list[Hole] = field(default_factory=list)
    units: list[Unit] = field(default_factory=list)  # from top to bottom
    sections: list[Section] = field(default_factory=list)
    lab: list[LabTest] = field(default_factory=list)
    trials: list[Trial] = field(default_factory=list)
    series: list[Series] = field(default_factory=list)
    calc: dict = field(default_factory=dict)  # inputs of the calculations by kind

    def hole(self, hole_id: str) -> Hole | None:
        return next((h for h in self.holes if h.id == hole_id), None)

    def unit(self, unit_id: str) -> Unit | None:
        return next((u for u in self.units if u.id == unit_id), None)

    @property
    def borings(self) -> list[Hole]:
        """Explorations with layers (soundings alone do not make a layer model)."""
        return [h for h in self.holes if h.layers]


def new_id(prefix: str, used) -> str:
    used = set(used)
    n = 1
    while f"{prefix}{n}" in used:
        n += 1
    return f"{prefix}{n}"


# ---------------------------------------------------------------- file

def to_json(p: Project) -> str:
    return json.dumps({"format": FORMAT, "version": VERSION, "project": asdict(p)}, ensure_ascii=False, indent=1,
                      allow_nan=False)


_LISTS = {"holes": Hole, "units": Unit, "sections": Section, "lab": LabTest, "trials": Trial, "series": Series, "layers": Layer, "water": Water,
          "samples": Sample}


def _plain(value, depth: int = 0) -> bool:
    """A dictionary of names to numbers, texts and lists of them, as the pages store it."""
    if depth == 0 and not isinstance(value, dict):
        return False
    if isinstance(value, dict):
        return depth < 6 and all(_plain(v, depth + 1) for v in value.values())
    if isinstance(value, list):
        return depth < 6 and all(_plain(v, depth + 1) for v in value)
    return value is None or isinstance(value, (str, bool)) or isinstance(value, (int, float)) and math.isfinite(value)


def _build(cls, data: dict):
    if not isinstance(data, dict):
        raise ProjectError(t("Die Projektdatei ist beschädigt."))
    known = {f.name: f for f in fields(cls)}
    args = {}
    for key, value in data.items():
        if key not in known:
            continue
        if key in _LISTS and isinstance(value, list) and not (cls is Section and key == "holes"):
            value = [_build(_LISTS[key], v) for v in value]
        kind = str(known[key].type)
        if kind.startswith("float") and value is not None:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ProjectError(t("Ungültige Zahl in der Projektdatei: {key}", key=key))
            value = float(value)
        if kind == "str" and not isinstance(value, str) or kind.startswith("list") and not isinstance(value, list) \
                or kind == "dict" and not _plain(value):
            raise ProjectError(t("Die Projektdatei ist beschädigt."))
        args[key] = value
    try:
        return cls(**args)
    except TypeError as e:
        raise ProjectError(t("Die Projektdatei ist beschädigt.")) from e


def from_json(text: str | bytes) -> Project:
    try:
        data = json.loads(text)
    except (ValueError, UnicodeDecodeError) as e:
        raise ProjectError(t("Das ist keine Projektdatei dieser App.")) from e
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ProjectError(t("Das ist keine Projektdatei dieser App."))
    if data.get("version", 0) > VERSION:
        raise ProjectError(t("Die Projektdatei stammt aus einer neueren Version der App."))
    return _build(Project, data.get("project"))


# ---------------------------------------------------------------- checks

@dataclass
class Finding:
    level: str  # "bad" or "warn"
    where: str
    text: str


def check(p: Project) -> list[Finding]:
    """Everything in the survey data that is wrong or missing."""
    out: list[Finding] = []
    names = [h.name for h in p.holes]
    for h in p.holes:
        def add(level, text, _name=h.name):
            out.append(Finding(level, _name, text))
        if names.count(h.name) > 1:
            add("bad", t("Der Name kommt mehrfach vor."))
        if not h.layers and not h.probe:
            add("warn", t("Noch keine Schichten."))
        if not h.placed:
            add("warn", t("Lage oder Ansatzhöhe fehlt: nicht in Schnitt und 3D-Modell."))
        elif not -200 <= h.z <= 3000:
            add("bad", t("Ansatzhöhe {z:.2f} m NHN ist nicht plausibel.", z=h.z))
        last = 0.0
        for i, la in enumerate(h.layers, 1):
            if la.bottom <= last:
                add("bad", t("Schicht {i}: Unterkante {b:.2f} m liegt nicht unter der vorigen.", i=i, b=la.bottom))
            last = la.bottom
            soil = la.soil
            if not soil.mains:
                add("bad", t("Schicht {i}: Bodenart nicht erkannt ({text}).", i=i, text=la.code or la.text or "–"))
            elif soil.unknown:
                add("warn", t("Schicht {i}: nicht erkannt: {text}", i=i, text=", ".join(soil.unknown)))
            if la.state and soil.mains and not soil.is_rock and soil.cls not in ("A", "Mu", "X") and \
                    (la.state in soils.CONSISTENCIES) != soil.cohesive:
                add("warn", t("Schicht {i}: „{state}“ passt nicht zur Bodenart.", i=i, state=t(la.state)))
        if not h.is_probe:
            if h.water_status == "unbekannt" and not h.water:
                add("warn", t("Grundwasser: Angabe fehlt."))
            if h.water_status == "kein" and [w for w in h.water if w.kind != "sicker"]:
                add("bad", t("Grundwasser „nicht angetroffen“, aber ein Wasserstand ist eingetragen."))
        for w in h.water:
            if w.depth > h.depth + 1e-9 and h.layers:
                add("warn", t("Wasserstand {d:.2f} m liegt unter der Endteufe.", d=w.depth))
        for s in h.samples:
            if s.bottom < s.top or s.bottom > h.depth + 1e-9:
                add("warn", t("Probe {name}: Tiefe prüfen.", name=s.name or "–"))
        if h.is_probe and any(b[0] <= a[0] for a, b in zip(h.probe, h.probe[1:])):
            add("bad", t("Sondierung: Tiefen müssen zunehmen."))
    placed = [h for h in p.holes if h.placed]
    for i, a in enumerate(placed):
        for b in placed[i + 1:]:
            if a.layers and b.layers and math.hypot(a.x - b.x, a.y - b.y) < 0.05:
                out.append(Finding("bad", f"{a.name}, {b.name}", t("Zwei Bohrungen am selben Punkt.")))
    return out
