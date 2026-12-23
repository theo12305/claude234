"""Examples with a known solution. The page "Prüfung" shows them, tests/test_calc.py runs them."""
from __future__ import annotations

import math

import numpy as np

from geo import cpt, fieldtrials, filters, labtrials, trials
from geo.calc import beam, consolidation, dewatering, footing, group, heave, infiltration, pitwall, slipline, slope, uplift, wall
from geo.calc.trace import FACTORS, Soil, stress
from geo.i18n import t


_NJIT = group.Footing("", 0, 0, 12, 12, 1, 1)


def _din4017() -> float:
    """Rectangular footing 4 x 5 m on three layers with groundwater in the base."""
    la = [Soil("1", 0, .5, 18, 8, 30, 0), Soil("2", .5, 3.5, 18.5, 11, 30, 0), Soil("3", 3.5, 5, 20, 12, 25, 5),
          Soil("4", 5, 8, 20, 10, 22.5, 2)]
    m = footing.averages(la, 2.0, 2.0, 4.0, False)
    return footing.resistance(5, 4, 2, m.phi, m.c, stress(la, 2.0, 2.0) / 2, m.gamma2)["R"]


PLATE = [[.01, 0], [.0836, 1.15], [.1615, 2.09], [.2517, 2.87], [.3289, 3.25], [.4224, 3.80], [.5011, 4.21], [.2532, 3.96], [.1243, 3.71], [.005, 2.59],
         [.0813, 3.23], [.1586, 3.53], [.2509, 3.79], [.3321, 3.99], [.4194, 4.13]]
# Oude Korendijk, observation wells at 30 m and 90 m: minutes, drawdown [m]; Q = 788 m³/d, aquifer 7 m thick
KORENDIJK = {30: [(.1, .040), (.25, .080), (.5, .130), (.7, .180), (1, .230), (1.4, .280), (1.9, .330), (2.33, .360), (2.8, .390), (3.36, .420), (4, .450), (5.35, .500), (6.8, .540),
                  (8.3, .570), (8.7, .580), (10, .600), (13.1, .640), (18, .680), (27, .742), (33, .753), (41, .779), (48, .793), (59, .819), (80, .855), (95, .873), (139, .915),
                  (181, .935), (245, .966), (300, .990), (360, 1.007), (480, 1.050), (600, 1.053), (728, 1.072), (830, 1.088)],
             90: [(1.5, .015), (2, .021), (2.16, .023), (2.66, .044), (3, .054), (3.5, .075), (4, .090), (4.33, .104), (5.5, .133), (6, .153), (7.5, .178), (9, .206), (13, .250),
                  (15, .275), (18, .305), (25, .348), (30, .364), (40, .404), (53, .429), (60, .444), (75, .467), (90, .494), (105, .507), (120, .528), (150, .550), (180, .569),
                  (248, .593), (301, .614), (363, .636), (422, .657), (542, .679), (602, .688), (680, .701), (785, .718), (845, .716)]}
SILT = [(2, 100), (.075, 90), (.05, 80), (.02, 60), (.005, 40), (.002, 32)]     # base soil of NRCS example 26-1


def _korendijk() -> float:
    """Mean deviation of both wells from the Theis curve with the parameters published for AQTESOLV [m]."""
    off = [fieldtrials.theis(66.086 * 7 / 86400, 2.541e-5 * 7, 788 / 86400, r, [m * 60 for m, _ in rows]) - [s for _, s in rows] for r, rows in KORENDIJK.items()]
    return float(np.sqrt((np.concatenate(off) ** 2).mean()))


def _slug() -> float:
    """Pipe and filter 50 mm in radius, 8 m long; .59 m after 1 min, .245 m after 3 min: m/d."""
    return _kf("slug", {"rows": [[60, .59], [120, (.59 * .245) ** .5], [180, .245]], "rc": 50, "rw": 50, "length": 8}, "kf") * 86400


def _kf(kind: str, data: dict, name: str = "k (T)") -> float:
    """Permeability of a trial [m/s], as printed with three digits."""
    return float(dict(trials.evaluate(kind, data).values)[name].split()[0])


def _plate(i: int) -> float:
    (_, a1, a2), _ = fieldtrials.plate(PLATE).figure["fits"][i]
    return 1.5 * 150 / (a1 + a2 * .5011)


def _thiem() -> float:
    return 788 / (2 * math.pi * -fieldtrials.thiem([[30, 1.088], [90, .716]], 788 / 86.4, 7).figure["fit"][0])


