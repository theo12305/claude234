"""Typical soil parameters by soil group (DIN 18196) and state: characteristic empirical values of
EAU 2004, recommendation E 9, table E 9-1 (sample chapter published by Ernst & Sohn). No Streamlit.

The table is for preliminary design. Its own rule is kept here: without proof of the density or consistency only the
values for loose or soft ground may be used. Of a range the cautious end is proposed.
"""
from __future__ import annotations

from dataclasses import dataclass

from geo.i18n import t

SOURCE = "EAU 2004, E 9, Tab. E 9-1"
SIGMA_AT = 100.0  # kN/m², reference pressure of Es = ve * sigma_at * (sigma / sigma_at) ** we

_PHI = ((30.0, 32.5), (32.5, 37.5), (35.0, 40.0))
# coarse soils: group -> per state (locker, mitteldicht, dicht): gamma, gamma', ve, we; then kf range [m/s]
_COARSE = {
    "GE": (((16.0, 8.5, 400, .60), (17.0, 9.5, 900, .40), (18.0, 10.5, None, None)), (2e-1, 1e-2)),
    "GW": (((16.5, 9.0, 400, .70), (18.0, 10.5, 1100, .50), (19.5, 12.0, None, None)), (1e-2, 1e-6)),
    "GU": (((17.0, 9.5, 400, .70), (19.0, 11.5, 800, .60), (21.0, 13.5, 1200, .50)), (1e-5, 1e-6)),
    "GU*": (((16.5, 9.0, 150, .90), (18.0, 10.5, 275, .80), (19.5, 12.0, 400, .70)), (1e-7, 1e-11)),
    # SE: the lower stiffness of the fine sand row
    "SE": (((16.0, 8.5, 150, .75), (17.0, 9.5, 225, .65), (18.0, 10.5, 300, .60)), (5e-3, 2e-5)),
    "SW": (((16.5, 9.0, 200, .70), (18.0, 10.5, 400, .60), (19.5, 12.0, 600, .55)), (5e-4, 2e-5)),
    "SU": (((16.0, 8.5, 150, .80), (17.0, 9.5, 350, .70), (18.0, 10.5, 500, .65)), (2e-5, 5e-7)),
    "SU*": (((16.5, 9.0, 50, .90), (18.0, 10.5, 250, .75), (19.5, 12.0, None, None)), (2e-6, 1e-9)),
}
_COARSE.update({"GI": _COARSE["GW"], "SI": _COARSE["SW"], "GT": _COARSE["GU"], "GT*": _COARSE["GU*"],
                "ST": _COARSE["SU"], "ST*": _COARSE["SU*"]})
# fine soils: per state (weich, steif, halbfest): gamma, gamma', ve, we, (c' range), (cu range); phi' range; kf range
_CU = ((5, 60), (20, 150), (50, 300))
_FINE = {
    "UL": (((17.5, 9.0, 40, .80, (0, 0)), (18.5, 10.0, 110, .60, (2, 5)), (19.5, 11.0, None, None, (5, 10))),
           _CU, (27.5, 32.5), (1e-5, 1e-7)),
    "UM": (((16.5, 8.5, 30, .90, (0, 0)), (18.0, 9.5, 70, .70, (5, 10)), (19.5, 10.5, None, None, (10, 15))),
           _CU, (25.0, 30.0), (2e-6, 1e-9)),
    "TL": (((19.0, 9.0, 20, 1.0, (0, 0)), (20.0, 10.0, 50, .90, (5, 10)), (21.0, 11.0, None, None, (10, 15))),
           _CU, (25.0, 30.0), (1e-7, 2e-9)),
    "TM": (((18.5, 8.5, 10, 1.0, (5, 10)), (19.5, 9.5, 30, .95, (10, 15)), (20.5, 10.5, None, None, (15, 20))),
           _CU, (22.5, 27.5), (5e-8, 1e-10)),
    "TA": (((17.5, 7.5, 6, 1.0, (5, 15)), (18.5, 8.5, 20, 1.0, (10, 20)), (19.5, 9.5, None, None, (15, 25))),
           _CU, (20.0, 25.0), (1e-9, 1e-11)),
    "OU": (((14.0, 4.0, 5, 1.0, (0, 0)), (15.5, 5.5, 20, .85, (2, 5)), (17.0, 7.0, None, None, (5, 10))),
           ((2, 15), (5, 60), (20, 150)), (17.5, 22.5), (1e-9, 1e-11)),
}
_FINE["OT"] = _FINE["OU"]
# peat: only unit weights; strength and stiffness have no typical values (footnote of the table)
_PEAT = {"breiig": (10.5, .5), "weich": (11.0, 1.0), "steif": (12.0, 2.0), "halbfest": (13.0, 3.0)}
_MUD = {"breiig": (12.5, 2.5, 4, 1.0), "weich": (16.0, 6.0, 15, .9)}


