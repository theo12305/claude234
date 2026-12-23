"""The example project: invented data of a small site, to see every part of the app at work."""
from __future__ import annotations

import math

from geo import ground
from geo.i18n import language, t
from geo.model import Hole, LabTest, Layer, Project, Sample, Section, Series, Trial, Water

# the words of the example in English, as somebody would write them in an English log
_WORDS = {"Beispiel Neubau Lagerhalle": "Example new warehouse", "Musterbau GmbH": "Sample Construction Ltd", "Mutterboden, humos": "Topsoil, humic",
          "Auffüllung (Sand, kiesig, schwach schluffig)": "Fill (sand, gravelly, slightly silty)", "Auffüllung (Sand, kiesig)": "Fill (sand, gravelly)",
          "Feinsand, schwach schluffig": "Fine sand, slightly silty", "Torf, schwach schluffig": "Peat, slightly silty", "Ton, schluffig": "Clay, silty", "Kies, sandig": "Gravel, sandy",
          "dunkelbraun": "dark brown", "schwarzbraun": "black-brown", "graubraun": "grey-brown", "grau": "grey", "braun": "brown", "Filterkies 0/8": "Filter gravel 0/8",
          "SP1 Scherversuch": "SP1 direct shear", "SP1 Kompression": "SP1 oedometer", "Planum Achse 2": "Subgrade axis 2", "GWM 1 Slugtest": "GWM 1 slug test",
          "Setzungspegel S1": "Settlement marker S1"}


def _w(word: str) -> str:
    return word if language() == "de" else _WORDS.get(word, word)


