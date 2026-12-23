"""Settlement over time: consolidation of a layered soft stratum, load built up linearly, vertical drains, preloading. No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from geo.calc.footing import point_stress
from geo.calc.trace import WATER, Check, Refusal, Soil, Trace
from geo.i18n import num, t

DAY = 86400.0
PATTERNS = {"triangle": ("Dreieckraster", 1.05), "square": ("Quadratraster", 1.13)}


@dataclass
class Drains:
    """Vertical drains. ``d_w`` equivalent diameter [m]; smear zone: diameter ratio and permeability ratio kh / ks."""
    spacing: float
    d_w: float
    pattern: str = "triangle"
    depth: float = math.inf      # tip below ground [m]
    ratio_h: float = 1.0         # ch / cv
    smear: float = 1.0
    smear_k: float = 1.0

    @property
    def influence(self) -> float:
        return PATTERNS[self.pattern][1] * self.spacing

    @property
    def mu(self) -> float:
        """Barron's F(n) for equal vertical strain, with the smear term after Hansbo."""
        n = self.influence / self.d_w
        if n <= max(1.5, self.smear):
            raise Refusal(t("Der Dränabstand ist zu klein für den Durchmesser."))
        return n * n / (n * n - 1) * math.log(n) - (3 * n * n - 1) / (4 * n * n) + (self.smear_k - 1) * math.log(self.smear)

    def degree(self, cv: float, seconds: float) -> float:
        """Radial consolidation alone."""
        return 1 - math.exp(-8 * self.ratio_h * cv * seconds / self.influence ** 2 / self.mu)


def band(width: float, thickness: float) -> float:
    """Equivalent diameter of a band drain."""
    return 2 * (width + thickness) / math.pi


@dataclass
class Stratum:
    """One layer of the soft stratum."""
    name: str
    top: float
    bottom: float
    es: float      # MN/m²
    kf: float      # m/s
    colour: str = "#dddddd"

    @property
    def cv(self) -> float:
        return self.kf * self.es * 1000 / WATER  # m²/s


