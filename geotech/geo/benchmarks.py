"""Examples with a known solution. The page "Prüfung" shows them, tests/test_calc.py runs them."""
from __future__ import annotations

import math

from geo import trials
from geo.calc import consolidation, dewatering, footing, group, heave, infiltration, pitwall, slope, uplift, wall
from geo.calc.trace import FACTORS, Soil, stress
from geo.i18n import t


_NJIT = group.Footing("", 0, 0, 12, 12, 1, 1)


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


def _time(days: float) -> float:
    """4 m of clay open on both sides, cv 0.75 m²/a, final settlement 125 mm."""
    kf = .75 / 365 / 86400 * 10 / 1000
    return 125 * consolidation.Solver([consolidation.Stratum("", 0, 4, 1, kf)], True, True, lambda z: 1.0).degree(days)


def _drain(years: float) -> float:
    """Band drains 100 x 5 mm, 1.5 m triangular, ch 1.5 m²/a: radial consolidation."""
    return consolidation.Drains(1.5, consolidation.band(.1, .005)).degree(1.5, years)


def _walz(support: str) -> pitwall.State:
    """H = 10 m, anchor 2 m deep, gamma 18, phi 35°, delta_a = phi / 2 (K 0.235); the published K_pgh 6.56 at the published embedment."""
    pit = pitwall.Pit("sheet", 10, 2, 0, support, p=10, kappa=2 / 3, delta_a=.5, weight=0)
    e = 2.12 if support == "free" else 3.65
    return pitwall.state([Soil("", 0, 40, 18, 10, 35, 0)], pit, FACTORS["BS-T"], e)


def _girders() -> pitwall.State:
    pit = pitwall.Pit("soldier", 7, .7, 10, "free", p=20, girder=.4, spacing=2.5, weight=.93 / 2.5)
    return pitwall.state([Soil("", 0, 30, 20, 11, 35, 0)], pit, FACTORS["BS-T"], 2.0)


def _inflow(kf: float, height: float, s: float, a: float, b: float) -> float:
    """Inflow with 10 % and 20 % allowance as in both design reports [l/s]."""
    return dewatering.design(dewatering.Aquifer(kf, 0, height), a, b, s, 1).q_max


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
        ("Wasserhaltung 190 × 4 m, H = 5 m, s = 2 m: Q_max [l/s]", 39.6, _inflow(5e-4, 5, 2, 190, 4), .5, 1, "UVP-Verbund, Kap. 11.5, Anlage 5.2.1"),
        ("Wasserhaltung, A_RE = 10 m: Q_max [l/s]", 1.077, _inflow(1e-5, 6, 2.5, 10 * math.sqrt(math.pi), 10 * math.sqrt(math.pi)), .5, 3, "Regierung von Schwaben, 15.6, Anlage 5.1.1"),
        ("Spannung unter der Mitte, 12 × 12 ft, z = 6 ft [tsf]", 2.804, 4 * float(group.factor(_NJIT, 0, 0, 6.0)), .2, 3, "NJIT CE 443, Example 1"),
        ("Spannung unter dem Nachbarfundament [tsf]", .226, 4 * float(group.factor(_NJIT, 12, 0, 6.0)), .5, 3, "NJIT CE 443, Example 1"),
        ("Zeitsetzung, Ton 4 m, nach 1 Jahr [mm]", 61.0, _time(365), .5, 1, "King Saud University, CE 481"),
        ("Vertikaldräns: F(n)", 2.42, consolidation.Drains(1.5, consolidation.band(.1, .005)).mu, .5, 2, "CEDD Port Works Design Manual 3, D.2"),
        ("Vertikaldräns: U_h nach 1,05 Jahren", .88, _drain(1.05), .5, 2, "CEDD Port Works Design Manual 3, D.2"),
        ("Erdwiderstand φ = 35°, δ = −23,3°: K_pgh", 7.262, pitwall.kpgh(35, 70 / 3), .1, 3, "HTW Dresden, Übung Spundwand"),
        ("Anker nach Walz (TU München), frei aufgelagert: A_h [kN/m]", 169.34, _walz("free").g.a, .5, 2, "EAB-Seminar TU München 2006, Anhang A"),
        ("Einspannung nach Walz: A_h [kN/m]", 154.37, _walz("fixed").g.a, .5, 2, "EAB-Seminar TU München 2006, Anhang A"),
        ("Trägerbohlwand: A_h,G [kN/m]", 78.757, _girders().g.a, .5, 2, "HTW Dresden, Übung Trägerbohlwand"),
        ("Einzelträger: E_ph [kN]", 301.422, .9 * 20 * 7.12 * 2 * pitwall.girder_width(2, .4, 35), .5, 1, "HTW Dresden, Übung Trägerbohlwand"),
        ("Tiefe Gleitfuge: A_max [kN/m]", 566.805, pitwall.kranz(1560.466, 204.217, 79.033, 109.415, 16.22, 35, 20), .5, 1, "HTW Dresden, Übung Tiefe Gleitfuge"),
        ("Mulde, Ausgabe 2005: V [m³]", 4.50, infiltration.trough_volume(150, 15, 5.26e-5 / 2, 60, 87, 1.2), .5, 2, "Stadt Frankenthal, Studernheim West"),
        ("Mulde, Ausgabe 2024: A_S [m²]", 147.7, infiltration.trough_area(849, .2, 6e-7, 1440, 4.4, 1.2, False), .5, 1, "Stadt Templin, Herzfelde"),
        ("Rigole, Ausgabe 2024: L [m]", 54.50, infiltration.trench_length(11006, 6, 1.2, .95, infiltration.Rate(1e-5, False), 360, 16.7, 1.2), .5, 2, "Stadt Templin, Herzfelde"),
        ("Rigole, Ausgabe 2005: L [m]", 79.0, infiltration.trench_length(330, 1.75, .3, .35, infiltration.rate(1e-5, True), 60, 152.2, 1.2, 3.95 / 4320), .5, 1,
         "LBM Rheinland-Pfalz, L 369"),
        ("Rigole mit Rohr: L [m]", 12.8, infiltration.trench_length(993, 2, 2, infiltration.storage(2, 2, .35, .3, .32, 1), infiltration.rate(3e-4, True), 20, 186.7, 1.2),
         .5, 1, "Stadt Freilassing, Mitterfeld"),
        ("Schacht, Ausgabe 2005: z [m]", 1.996, infiltration.shaft_depth(100, 1.5, 1.76, 5.3e-5 / 2, 60, 110, 1.1), .5, 3, "Stadt Frankenthal, Studernheim"),
        ("Umströmte Wand, breite Baugrube: h_m [m]", 1.231, heave.seepage(4, 8, None).mean(8, 2), 1.0, 3, closed),
    ]
    out = []
    for name, want, got, tol, digits, source in cases:
        off = (got / want - 1) * 100
        out.append(dict(name=t(name), want=want, got=float(got), off=float(off), tol=tol, ok=bool(abs(off) <= tol), digits=digits, source=source))
    return out