@dataclass
class Typical:
    """Typical values of one soil: ranges (low, high) and the cautious proposal. None = no value in the table."""
    group: str
    state: str
    gamma: float | None = None        # kN/m³, moist
    gamma_sub: float | None = None    # kN/m³, submerged
    phi: tuple[float, float] | None = None   # °
    c: tuple[float, float] | None = None     # kN/m²
    cu: tuple[float, float] | None = None    # kN/m²
    ve: float | None = None
    we: float | None = None
    kf: tuple[float, float] | None = None    # m/s
    notes: tuple[str, ...] = ()

    @property
    def es(self) -> float | None:
        """Constrained modulus at 100 kN/m² effective stress [MN/m²]."""
        return None if self.ve is None else self.ve * SIGMA_AT / 1000

    def proposal(self) -> dict:
        """The cautious characteristic values as used for a new unit."""
        return {"gamma": self.gamma, "gamma_sub": self.gamma_sub, "phi": self.phi and self.phi[0],
                "c": None if self.c is None else float(self.c[0]), "cu": None if self.cu is None else float(self.cu[0]),
                "es": self.es, "ve": self.ve, "we": self.we, "kf": self.kf and self.kf[1]}


def typical(group: str, state: str = "") -> Typical | None:
    """Typical values of a soil group and state; None when the table has none (rock, fill, topsoil, unknown)."""
    g = (group or "").strip()
    fill = g.startswith("[")
    g = g.strip("[]")
    notes = []
    if fill:
        notes.append(t("Auffüllung: Werte des natürlichen Bodens gleicher Gruppe, im Einzelfall zu prüfen."))
    if g in _COARSE:
        index = {"sehr locker": 0, "locker": 0, "mitteldicht": 1, "dicht": 2, "sehr dicht": 2}.get(state)
        if index is None:
            index = 0
            notes.append(t("Lagerungsdichte nicht nachgewiesen: Werte für lockere Lagerung."))
        if state == "sehr locker":
            notes.append(t("Sehr lockere Lagerung liegt unter dem Tabellenbereich."))
        rows, kf = _COARSE[g]
        gamma, sub, ve, we = rows[index]
        if ve is None:
            ve, we = rows[1][2:]
            notes.append(t("Steifebeiwert der mitteldichten Lagerung (Tabelle ohne Wert für dicht)."))
        return Typical(g, state, gamma, sub, _PHI[index], (0, 0), None, ve, we, kf, tuple(notes))
    if g in _FINE:
        index = {"weich": 0, "steif": 1, "halbfest": 2, "fest": 2}.get(state)
        if index is None:
            index = 0
            notes.append(t("Breiige Konsistenz liegt unter dem Tabellenbereich: Laborwerte nötig.") if state == "breiig"
                         else t("Konsistenz nicht nachgewiesen: Werte für weiche Konsistenz."))
        rows, cu, phi, kf = _FINE[g]
        gamma, sub, ve, we, c = rows[index]
        if state == "breiig":
            return Typical(g, state, gamma, sub, None, None, None, None, None, kf, tuple(notes))
        if ve is None:
            ve, we = rows[1][2:4]
            notes.append(t("Steifebeiwert der steifen Konsistenz (Tabelle ohne Wert für halbfest)."))
        return Typical(g, state, gamma, sub, phi, c, cu[index], ve, we, kf, tuple(notes))
    if g == "OH":  # the table has no row for humous topsoil
        out = typical("OU", state)
        out.group = "OH"
        out.notes = (t("OH steht nicht in der Tabelle: Werte der Zeile OU/OT."),) + out.notes
        return out
    if g in ("HN", "HZ"):
        gamma, sub = _PEAT.get(state, _PEAT["breiig"])
        notes.append(t("Torf: keine Erfahrungswerte für Festigkeit und Steifigkeit, nur Laborversuche."))
        return Typical(g, state, gamma, sub, kf=(1e-5, 1e-8), notes=tuple(notes))
    if g == "F":
        gamma, sub, ve, we = _MUD.get(state, _MUD["breiig"])
        notes.append(t("Mudde: Scherfestigkeit nur aus Laborversuchen."))
        return Typical(g, state, gamma, sub, ve=ve, we=we, kf=(1e-7, 1e-9), notes=tuple(notes))
    return None


def table() -> list[Typical]:
    """All rows for the library page."""
    out = [typical(g, s) for g in _COARSE for s in ("locker", "mitteldicht", "dicht")]
    out += [typical(g, s) for g in _FINE for s in ("weich", "steif", "halbfest")]
    return out + [typical("HN", s) for s in ("weich", "steif")] + [typical("F", "weich")]