class Solver:
    """Linear finite elements for  mv du/dt = d/dz(k/gw du/dz) - drains.  Unknown: excess pore pressure. Settled share = strain-weighted dissipation."""

    def __init__(self, strata: list[Stratum], top: bool, bottom: bool, load, drains: Drains | None = None, n: int = 240):
        thick = sum(s.bottom - s.top for s in strata)
        z, k_mat, c_mat = [strata[0].top], [], []
        for s in strata:
            m = max(24, round(n * (s.bottom - s.top) / thick))
            z += list(np.linspace(s.top, s.bottom, m + 1)[1:])
            k_mat += [s] * m
        self.z = np.array(z)
        size = len(z)
        big_k, big_c = np.zeros((size, size)), np.zeros((size, size))
        for i, s in enumerate(k_mat):
            le = z[i + 1] - z[i]
            mv = 1 / (s.es * 1000)
            big_k[i:i + 2, i:i + 2] += s.kf / WATER / le * np.array([[1, -1], [-1, 1]])
            mass = mv * le / 6 * np.array([[2, 1], [1, 2]])
            big_c[i:i + 2, i:i + 2] += mass
            if drains and (z[i] + z[i + 1]) / 2 < drains.depth:
                big_k[i:i + 2, i:i + 2] += 8 * drains.ratio_h * s.cv / drains.influence ** 2 / drains.mu * mass
        self.free = np.ones(size, bool)
        if top:
            self.free[0] = False
        if bottom:
            self.free[-1] = False
        if not (top or bottom or drains):
            raise Refusal(t("Mindestens ein Rand oder Dräns müssen entwässern."))
        self.sigma = np.array([load(v) for v in z])
        kk, cc = big_k[np.ix_(self.free, self.free)], big_c[np.ix_(self.free, self.free)]
        chol = np.linalg.cholesky(cc)
        inv = np.linalg.inv(chol)
        self.rate, vec = np.linalg.eigh(inv @ kk @ inv.T)
        self.shape = inv.T @ vec
        self.start = self.shape.T @ (big_c[self.free] @ self.sigma)
        self.weight = np.ones(size) @ big_c
        self.final = float(self.weight @ self.sigma)     # settlement under the full load [m]
        self.press = np.gradient(self.z)

    def _decay(self, seconds: float, build: float) -> np.ndarray:
        """Share of each mode left at a time; the load grows linearly during ``build``."""
        lam = np.maximum(self.rate, 1e-30)
        if build <= 0:
            return np.exp(-lam * seconds)
        on = min(seconds, build)
        return (np.exp(-lam * (seconds - on)) - np.exp(-lam * seconds)) / (lam * build)

    def excess(self, days: float, build: float = 0.0) -> np.ndarray:
        u = np.zeros(len(self.z))
        u[self.free] = self.shape @ (self._decay(days * DAY, build * DAY) * self.start)
        return u

    def degree(self, days: float, build: float = 0.0) -> float:
        """Settlement reached / final settlement."""
        applied = 1.0 if build <= 0 else min(days / build, 1.0)
        return applied - float(self.weight @ self.excess(days, build)) / self.final

    def dissipated(self, days: float) -> float:
        """Share by the mean pore pressure, sudden load."""
        return 1 - float(np.trapezoid(self.excess(days), self.z) / np.trapezoid(self.sigma, self.z))

    def when(self, share: float, build: float = 0.0) -> float:
        """Days until the share is reached."""
        lo, hi = 0.0, 1.0
        while self.degree(hi, build) < share:
            hi *= 2
            if hi > 1e8:
                return math.inf
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if self.degree(mid, build) < share else (lo, mid)
        return hi


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    solver: Solver
    plain: Solver | None         # the same without drains
    final: float                 # cm
    reached: float               # share at the end of the waiting time
    t50: float
    t90: float
    surcharge: float | None      # extra load that makes the rest settlement permissible [kN/m²]
    build: float
    wait: float
    rows: list[tuple[float, float, float | None]] = field(default_factory=list)     # days, settlement with drains, without [cm]


def strata_of(layers: list[Soil], kfs: list[float | None]) -> list[list[Stratum | str]]:
    """Runs of neighbouring fine or organic layers. A missing parameter gives the text of what is missing."""
    runs: list[list] = []
    last = None
    for i, (la, kf) in enumerate(zip(layers, kfs)):
        if not la.cohesive:
            continue
        if last != i - 1:
            runs.append([])
        last = i
        runs[-1].append(Stratum(la.name, la.top, la.bottom, la.es or 0.0, kf or 0.0, la.colour))
    return runs


