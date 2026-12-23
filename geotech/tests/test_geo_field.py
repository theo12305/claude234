"""Field tests, cone penetration test, filter rules, readings over time and the IFC file."""
import io
import math

import pytest

from geo import benchmarks, cpt, example, fieldtrials, filters, ground, ifc, model, series, trials
from geo.calc.trace import Refusal
from geo.draw import field_sheets, lab_sheets, scene


def test_plate_as_published():
    fits = fieldtrials.plate(benchmarks.PLATE).figure["fits"]
    assert [round(v, 3) for v in fits[0][0]] == [.227, 12.569, -9.428]
    assert [round(v, 3) for v in fits[1][0]] == [2.619, 6.931, -8.134]


def test_pumping_test_finds_its_own_curve():
    minutes = [1, 2, 5, 10, 30, 100, 300, 1000]
    s = fieldtrials.theis(2e-3, 3e-4, .005, 25, [m * 60 for m in minutes])
    e = fieldtrials.pump([[m, float(v)] for m, v in zip(minutes, s)], 5, 25, 10)
    assert e.apply["kf"] == 2.0e-4 and e.figure["jacob"]


def test_unconfined_well_formula():
    """Dupuit-Thiem: Q = pi k (h2² - h1²) / ln(r2 / r1)."""
    k, top, q = 4e-4, 9.0, .006
    h = [math.sqrt(top ** 2 - q * math.log(200 / r) / (math.pi * k)) for r in (5, 20, 80)]
    e = fieldtrials.thiem([[r, top - v] for r, v in zip((5, 20, 80), h)], 6, None, top)
    assert e.apply["kf"] == 4.0e-4 and e.figure["reach"] == pytest.approx(200, rel=1e-6)


@pytest.mark.parametrize("kind, data", [
    ("plate", {"rows": [[.1, 1], [.2, 2]]}), ("plate", {"rows": [[0, 0], [100, 1], [200, 2], [300, 3], [400, 4]]}), ("thiem", {"rows": [[10, 1], [30, .5]], "q": 5, "thick": 3, "depth": 4}),
    ("thiem", {"rows": [[10, .5], [30, 1]], "q": 5, "thick": 3}), ("pump", {"rows": [[1, 1], [2, .5], [3, .4], [4, .3]], "q": 5, "r": 3}),
    ("slug", {"rows": [[0, .1], [5, .2], [9, .3]]}), ("slug", {"rows": [[0, .3], [5, .2], [9, .1]], "rc": 60, "rw": 50, "length": 2})])
def test_refusals(kind, data):
    with pytest.raises(Refusal):
        trials.evaluate(kind, data)


def _cone():
    h = next(h for h in example.project().holes if h.kind == "CPT")
    return h, [[z, q, *r[1:]] for (z, q), r in zip(h.probe, h.friction)]


def test_cone_layers():
    h, rows = _cone()
    r = cpt.evaluate(rows, 3.1)
    assert [la.bottom for la in r.layers] == pytest.approx([1.4, 5.0, 8.2, 12.0], abs=.31)
    sand, clay = r.layers[1], r.layers[2]
    assert sand.phi and not sand.cu and clay.cu and not clay.phi and sand.kf > 100 * clay.kf
    assert clay.cu == pytest.approx((1.5 * 1.05 + .2 * .19 - .12) * 1000 / 16, rel=.15)
    assert field_sheets.cpt_sheet(h.name, r, 3.1).svg()


def test_cone_mean_per_unit():
    assert cpt.means([[.5, 2], [1.0, 4], [1.5, 10], [2.0, 20]], [("a", 0, 1.2), ("b", 1.2, 3), ("c", 5, 6)]) == [("a", 3.0, 2), ("b", 15.0, 2)]


def test_cone_files():
    gef = "#GEFID = 1, 1, 0\n#COLUMN = 3\n#COLUMNINFO = 1, m, sondeerlengte, 1\n#COLUMNINFO = 2, MPa, conusweerstand, 2\n#COLUMNINFO = 3, MPa, wrijving, 3\n#COLUMNVOID = 3, -9999\n#EOH =\n.5 2.5 .02\n1.0 3.5 -9999\n"
    rows, _ = cpt.read("a.gef", gef.encode())
    assert rows == [[.5, 2.5, 20.0, None], [1.0, 3.5, None, None]]
    rows, _ = cpt.read("a.csv", "Tiefe [m];qc [MPa];fs [kPa]\n0,5;2,5;20\n1,0;3,5;25\n".encode())
    assert [r[:3] for r in rows] == [[.5, 2.5, 20.0], [1.0, 3.5, 25.0]]
    with pytest.raises(ValueError):
        cpt.read("a.gef", b"nothing")


