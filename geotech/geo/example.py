"""The example project: invented data of a small site, to see every part of the app at work."""
from __future__ import annotations

from geo import ground
from geo.model import Hole, LabTest, Layer, Project, Sample, Section, Trial, Water


def project() -> Project:
    p = Project("Beispiel Neubau Lagerhalle", "2026-001", "Musterbau GmbH", "")
    d = "02.03.2026"

    def boring(i, x, y, z, layers, water, samples=()):
        return Hole(f"h{i}", f"BK{i}", "BK", 500000 + x, 5700000 + y, z, d, [Layer(*la) for la in layers],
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
            u.qc, u.kf, u.source = 15.0, 1e-3, u.source + " / qc, kf: Annahme"
        elif u.group == "SU" and u.name.startswith("Feinsand"):
            u.kf, u.source = 2e-5, u.source + " / kf: Annahme"
    p.sections = [Section("q1", "A–A'", ["h1", "h5", "h3"], 5), Section("q2", "B–B'", ["h1", "h2"], 5)]
    p.lab = [LabTest("l1", "P1", "h1", 2.2, [[.002, 2], [.0063, 4], [.02, 6], [.063, 11], [.125, 48], [.25, 93], [.5, 99], [1, 100]], None, 21, 18.5),
             LabTest("l2", "SP1", "h1", 5.2, [], 19, 31, 16)]
    p.calc["infiltration"] = {"place": "h5", "au": 200.0, "area": 40.0, "f_place": .8, "method": "small", "rain": [[10.0, 220.0], [30.0, 115.0], [60.0, 72.0], [120.0, 43.0], [240.0, 25.0], [360.0, 18.5], [720.0, 11.0], [1440.0, 6.3]]}  # no real place
    p.trials = [Trial("v1", "SP1 Scherversuch", "shear", "h1", 5.2, {"rows": [[50.0, 34.0, 29.0], [100.0, 60.0, 53.0], [200.0, 111.0, 98.0]]}),
                Trial("v2", "SP1 Kompression", "oedometer", "h1", 5.2, {"rows": [[0.0, 0.0], [25.0, .16], [50.0, .29], [100.0, .50], [200.0, .79], [400.0, 1.16],
                                                                                  [100.0, 1.08]], "h0": 20.0, "s0": 50.0, "s1": 150.0}),
                Trial("v3", "P1 Proctor", "proctor", "h1", 2.2, {"rows": [[6.1, 1.71, None], [8.0, 1.77, None], [10.2, 1.83, None], [12.1, 1.81, None], [14.3, 1.74, None]],
                                                                 "rho_s": 2.65})]
    return p