def design(strata: list[Stratum], load: float, top: bool, bottom: bool, build: float, wait: float, rest: float, b: float | None = None, a: float | None = None,
           base: float = 0.0, drains: Drains | None = None) -> Result:
    """``load`` [kN/m²] on a wide area, or on b x a at the depth ``base``. ``build`` and ``wait``: days; ``wait`` counts from the start of loading.
    ``rest``: permissible settlement after that [cm]."""
    for s in strata:
        if s.es <= 0 or s.kf <= 0:
            raise Refusal(t("Schicht „{name}“: Es und kf müssen größer als 0 sein.", name=s.name))
    if load <= 0 or wait <= 0 or build < 0 or rest <= 0:
        raise Refusal(t("Last, Zeiten und zulässige Restsetzung prüfen."))
    if b is not None and strata[0].top < base - 1e-9:
        raise Refusal(t("Die Last liegt unter der Oberkante der weichen Schicht."))

    def sigma(z):
        return load if b is None else load * point_stress(a, b, max(z - base, 1e-6), 0, 0)
    tr, notes = Trace(), []
    full = Solver(strata, top, bottom, sigma, drains)
    plain = Solver(strata, top, bottom, sigma) if drains and (top or bottom) else None
    tr.head(t("Endsetzung der weichen Schichten"))
    for s in strata:
        pts, wts = np.polynomial.legendre.leggauss(16)
        z = (s.top + s.bottom) / 2 + (s.bottom - s.top) / 2 * pts
        mean = float(sum(w * sigma(v) for v, w in zip(z, wts)) / 2)
        tr.add(s.name, f"{num(mean, 1)} · {num(s.bottom - s.top)} / {num(s.es * 1000, 0)}", mean * (s.bottom - s.top) / s.es / 10, "cm")
    final = full.final * 100
    tr.add("s_∞", "Σ Δσ · h / Es", final, "cm")
    tr.head(t("Konsolidation"))
    for s in strata:
        tr.add(f"c_v, {s.name}", f"kf · Es / γw = {s.kf:.1e} · {num(s.es * 1000, 0)} / 10", f"{s.cv:.2e} m²/s")
    tr.add(t("Entwässerung"), "", " + ".join(n for on, n in ((top, t("oben")), (bottom, t("unten")), (drains, t("Dräns"))) if on))
    if drains:
        tr.add("D_e", f"{num(PATTERNS[drains.pattern][1])} · {num(drains.spacing)}", drains.influence, "m"), tr.add("n", "D_e / d_w", drains.influence / drains.d_w, "", 1)
        tr.add("μ", "n² / (n² − 1) · ln n − (3n² − 1) / (4n²) + (kh/ks − 1) · ln(ds/dw)", drains.mu)
    t50, t90 = full.when(.5, build), full.when(.9, build)
    tr.add("t_50", t("ab Beginn der Belastung"), t50, "d", 0), tr.add("t_90", t("ab Beginn der Belastung"), t90, "d", 0)
    share = full.degree(wait, build)
    left = final * (1 - share)
    tr.add(f"U ({num(wait, 0)} d)", "s(t) / s_∞", share * 100, "%", 1), tr.add(t("Restsetzung"), f"(1 − {num(share, 3)}) · {num(final)}", left, "cm")
    check = Check(t("Restsetzung"), left / rest, f"{num(left, 1)} ≤ {num(rest, 1)} cm")
    # preloading: load + extra reaches the settlement s - rest at the end of the waiting time
    extra = None
    if share > 1e-6:
        extra = max(0.0, load * ((final - rest) / (share * final) - 1))
        if extra:
            tr.add(t("Vorbelastung"), f"p · ((s_∞ − s_R) / (U · s_∞) − 1)", extra, "kN/m²", 1)
    if wait < build:
        notes.append(t("Die Liegezeit endet, bevor die Last vollständig aufgebracht ist."))
    end = max(full.when(.97, build), wait * 1.15, build * 1.2)
    if plain:
        end = min(max(end, plain.when(.9, build)), 8 * end)
    days = np.unique(np.concatenate([np.linspace(0, 1, 60) ** 2 * end, [wait, build]]))
    rows = [(float(d), full.degree(d, build) * final, plain.degree(d, build) * final if plain else None) for d in days]
    notes += [t("Eindimensionale Konsolidation nach Terzaghi mit gleichbleibendem Es und kf. Sofortsetzung und Kriechen (Sekundärsetzung) sind nicht enthalten; bei "
                "Torf und organischen Böden kann das Kriechen überwiegen."),
              t("Die Zeit reagiert stark auf kf: Aus dem Kompressionsversuch oder einer Probebelastung bestimmen und die Setzung auf der Baustelle messen.")]
    if drains:
        notes.append(t("Dräns nach Barron und Hansbo, ohne Fließwiderstand im Drän."))
    if extra:
        notes.append(t("Die Vorbelastung gilt für gleichen Lastaufbau und gleiche Liegezeit. Die Standsicherheit des weichen Bodens unter der höheren Last ist gesondert "
                       "nachzuweisen."))
    return Result([check], tr, notes, full, plain, final, share, t50, t90, extra, build, wait, rows)
