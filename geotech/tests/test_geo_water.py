"""Heave, dewatering and infiltration against closed solutions, balances and each other. Published designs are in benchmarks.py."""
import math

import numpy as np
import pytest

from geo.calc import dewatering, heave, infiltration
from geo.calc.trace import Refusal, Soil

SAND = [Soil("Sand", 0, 25, 18, 11, 32.5, 0, es=20)]


@pytest.mark.parametrize("half,want", [(None, 1.231), (8, 1.593), (4, 1.902), (2, 2.348)])
def test_seepage_against_the_closed_solution_and_an_independent_grid(half, want):
    assert heave.seepage(4, 8, half).mean(8, 2) == pytest.approx(want, rel=.012)


def test_wall_with_equal_levels_is_symmetric():
    f = heave.seepage(3, 5, None, inner=0.0)
    toe = int(np.argmin(abs(f.y - 5)))
    assert (f.head[f.split - 1, toe] + f.head[f.split, toe]) / 2 == pytest.approx(1.5, abs=.01)
    assert f.head[f.split - 5, toe] + f.head[f.split + 4, toe] == pytest.approx(3, abs=.01)


def test_flow_is_continuous_through_layers():
    """A thin tight layer inside the narrow pit takes nearly the whole potential: one-dimensional flow."""
    f = heave.seepage(4, 8, 2, [(5, 1e-3), (6, 1e-7), (400, 1e-3)])
    assert f.mean(6, 1) == pytest.approx(4, rel=.03) and f.mean(5, 1) < .05


def test_heave_factors_and_needed_toe():
    r = heave.design(SAND, [1e-4], 0, 4, 4, 8, None, favourable=True)
    head = r.figure["body"][2]
    assert r.checks[0].mu == pytest.approx(1.45 * 10 * head * 2 / (.95 * 11 * 4 * 2))
    r = heave.design(SAND, [1e-4], 1, 4, 4, 5, 6)
    assert r.checks[0].mu > 1 and r.needed > 5
    assert heave.design(SAND, [1e-4], 1, 4, 4, r.needed, 6).checks[0].mu <= 1.01
    with pytest.raises(Refusal):
        heave.design(SAND, [1e-4], 1, 4, 4, 8, 6, base=7.5)


def test_layers_can_govern():
    two = [Soil("S", 0, 6, 18, 10, 32.5, 0), Soil("U", 6, 7, 19, 9, 27, 2, cohesive=True), Soil("G", 7, 20, 19, 11, 35, 0)]
    r = heave.design(two, [1e-4, 1e-7, 1e-3], 1, 4, 4, 8, 8)
    assert r.checks[1].mu > 1.5 * r.checks[0].mu
    # below the tight layer almost the full difference of 3 m acts on 2 m of sand (G' = 20) and 1 m of silt (9 kN/m²)
    assert r.figure["body"][0] == 7
    assert r.checks[1].mu == pytest.approx(1.9 * 10 * 3 / (.95 * 29), rel=.03)


def test_single_well_and_confined():
    a = dewatering.Aquifer(1e-4, 0, 12)
    r = dewatering.design(a, 20, 30, 4, 6)
    assert r.q == pytest.approx(11.628, rel=1e-4) and r.span[0] < r.q < r.span[1]
    c = dewatering.Aquifer(1e-3, 1, 14, roof=6)
    r = dewatering.design(c, 10, 10, 4, 4)
    assert r.q == pytest.approx(2 * math.pi * 1e-3 * 8 * 3 / math.log(3000 * 3 * math.sqrt(1e-3) / math.sqrt(100 / math.pi)) * 1000)
    with pytest.raises(Refusal):
        dewatering.design(c, 10, 10, 7, 4)


@pytest.mark.parametrize("roof", [None, 6.0])
def test_wells_meet_the_target_everywhere(roof):
    a = dewatering.Aquifer(1e-4, 2, 14, roof)
    r = dewatering.design(a, 30, 20, 5, 8, layers=SAND)
    xs, ys, z = r.grid
    inside = z[np.ix_(abs(ys) <= 10, abs(xs) <= 15)]
    assert inside.min() == pytest.approx(3, abs=.05) and inside.min() >= 2.99
    got = dewatering.design(a, 30, 20, 5, r.needed)
    assert got.checks[0].ok and (r.needed == 1 or not dewatering.design(a, 30, 20, 5, r.needed - 1).checks[0].ok)


def test_settlement_from_lowering():
    # 2 m lowering from 0: extra stress grows to 2 · (18 − 11) = 14 kN/m² at 2 m and stays: (14 · 2 / 2 + 14 · 23) / 20000 m
    assert dewatering.settlement(SAND, 0, 2) == pytest.approx((14 + 14 * 23) / 20000 * 100, rel=1e-3)
    assert dewatering.settlement([Soil("x", 0, 5, 18, 10)], 1, 1) is None


RAIN = [(10, 220), (30, 115), (60, 72), (120, 43), (240, 25), (360, 18.5), (720, 11), (1440, 6.3)]


def test_trough():
    r = infiltration.design("trough", RAIN, 1000, 1e-5, infiltration.rate(1e-5, True), area=100)
    assert r.figure["top"] == 360 and r.values[1] == ("V", "39,8 m³") and "22,1" in dict(r.values)["t_E"]
    # the area found for a depth gives that depth
    a = max(infiltration.trough_area(1000, .3, 5e-6, d, v, 1.2) for d, v in RAIN)
    r = infiltration.design("trough", RAIN, 1000, 1e-5, infiltration.rate(1e-5, True), area=a)
    assert r.checks[0].mu == pytest.approx(1)


@pytest.mark.parametrize("old", [True, False])
def test_trench_balances(old):
    r8 = infiltration.rate(2e-5, old, .8, .8)
    length = infiltration.trench_length(500, 1, 1.2, .35, r8, 60, 72, 1.2)
    rain = 500e-7 * 72
    soak = r8.ki * ((1 + .6) * length if old else (1 + 1.2) * length + 1.2)
    assert (rain - soak) * 3600 * 1.2 == pytest.approx(length * 1.2 * .35)


def test_shaft_balances_and_area():
    z = infiltration.shaft_depth(100, 1.5, 1.76, 2e-5, 60, 110, 1.1)
    soak = 2e-5 * (math.pi * 1.76 ** 2 / 4 + math.pi * 1.76 * z / 2)
    assert (100e-7 * 110 - soak) * 3600 * 1.1 == pytest.approx(math.pi * 1.5 ** 2 / 4 * z)
    with pytest.raises(Refusal):
        infiltration.design("area", RAIN, 100, 1e-5, infiltration.rate(1e-5, True))
    r = infiltration.design("area", RAIN, 100, 9e-4, infiltration.rate(9e-4, True))
    assert r.rows[0].size == pytest.approx(100 * 220e-7 / (4.5e-4 - 220e-7))


def test_groundwater_distance():
    r = infiltration.design("trough", RAIN, 100, 1e-5, infiltration.rate(1e-5, True), area=50, ground_water=1.0, bottom=.3)
    assert not r.checks[-1].ok