def _cone() -> float:
    """Minnesota DOT: qc 3500 psi, u2 3 psi, a = .8, fs 17 psi, both stresses 5 psi, pa 14.5 psi."""
    k = 100 / 14.5
    return float(cpt.index(*(np.array([v * k]) for v in (3500 + 3 * .2, 17, 5, 5)))[0][0])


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


def _lateral(dia: float, length: float, ei: float, nh: float, h: float, fixed: bool = False) -> beam.Line:
    """Pile with k_s · D = nh · z [kN/m² per m of depth]."""
    return beam.solve(np.linspace(0, length, 241), ei, lambda z: nh * z, forces=[(0, h)], fixed_turn=fixed)


def _endless() -> float:
    """1000 kN on a very long beam: M = P / (4 lambda)."""
    x = np.linspace(-40, 40, 801)
    return -beam.solve(x, 1e5, lambda _: 5e4, forces=[(400, 1000)]).m.min()


def _janbu() -> float:
    """ACADS 3(a): safety on the given slip line through the weak layer."""
    a, weak = Soil("1", 0, 1, 18.84, 8.84, 20, 28.5), Soil("2", 0, 1, 18.84, 8.84, 10, 0)
    m = slope.Model([(20, 27.75), (43, 27.75), (67.5, 40), (84, 40)], [(a, [(20, 27), (84, 27)]), (weak, [(20, 26.5), (84, 26.5)]), (a, [(20, 20), (84, 20)])])
    return 1 / slipline.utilisation(m, [(41.85, 27.75), (44, 26.5), (63.5, 27), (73.31, 40)], slope._strength(m, False, 1), 1, 400)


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
        ("Plattendruckversuch: Ev1 [MN/m²]", 28.7, _plate(0), .5, 1, "HMP, Protokoll nach DIN 18134"),
        ("Plattendruckversuch: Ev2 [MN/m²]", 78.8, _plate(1), .5, 1, "HMP, Protokoll nach DIN 18134"),
        ("Pumpversuch, stationär: T [m²/d]", 370.0, _thiem(), .5, 0, "Kruseman und de Ridder, Oude Korendijk"),
        ("Pumpversuch, Theis: mittlere Abweichung [m]", .05006, _korendijk(), 1.0, 4, "AQTESOLV, Oude Korendijk"),
        ("Slugtest nach Hvorslev: kf [m/d]", .50, _slug(), 1.0, 2, "The Groundwater Project"),
        ("Durchlässigkeit, konstante Druckhöhe: kf [cm/s]", 3.95e-3, _kf("kconst", {"rows": [[300, 350, 50]], "length": 30, "area": 177}) * 100, .5, 5, "University of Basrah, Example 7.1"),
        ("Durchlässigkeit, fallende Druckhöhe: kf [cm/s]", 2.27e-3, _kf("kfall", {"rows": [[0, 50], [180, 30]], "length": 20, "area": 10, "pipe": .4}) * 100, .5, 5, "University of Basrah, Example 7.2"),
        ("Triaxialversuch CU: φ' [°]", 26.5, labtrials.triaxial([[150, 100, 88]]).apply["phi"], .5, 1, "King Saud University, CE 481"),
        ("Drucksondierung: Qtn", 353.29, _cone(), .5, 1, "Minnesota DOT 64605"),
        ("Filter für Schluff: max D15 [mm]", .54, filters.limits(SILT)[2], 3.0, 2, "NRCS, Example 26-1"),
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
        ("Pfahl quer, H = 25 kN: Kopfverschiebung [mm]", 20.8, _lateral(.4, 24.19, 3.3e7 * math.pi * .4 ** 4 / 64, 500, 25).w[0] * 1000, .5, 1, "gemsoftware.ai, Example 2"),
        ("Pfahl quer, H = 25 kN: max M [kNm]", 46.7, _lateral(.4, 24.19, 3.3e7 * math.pi * .4 ** 4 / 64, 500, 25).m.max(), .5, 1, "gemsoftware.ai, Example 2"),
        ("Pfahl quer, Kopf eingespannt: M [kNm]", -271.1, _lateral(.6, 7.5, 31529e3 * math.pi * .6 ** 4 / 64, 30e3, 200, True).m[0], 1.0, 1, "Rocscience, RSPile Verification"),
        ("Balken auf Boden, Einzellast in der Mitte: M [kNm]", 420.448, _endless(), .1, 1, "Hetényi"),
        ("Gleiten auf schwacher Schicht, Janbu: η", 1.197, _janbu(), .5, 3, "ACADS 3(a), GeoStudio Verification 2.8"),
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
