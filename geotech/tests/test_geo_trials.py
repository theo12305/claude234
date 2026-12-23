"""Laboratory trials against hand calculations, uplift against its own balance."""
import math

import pytest

from geo import trials
from geo.calc import uplift, wall
from geo.calc.trace import Refusal, Soil
from geo.model import Project, ProjectError, Trial, from_json, to_json


def test_shear():
    e = trials.shear([[50, 41, None], [100, 71, None], [200, 136, None]])
    # by hand: slope (n Σxy − Σx Σy) / (n Σx² − (Σx)²) = (3 · 36350 − 350 · 248) / (3 · 52500 − 122500)
    assert e.figure["line"] == pytest.approx((math.degrees(math.atan(22250 / 35000)), 248 / 3 - 22250 / 35000 * 350 / 3))
    e = trials.shear([[50, 20, 19], [100, 50, 44], [200, 110, 90]])
    assert e.apply["c"] == 0 and e.apply["phi"] == round(math.degrees(math.atan(28000 / 52500)), 1)
    with pytest.raises(Refusal):
        trials.shear([[50, 41, None]])


def test_proctor():
    e = trials.proctor([[8, 1.78, None], [10, 1.86, None], [12, 1.91, None], [14, 1.88, None], [16, 1.80, None]])
    assert e.figure["opt"] == pytest.approx((12.24, 1.911), abs=.03)
    moist = trials.proctor([[w, None, r * (1 + w / 100)] for w, r in ((8, 1.78), (10, 1.86), (12, 1.91), (14, 1.88), (16, 1.80))])
    assert moist.figure["opt"] == pytest.approx(e.figure["opt"])
    with pytest.raises(Refusal):  # still rising at the end
        trials.proctor([[8, 1.78, None], [10, 1.86, None], [12, 1.91, None]])
    assert any("Sättigung" in n for n in trials.proctor([[14, 1.90, None], [16, 1.95, None], [20, 1.90, None]], 2.65).notes)


def test_oedometer():
    rows = [[0, 0], [25, .2], [50, .34], [100, .55], [200, .82], [400, 1.14]]
    e = trials.oedometer(rows, 20, 100, 200)
    assert [m[2] for m in e.figure["moduli"]] == pytest.approx([2.5, 25 * 20 / .14 / 1000, 50 * 20 / .21 / 1000, 2000 / .27 / 1000, 4000 / .32 / 1000])
    assert e.apply == {"es": 7.4}
    back = trials.oedometer(rows + [[100, 1.08], [400, 1.15]], 20)
    assert [m[3] for m in back.figure["moduli"]] == [True] * 5 + [False] * 2
    assert "12,5" in back.answer
    assert not trials.oedometer(rows, 20, 100, 800).apply


def test_density_and_phases():
    e = trials.density(100, 200, 25, 2.7)
    v = dict(e.values)
    # by hand: ρd = 1.6; n = 1 − 1.6/2.7 = 0.407; e = 0.6875; Sr = 0.25 · 1.6 / 0.407 = 98 %; γr = 2.007 · 9.81
    assert (v["ρd"], v["n"], v["e"], v["Sr"]) == ("1,600 g/cm³", "0,407", "0,688", "98 %")
    assert e.apply == {"gamma": 19.6, "gamma_sub": round((1.6 + 11 / 27) * 9.81 - 10, 1)}
    # I_D = (1.7 − 1.5) / (1.8 − 1.5) · 1.8 / 1.7 = 0.706; D = 0.667
    v = dict(trials.density(100, 170, 0, 2.65, 1.5, 1.8).values)
    assert (v["I_D"], v["D"]) == ("0,71", "0,67")


def test_single_values():
    assert trials.water([[10, 32, 30]]).figure["w"] == pytest.approx(10)
    assert "2,650" in trials.grain([[50, 76.5, 166.5, 150]], 1.0).answer
    assert "5,0" in trials.loi([[10, 30, 29]]).answer
    e = trials.uniaxial([[0, 0], [5, 200], [10, 300], [20, 500]], 100, 50)  # still rising: counts at 15 % strain
    area = math.pi * 2500 / 4
    assert e.figure["peak"] == pytest.approx((15, (300 * .9 + 500 * .8) / 2 / area * 1000))


CLAY = [Soil("Sand", 0, 2, 17, 9.5, 32.5, 0), Soil("Ton", 2, 6, 20, 10, 25, 10, cohesive=True), Soil("Kies", 6, 12, 18, 10.5, 35, 0)]


def test_uplift_of_a_layer():
    r = uplift.layer(CLAY, 3, 6, 2)
    assert r.checks[0].mu == pytest.approx(1.05 * 40 / (.95 * 60))
    assert uplift.bases(CLAY, 3) == [6] and uplift.bases(CLAY, 6) == []
    assert uplift.layer(CLAY, 3, 6, r.head_allowed).checks[0].mu == pytest.approx(1)
    assert uplift.layer(CLAY, r.depth_allowed, 6, 2).checks[0].mu == pytest.approx(1)
    deep = uplift.layer(CLAY, 1, 6, -.5)
    assert deep.checks[0].mu == pytest.approx(1.05 * 65 / (.95 * 97))
    assert uplift.layer(CLAY, 5, 6, 2, flood=3).checks[0].mu == pytest.approx(1.05 * 40 / (.95 * 50))


def test_uplift_of_a_structure():
    r = uplift.structure(CLAY, 1, 8, 5, 4, 1200)
    assert r.checks[0].mu == pytest.approx(1.05 * 1200 / (.95 * 1200))
    assert uplift.structure(CLAY, 1, 8, 5, 4, 1200 + r.figure["lack"]).checks[0].mu == pytest.approx(1)
    assert uplift.structure(CLAY, r.head_allowed, 8, 5, 4, 1200).checks[0].mu == pytest.approx(1)
    rub = uplift.structure(CLAY, 1, 8, 5, 4, 1200, use_friction=True)
    sand = [Soil("Sand", 0, 9, 18, 10, 30, 0)]
    assert uplift.friction(sand, None, 4) == pytest.approx(18 * 8 * wall.kagh(30, 20) * math.tan(math.radians(20)))
    assert rub.checks[0].mu < r.checks[0].mu


def test_trials_in_the_project_file():
    p = Project("x", trials=[Trial("v1", "S1", "shear", "h1", 2.0, {"rows": [[50.0, 41.0, None]]})])
    assert from_json(to_json(p)) == p
    with pytest.raises(ProjectError):
        from_json(to_json(p).replace("41.0", "NaN"))