def test_filter_limits():
    """NRCS NEH 633, examples 26-1 to 26-4; the published numbers are read from a graph."""
    bases = [(benchmarks.SILT, .54, .1),
             ([(76.2, 100), (25.4, 90), (9.5, 82), (4.75, 78), (2, 72), (.85, 66), (.425, 54), (.15, 32), (.075, 20), (.005, 4), (.002, 2)], 2.2, .13),
             ([(76.2, 100), (25.4, 73), (19, 66), (12.7, 59), (4.75, 47), (.425, 34), (.25, 31), (.075, 28), (.05, 26), (.02, 25), (.005, 18), (.002, 13)], .7, .1),
             ([(.85, 100), (.425, 94), (.25, 44), (.106, 14), (.05, 12), (.02, 10), (.005, 7), (.002, 4)], 1.56, .48)]
    for i, (base, top, low) in zip((1, 3, 2, 4), bases):
        kind, _, a, b = filters.limits(base)
        assert kind == i and a == pytest.approx(top, rel=.07) and b == pytest.approx(low, rel=.1)


def test_internal_stability():
    steady = [(.1 * 2 ** i, 100 * (2 ** i / 128) ** .5) for i in range(8)]
    gap = [(.1, 0), (.2, 10), (5, 11), (10, 60), (20, 100)]
    assert filters.kenney_lau(steady)[0] >= .99 and filters.kenney_lau(gap)[0] < .5


def test_settlement_forecast():
    """Readings on s = t / (a + b t) give 1 / b back."""
    rows = [[f"2026-01-{d:02d}", d - 1 and (d - 1) / (.8 + .025 * (d - 1))] for d in (1, 3, 6, 10, 15, 20, 25, 31)]
    e = series.evaluate("settlement", rows)
    assert e.forecast[1][-1] < 40 and any("40,0 mm" in v for _, v in e.values)


def test_series_limits():
    rows = [["2026-01-01", 3.0], ["2026-02-01", 2.0]]
    assert [series.evaluate("water", rows, w, a).level for w, a in ((1.5, 1), (2.5, 1), (2.5, 2.2))] == [0, 1, 2]    # levels below ground: smaller is worse
    assert series.evaluate("level", [["2026-01-01", 50], ["2026-02-01", 51.2]], 51, 52).level == 1
    rows, notes = series.read("a.csv", "Datum;Uhrzeit;Wasserstand\n01.02.2026;12:00;2,5\n01.01.2026;12:00;2,7\nx;;\n".encode())
    assert rows == [["2026-01-01T12:00", 2.7], ["2026-02-01T12:00", 2.5]] and notes


def test_ifc_file():
    p = example.project()
    data = ifc.export(p, ground.build(p)).decode("ascii")
    assert data.startswith("ISO-10303-21;") and data.rstrip().endswith("END-ISO-10303-21;")
    assert "IFC4" in data and data.count("IFCTRIANGULATEDFACESET(") >= 3
    ids = [ln.split("=")[0] for ln in data.splitlines() if ln.startswith("#")]
    assert len(ids) == len(set(ids))
    assert data.replace(data[data.index("FILE_NAME"):data.index("FILE_SCHEMA")], "") == (again := ifc.export(p, ground.build(p)).decode("ascii")).replace(again[again.index("FILE_NAME"):again.index("FILE_SCHEMA")], "")


def test_project_file_keeps_new_data():
    p = example.project()
    q = model.from_json(model.to_json(p))
    assert q.series == p.series and next(h for h in q.holes if h.kind == "CPT").friction == next(h for h in p.holes if h.kind == "CPT").friction


def test_charts():
    for trial in example.project().trials:
        s = lab_sheets.sheet(trial.kind, trial.name, trials.evaluate(trial.kind, trial.data))
        assert s is None or s.svg()
    assert io.BytesIO(scene.pdf([field_sheets.series_sheet([("a", "water", series.evaluate("water", [["2026-01-01", 3.0], ["2026-02-01", 2.0]]))])], "x")).read(4) == b"%PDF"
