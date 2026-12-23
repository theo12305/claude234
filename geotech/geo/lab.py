"""Laboratory and sounding evaluation: grading curve, Atterberg limits, soil group (DIN 18196), permeability from the
grading, density from dynamic probing. No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass

from geo.i18n import t


@dataclass
class Grading:
    d10: float | None
    d30: float | None
    d60: float | None
    fines: float   # % <= 0.063 mm
    sand: float    # % 0.063 to 2 mm
    gravel: float  # % 2 to 63 mm
    stones: float  # % > 63 mm

    @property
    def cu(self) -> float | None:
        return self.d60 / self.d10 if self.d10 and self.d60 else None

    @property
    def cc(self) -> float | None:
        return self.d30 ** 2 / (self.d10 * self.d60) if self.d10 and self.d30 and self.d60 else None


def passing(curve: list[tuple[float, float]], d: float) -> float:
    """Percent finer than the diameter d [mm], linear on the logarithmic axis. Outside the curve: its end values."""
    pts = sorted(curve)
    if d <= pts[0][0]:
        return pts[0][1]
    for (d0, p0), (d1, p1) in zip(pts, pts[1:]):
        if d <= d1:
            return p0 + (p1 - p0) * math.log(d / d0) / math.log(d1 / d0)
    return pts[-1][1]


def diameter(curve: list[tuple[float, float]], p: float) -> float | None:
    """Diameter [mm] at p percent passing; None when the curve does not reach that far down or up."""
    pts = sorted(curve)
    for (d0, p0), (d1, p1) in zip(pts, pts[1:]):
        if p0 <= p <= p1 and p1 > p0:
            return math.exp(math.log(d0) + (p - p0) / (p1 - p0) * math.log(d1 / d0))
    return None


def check_curve(curve: list[tuple[float, float]]) -> str | None:
    """The reason why a grading curve cannot be used, or None."""
    pts = sorted(curve)
    if len(pts) < 3:
        return t("Mindestens drei Siebe eingeben.")
    if any(d <= 0 for d, _ in pts) or len({d for d, _ in pts}) < len(pts):
        return t("Korndurchmesser müssen größer als 0 sein und dürfen nur einmal vorkommen.")
    if any(not 0 <= p <= 100 for _, p in pts):
        return t("Der Siebdurchgang liegt zwischen 0 und 100 %.")
    if any(b[1] < a[1] - 1e-9 for a, b in zip(pts, pts[1:])):
        return t("Der Siebdurchgang muss mit dem Korndurchmesser zunehmen.")
    if pts[0][0] > 0.063 or pts[-1][1] < 99.9:
        return t("Die Kurve muss von 0,063 mm oder feiner bis 100 % Durchgang reichen.")
    return None


def grading(curve: list[tuple[float, float]]) -> Grading:
    f, s, g = (passing(curve, d) for d in (0.063, 2.0, 63.0))
    return Grading(diameter(curve, 10), diameter(curve, 30), diameter(curve, 60), f, s - f, g - s, 100 - g)


@dataclass
class Limits:
    wl: float  # %
    wp: float  # %
    w: float | None = None  # natural water content, %

    @property
    def ip(self) -> float:
        return self.wl - self.wp

    @property
    def ic(self) -> float | None:
        return (self.wl - self.w) / self.ip if self.w is not None and self.ip > 0 else None

    @property
    def consistency(self) -> str:
        """Consistency by Ic: breiig < 0.5, weich < 0.75, steif < 1.0, from there halbfest (DIN 18122-1). "fest"
        needs the shrinkage limit and is not derived."""
        if self.ic is None:
            return ""
        return "breiig" if self.ic < .5 else "weich" if self.ic < .75 else "steif" if self.ic < 1 else "halbfest"


def fine_letter(lim: Limits) -> str | None:
    """T (clay) or U (silt) on the plasticity chart of DIN 18196: A line Ip = 0.73 (wL - 20); None in the band
    between Ip 4 and 7 % above the A line, where the chart gives no single letter."""
    above = lim.ip >= 0.73 * (lim.wl - 20)
    if above and lim.ip >= 7:
        return "T"
    if above and lim.ip > 4:
        return None
    return "U"


def group(g: Grading | None, lim: Limits | None) -> tuple[str, str]:
    """Soil group of DIN 18196 for inorganic soil and the reason in words. "" when the data are not enough."""
    def plastic() -> str | None:
        if lim is None:
            return None
        letter = fine_letter(lim)
        return letter and letter + ("L" if lim.wl < 35 else "M" if lim.wl <= 50 else "A")

    if g is None:
        p = plastic()
        return (p, t("aus den Zustandsgrenzen, wenn der Feinkornanteil über 40 % liegt")) if p else \
            ("", t("Siebdurchgang oder Zustandsgrenzen fehlen."))
    if g.stones > 0.05:
        return "", t("Steine und Blöcke: Gruppe nur für den Anteil bis 63 mm bestimmen.")
    if g.fines > 40:
        p = plastic()
        return (p, t("Feinkornanteil {f:.0f} % > 40 %, Zustandsgrenzen", f=g.fines)) if p else \
            ("", t("Feinkornanteil über 40 %: Fließ- und Ausrollgrenze eingeben."))
    main = "S" if g.fines + g.sand > 60 else "G"
    if g.fines >= 5:
        letter = fine_letter(lim) if lim else None
        if not letter:
            return "", t("Feinkornanteil 5 bis 40 %: Fließ- und Ausrollgrenze entscheiden zwischen U und T.")
        return main + letter + ("*" if g.fines > 15 else ""), t("Feinkornanteil {f:.0f} %", f=g.fines)
    if g.cu is None or g.cc is None:
        return "", t("d10, d30 oder d60 liegen außerhalb der Kurve.")
    second = "E" if g.cu < 6 else "W" if 1 <= g.cc <= 3 else "I"
    return main + second, t("Feinkornanteil {f:.0f} %, CU = {u:.1f}, CC = {c:.1f}", f=g.fines, u=g.cu, c=g.cc)


def kf_hazen(g: Grading) -> float | None:
    """Permeability [m/s] after Hazen, kf = 0.0116 d10² (d10 in mm), for CU < 5 and d10 0.1 to 3 mm; else None."""
    if g.d10 and g.cu and g.cu < 5 and 0.1 <= g.d10 <= 3:
        return 0.0116 * g.d10 ** 2
    return None


# DIN EN 1997-2 annex G: relative density I_D = a + b lg N10, for 3 <= N10 <= 50
_ID = {("DPL", "E", False): (.15, .260), ("DPL", "E", True): (.21, .230), ("DPH", "E", False): (.10, .435),
       ("DPH", "E", True): (.23, .380), ("DPH", "W", False): (-.14, .550)}


def relative_density(kind: str, n10: float, below_water: bool, graded: str = "E") -> float | None:
    """Relative density of clean sand (E: CU <= 3) or sand-gravel (W: CU >= 6) from N10; None outside the limits."""
    ab = _ID.get((kind, graded, below_water))
    if ab is None or not 3 <= n10 <= 50:
        return None
    return min(1.0, max(0.0, ab[0] + ab[1] * math.log10(n10)))


def density_name(i_d: float) -> str:
    """Name of the density by relative density (DIN EN ISO 14688-2)."""
    return "sehr locker" if i_d < .15 else "locker" if i_d < .35 else "mitteldicht" if i_d < .65 else \
        "dicht" if i_d < .85 else "sehr dicht"
