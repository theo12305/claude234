"""What all calculations share: partial factors, the soil layers they work on, and the written-out steps."""
from __future__ import annotations

from dataclasses import dataclass, field

from geo.ground import Column
from geo.i18n import num, t

NORMS = "DIN EN 1997-1:2014-03 mit NA, DIN 1054"
WATER = 10.0  # kN/m³

# DIN 1054:2010-12, tables A 2.1 to A 2.3 (values as printed in Ziegler, Geotechnische Nachweise, tables 1-5 to 1-7)
# uplift (UPL) and hydraulic heave (HYD, favourable and unfavourable subsoil): DIN 1054/A2, as printed in Möller, Geotechnik
_U = dict(u_dst=1.05, u_stb=.95)
FACTORS = {
    #        GEO-2 actions        EQU                         GEO-3              resistances
    "BS-P": dict(g=1.35, q=1.50, e0=1.20, g_dst=1.10, g_stb=.90, q_dst=1.50, q3=1.30, m=1.25, rv=1.40, rh=1.10, pile=1.40,
                 **_U, uq_dst=1.50, h_fav=1.45, h_unf=1.90),
    "BS-T": dict(g=1.20, q=1.30, e0=1.10, g_dst=1.05, g_stb=.90, q_dst=1.25, q3=1.20, m=1.15, rv=1.30, rh=1.10, pile=1.40,
                 **_U, uq_dst=1.30, h_fav=1.45, h_unf=1.90),
    "BS-A": dict(g=1.10, q=1.10, e0=1.00, g_dst=1.00, g_stb=.95, q_dst=1.00, q3=1.00, m=1.10, rv=1.20, rh=1.10, pile=1.40,
                 u_dst=1.00, u_stb=.95, uq_dst=1.00, h_fav=1.25, h_unf=1.45),
}

# how far a calculation is compared with published numbers; shown on the page and in the PDF
CONTROL = {
    "footing": "DIN 4017 Beiblatt 1", "slope": "ACADS 1(a) und 3(a), Taylor 1937", "wall": "", "pile": "", "uplift": "", "heave": "",
    "dewatering": "Regierung von Schwaben, Wasserhaltungen AUGUSTA; UVP-Verbund, Kap. 11.5 Anlage 5",
    "group": "NJIT CE 443, Settlement Example 1", "time": "King Saud University CE 481; CEDD Port Works Design Manual 3, D.2",
    "infiltration": "Stadt Frankenthal; LBM Rheinland-Pfalz, L 369; Stadt Templin, Konzept Herzfelde",
    "pitwall": "Walz, EAB-Seminar TU München 2006; HTW Dresden, Übungen Trägerbohlwand und Tiefe Gleitfuge",
    "lateral": "Rocscience, RSPile Verification; gemsoftware.ai, Example 2", "beam": "", "underpin": "",
    "plate": "HMP, Protokoll nach DIN 18134", "thiem": "Kruseman und de Ridder, Oude Korendijk", "pump": "Kruseman und de Ridder, Oude Korendijk; AQTESOLV",
    "slug": "The Groundwater Project, Hydraulic Testing", "triaxial": "King Saud University CE 481", "kconst": "University of Basrah, Example 7.1", "kfall": "University of Basrah, Example 7.2",
    "cpt": "Minnesota DOT 64605", "filter": "NRCS, National Engineering Handbook 633, Kap. 26",
    "proctor": "HTW Dresden, Proctorversuch Auelehm",
}


def control(name: str) -> str:
    source = CONTROL.get(name, "")
    return t("Mit veröffentlichtem Beispiel geprüft: {source}.", source=source) if source else \
        t("Nur eigene Kontrolle: Für dieses Modul ist kein veröffentlichtes Zahlenbeispiel verglichen.")


class Refusal(ValueError):
    """The calculation is not possible or not permitted; the text says why."""


@dataclass
class Soil:
    """One layer below ground level, characteristic values. Depths in m, positive downwards."""
    name: str
    top: float
    bottom: float
    gamma: float | None
    gamma_sub: float | None
    phi: float | None = None
    c: float | None = None
    cu: float | None = None
    es: float | None = None      # MN/m²
    ve: float | None = None
    we: float | None = None
    qc: float | None = None      # MN/m²
    cohesive: bool = False
    colour: str = "#dddddd"


def soils_of(col: Column) -> list[Soil]:
    return [Soil(u.name, a, b, u.gamma, u.gamma_sub, u.phi, u.c, u.cu, u.es, u.ve, u.we, u.qc, u.cohesive, u.colour)
            for u, a, b in col.layers]


@dataclass
class Step:
    label: str
    formula: str = ""
    value: str = ""


@dataclass
class Check:
    """One verification: utilisation mu = E/R, fulfilled when it is not above 1."""
    name: str
    mu: float
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.mu <= 1.0


@dataclass
class Trace:
    steps: list[Step] = field(default_factory=list)

    def head(self, text: str) -> None:
        self.steps.append(Step(text))

    def add(self, label: str, formula: str, value: float | str, unit: str = "", digits: int = 2) -> None:
        shown = value if isinstance(value, str) else num(value, digits)
        self.steps.append(Step(label, formula, f"{shown} {unit}".strip()))


def need(layer: Soil, *keys: str) -> None:
    """Raises Refusal when a parameter is missing. A missing value is never replaced by 0."""
    names = {"gamma": "γ", "gamma_sub": "γ'", "phi": "φ'", "c": "c'", "cu": "cu", "es": "Es", "ve": "ve", "we": "we"}
    missing = [names[k] for k in keys if getattr(layer, k) is None]
    if missing:
        raise Refusal(t("Schicht „{name}“: Kennwert fehlt ({keys}).", name=layer.name, keys=", ".join(missing)))


def layer_at(layers: list[Soil], z: float) -> Soil:
    """The layer below the depth z (the upper one at the very bottom)."""
    for la in layers:
        if la.top - 1e-9 <= z < la.bottom - 1e-9:
            return la
    return layers[-1]


def cuts(layers: list[Soil], water: float | None, a: float, b: float) -> list[tuple[float, float, Soil, float]]:
    """The stretch a..b divided at layer boundaries and the water level: (top, bottom, layer, unit weight)."""
    marks = sorted({a, b} | {v for la in layers for v in (la.top, la.bottom) if a < v < b}
                   | ({water} if water is not None and a < water < b else set()))
    out = []
    for z0, z1 in zip(marks, marks[1:]):
        if z1 - z0 < 1e-9:
            continue
        mid = (z0 + z1) / 2
        la = layer_at(layers, mid)
        wet = water is not None and mid > water
        need(la, "gamma_sub" if wet else "gamma")
        out.append((z0, z1, la, la.gamma_sub if wet else la.gamma))
    return out


def stress(layers: list[Soil], water: float | None, z: float) -> float:
    """Effective vertical stress from the soil's own weight at the depth z [kN/m²]."""
    return sum((b - a) * g for a, b, _, g in cuts(layers, water, 0.0, z)) if z > 0 else 0.0
