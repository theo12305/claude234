"""Examples with a known solution. The page "Prüfung" shows them, tests/test_calc.py runs them."""
from __future__ import annotations

import math

from geo import trials
from geo.calc import footing, slope, uplift, wall
from geo.calc.trace import Soil, stress
from geo.i18n import t


def _din4017() -> float:
    """Rectangular footing 4 x 5 m on three layers with groundwater in the base."""
    la = [Soil("1", 0, .5, 18, 8, 30, 0), Soil("2", .5, 3.5, 18.5, 11, 30, 0), Soil("3", 3.5, 5, 20, 12, 25, 5),
          Soil("4", 5, 8, 20, 10, 22.5, 2)]
    m = footing.averages(la, 2.0, 2.0, 4.0, False)
    return footing.resistance(5, 4, 2, m.phi, m.c, stress(la, 2.0, 2.0) / 2, m.gamma2)["R"]


def _acads() -> float:
    m = slope.Model([(20, 25), (30, 25), (50, 35), (70, 35)], [(Soil("1", 0, 1, 20, 10, 19.6, 3), [(20, 20), (70, 20)])])
    s = slope._strength(m, False, 1.0)
    c, _ = slope.search(m, s, 1.0)
    return 1 / slope.utilisation(m, c, s, 1.0, 240)


def _taylor(beta: float) -> float:
    """Stability number c / (gamma H F) of a slope in clay with phi = 0."""
    run = 10 / math.tan(math.radians(beta))
    m = slope.Model([(-20, 0), (0, 0), (run, 10), (run + 30, 10)],
                    [(Soil("1", 0, 1, 20, 10, 0, 0, 40, cohesive=True), [(-20, -10), (run + 30, -10)])])
    s = slope._strength(m, True, 1.0)
    c, _ = slope.search(m, s, 1.0)
    return 40 / (20 * 10) * slope.utilisation(m, c, s, 1.0, 240)


def _proctor() -> tuple[float, float]:
    return trials.proctor([[10.12, 1.650, None], [12.96, 1.757, None], [15.46, 1.806, None], [18.69, 1.734, None], [24.81, 1.561, None]]).figure["opt"]


def run() -> list[dict]:
    closed = t("geschlossene Lösung")
    cases = [
        ("DIN 4017 Beiblatt 1: R_n,k [kN], 4 × 5 m, drei Schichten", 14233, _din4017(), .5, 0, "Dlubal KB 001990"),
        ("Grundbruch φ = 30°: N_d0", 18.401, footing.base_factors(30)[1], .1, 3, closed),
        ("Grundbruch φ = 30°: N_c0", 30.140, footing.base_factors(30)[0], .1, 3, closed),
        ("Grundbruch φ = 0: N_c0", 5.1416, footing.base_factors(0)[0], .1, 3, "Prandtl"),
        ("Eckspannung a = b = z", .17522, footing.corner_stress(1, 1, 1), .1, 4, "Boussinesq / Steinbrenner"),
        ("Streifenlast, Mitte, z = b", .5498, footing.point_stress(1e4, 1, 1, 0, 0), .1, 4, "Boussinesq"),
        ("Erddruck φ = 30°, δ = 0: K_agh", 1 / 3, wall.kagh(30), .1, 4, "Rankine"),
        ("Erddruck φ = 30°, δ = 20°: K_agh", .2794, wall.kagh(30, 20), .1, 4, "Coulomb"),
        ("Böschung ACADS 1(a), Bishop: η", .987, _acads(), 1.0, 3, "ACADS / Rocscience RS2 Verification"),
        ("Böschung φ = 0, β = 60°: c/(γ·H·η)", .191, _taylor(60), 1.0, 3, "Taylor 1937"),
        ("Böschung φ = 0, β = 75°: c/(γ·H·η)", .219, _taylor(75), 1.0, 3, "Taylor 1937"),
        ("Proctorversuch: w_Pr [%]", 15.33, _proctor()[0], 1.0, 2, "HTW Dresden, Auelehm"),
        ("Proctorversuch: ρ_Pr [g/cm³]", 1.806, _proctor()[1], .2, 3, "HTW Dresden, Auelehm"),
        ("Auftrieb eines Kellers, britische Beiwerte: μ", 1.0, uplift.balance(9.81 * 4.5 * 18, 958 + 7.8 / .9, 1.1, .9), 1.0, 3, "Decoding Eurocode 7, 7.4"),
    ]
    out = []
    for name, want, got, tol, digits, source in cases:
        off = (got / want - 1) * 100
        out.append(dict(name=t(name), want=want, got=float(got), off=float(off), tol=tol, ok=bool(abs(off) <= tol), digits=digits, source=source))
    return out