def project() -> Project:
    """The example in the language of the page. All numbers are the same in both."""
    p = Project(_w("Beispiel Neubau Lagerhalle"), "2026-001", _w("Musterbau GmbH"), "")
    d = "02.03.2026"

    def boring(i, x, y, z, layers, water, samples=()):
        return Hole(f"h{i}", f"BK{i}", "BK", 500000 + x, 5700000 + y, z, d, [Layer(la[0], _w(la[1]), *la[2:5], *map(_w, la[5:6]), *la[6:]) for la in layers],
                    [Water(w, k, d) for w, k in water], "ja", [Sample(*s) for s in samples])
    top = "Mutterboden, humos"
    p.holes = [
        boring(1, 10, 10, 52.40, [(.4, top, "Mu", "", "OH", "dunkelbraun"),
                                  (1.5, "Auffüllung (Sand, kiesig, schwach schluffig)", "A[S,g,u']", "locker", "", "grau"),
                                  (4.2, "Feinsand, schwach schluffig", "", "mitteldicht", "SU", "braun", "o"),
                                  (7.8, "Ton, schluffig", "", "steif", "TL", "grau", "+"),
                                  (15.0, "Kies, sandig", "", "dicht", "GW", "graubraun", "o")],
               [(3.4, "angebohrt"), (2.9, "ruhe")], [(2.0, 2.3, "g", "P1"), (5.0, 5.3, "u", "SP1")]),
        boring(2, 58, 14, 51.90, [(.3, top, "Mu", "", "OH", "dunkelbraun"), (3.6, "Feinsand, schwach schluffig", "", "mitteldicht", "SU", "braun", "o"),
                                  (4.5, "Torf, schwach schluffig", "", "weich", "HN", "schwarzbraun"),
                                  (7.1, "Ton, schluffig", "", "steif", "TL", "grau", "+"), (14.0, "Kies, sandig", "", "dicht", "GW", "graubraun", "o")],
               [(2.4, "ruhe")], [(3.7, 4.0, "g", "P2")]),
        boring(3, 50, 52, 52.70, [(.4, top, "Mu", "", "OH", "dunkelbraun"), (5.1, "Feinsand, schwach schluffig", "", "mitteldicht", "SU", "braun", "o"),
                                  (8.3, "Ton, schluffig", "", "steif", "TL", "grau", "+"), (13.0, "Kies, sandig", "", "dicht", "GW", "graubraun", "o")],
               [(3.2, "ruhe")]),
        boring(4, 8, 48, 53.10, [(.4, top, "Mu", "", "OH", "dunkelbraun"),
                                 (1.2, "Auffüllung (Sand, kiesig)", "A[S,g]", "locker", "", "grau"),
                                 (4.6, "Feinsand, schwach schluffig", "", "mitteldicht", "SU", "braun", "o"), (8.0, "Ton, schluffig", "", "steif", "TL", "grau", "+")],
               [(3.6, "ruhe")]),
        boring(5, 32, 31, 52.60, [(.4, top, "Mu", "", "OH", "dunkelbraun"), (4.7, "Feinsand, schwach schluffig", "", "mitteldicht", "SU", "braun", "o"),
                                  (7.9, "Ton, schluffig", "", "steif", "TL", "grau", "+"), (12.0, "Kies, sandig", "", "dicht", "GW", "graubraun", "o")],
               [(3.1, "ruhe")]),
    ]
    blows = [1, 1, 2, 2, 3, 4, 5, 6, 6, 7, 8, 8, 9, 8, 7, 8, 9, 10, 9, 8, 7, 6, 4, 3, 3, 3, 4, 3, 4, 4, 4, 5, 4, 5, 5, 4, 5, 6, 9, 15, 19, 24, 27, 31]
    p.holes.append(Hole("h6", "DPH1", "DPH", 500012, 5700013, 52.45, d, probe=[[round(.2 * (i + 1), 1), float(n)] for i, n in enumerate(blows)]))
    p.units = ground.suggest_units(p)
    for u in p.units:
        if u.group == "GW":
            u.qc, u.kf, u.source = 15.0, 1e-3, u.source + " / qc, kf: " + t("Annahme")
        elif u.group == "SU":
            u.kf, u.source = 2e-5, u.source + " / kf: " + t("Annahme")
    p.sections = [Section("q1", "A–A'", ["h1", "h5", "h3"], 5), Section("q2", "B–B'", ["h1", "h2"], 5)]
    p.lab = [LabTest("l1", "P1", "h1", 2.2, [[.002, 2], [.0063, 4], [.02, 6], [.063, 11], [.125, 48], [.25, 93], [.5, 99], [1, 100]], None, 21, 18.5),
             LabTest("l2", "SP1", "h1", 5.2, [], 19, 31, 16),
             LabTest("l3", _w("Filterkies 0/8"), "", None, [[.063, 1], [.125, 3], [.25, 10], [.5, 25], [1, 42], [2, 61], [4, 80], [8, 98], [16, 100]])]
    p.calc["infiltration"] = {"place": "h5", "au": 200.0, "area": 40.0, "f_place": .8, "method": "small", "rain": [[10.0, 220.0], [30.0, 115.0], [60.0, 72.0], [120.0, 43.0], [240.0, 25.0], [360.0, 18.5], [720.0, 11.0], [1440.0, 6.3]]}  # no real place
    p.trials = [Trial("v1", _w("SP1 Scherversuch"), "shear", "h1", 5.2, {"rows": [[50.0, 34.0, 29.0], [100.0, 60.0, 53.0], [200.0, 111.0, 98.0]]}),
                Trial("v2", _w("SP1 Kompression"), "oedometer", "h1", 5.2, {"rows": [[0.0, 0.0], [25.0, .16], [50.0, .29], [100.0, .50], [200.0, .79], [400.0, 1.16],
                                                                                  [100.0, 1.08]], "h0": 20.0, "s0": 50.0, "s1": 150.0}),
                Trial("v3", "P1 Proctor", "proctor", "h1", 2.2, {"rows": [[6.1, 1.71, None], [8.0, 1.77, None], [10.2, 1.83, None], [12.1, 1.81, None], [14.3, 1.74, None]],
                                                                 "rho_s": 2.65}),
                Trial("v4", _w("Planum Achse 2"), "plate", "h1", .5, {"dia": 300.0, "need_ev2": 45.0, "ratio": 2.6, "rows": [
                    [.01, 0.0], [.08, .75], [.16, 1.62], [.24, 2.41], [.32, 3.18], [.42, 4.09], [.5, 4.83], [.25, 4.55], [.12, 4.16], [.01, 3.12],
                    [.08, 3.55], [.16, 3.98], [.24, 4.31], [.32, 4.6], [.42, 4.92]]}),
                Trial("v5", _w("GWM 1 Slugtest"), "slug", "h5", 4.2, {"rc": 25.0, "rw": 60.0, "length": 2.0, "rows": [
                    [0.0, .62], [5.0, .47], [10.0, .36], [15.0, .27], [20.0, .205], [30.0, .119], [40.0, .068], [50.0, .04]]})]
    p.holes.append(_sounding(d))
    p.calc["cpt.h7"] = {"gw": 3.1}
    p.series = [Series("m1", "GWM 1", "water", "h5", [["2025-10-15", 3.62], ["2025-11-14", 3.48], ["2025-12-16", 3.21], ["2026-01-15", 2.94], ["2026-02-13", 2.71], ["2026-03-16", 2.58],
                                                      ["2026-04-15", 2.66], ["2026-05-15", 2.89], ["2026-06-16", 3.07], ["2026-07-15", 3.28], ["2026-08-14", 3.45], ["2026-09-15", 3.57]], 2.6, 2.3),
                Series("m2", _w("Setzungspegel S1"), "settlement", "", [["2026-04-01", 0.0], ["2026-04-08", 4.1], ["2026-04-15", 7.2], ["2026-04-29", 11.9], ["2026-05-13", 15.2], ["2026-06-10", 19.8],
                                                                    ["2026-07-08", 22.7], ["2026-08-05", 24.8], ["2026-09-02", 26.3]], 30.0, 40.0)]
    return p


def _sounding(day: str) -> Hole:
    """A made-up cone penetration test: loam, sand, clay, sand, with a slight scatter."""
    parts = [(0.0, 1.4, 1.1, 38, 0), (1.4, 5.0, 11.0, 75, 0), (5.0, 8.2, 1.5, 62, 140), (8.2, 12.0, 19.0, 120, 0)]     # from, to, qc, fs, excess pore pressure
    probe, friction = [], []
    for i in range(1, 121):
        z = round(i * .1, 1)
        a, b, qc, fs, du = next(v for v in parts if z <= v[1])
        edge = min(1.0, .55 + (z - a), .55 + (b - z)) if qc > 5 else 1.0
        wave = 1 + .10 * math.sin(2.3 * i) + .06 * math.sin(.7 * i + 1)
        probe.append([z, round(qc * edge * wave * (1 + .03 * (z - a)), 2)])
        friction.append([z, round(fs * edge * (1 + .08 * math.sin(1.9 * i)), 1), round(max(z - 3.1, 0) * 9.81 + du * (1 + .1 * math.sin(i)), 1)])
    return Hole("h7", "CPT1", "CPT", 500030, 5700020, 52.3, day, probe=probe, friction=friction)
