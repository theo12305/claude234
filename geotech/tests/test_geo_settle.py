"""Several footings and consolidation: closed solutions, symmetry, energy-free balances. Published examples are in benchmarks.py."""
import math

import numpy as np
import pytest

from geo.calc import consolidation as co
from geo.calc import footing, group
from geo.calc.trace import Refusal, Soil

SAND = [Soil("S", 0, 20, 18, 10, 32.5, 0, es=20)]


def test_single_footing_as_in_the_footing_module():
    one = group.design(SAND, 2.0, [group.Footing("A", 3, 4, 2, 3, 1, 900)], grid=False).rows[0]
    ref = footing.settlement(SAND, 2.0, 3, 2, 1, 150)
    assert one.own == pytest.approx(ref.s, rel=.01) and one.limit == pytest.approx(ref.limit, abs=.11) and one.others == 0


def test_neighbour_and_tilt():
    # 200 kN/m² net on 8 m, Es 20: 1.484 cm own; the inner characteristic points get 0.104 cm from the neighbour at 5 m
    light = [Soil("x", 0, 8, 1e-9, 1e-9, 30, 0, es=20)]
    a, b = group.design(light, None, [group.Footing("A", 0, 0, 2, 2, 1e-4, 800), group.Footing("B", 5, 0, 2, 2, 1e-4, 800)], grid=False).rows
    assert a.own == pytest.approx(1.484, rel=.002) and a.others == pytest.approx(b.others)
    assert a.others * 1 + a.tilt[0] * 100 * .74 == pytest.approx(.104, abs=.0006)
    assert a.tilt[0] == pytest.approx(-b.tilt[0]) and a.tilt[0] > 0 and a.tilt[1] == pytest.approx(0, abs=1e-12)


def test_divided_footing_gives_the_same_ground():
    """Two halves side by side load the ground like the whole footing."""
    whole, half = group.Footing("W", 0, 0, 4, 2, 1, 1), [group.Footing("1", -1, 0, 2, 2, 1, 1), group.Footing("2", 1, 0, 2, 2, 1, 1)]
    for x, y, z in ((0, 0, 1), (3, 2, .5), (1.2, -.3, 4)):
        assert float(group.factor(whole, x, y, z)) == pytest.approx(sum(float(group.factor(h, x, y, z)) for h in half))
    r = group.design(SAND, None, [group.Footing("1", -1, 0, 2, 2, 1, 700), group.Footing("2", 1, 0, 2, 2, 1, 700)])
    xs, ys, z = r.grid
    assert np.allclose(z, z[:, ::-1], atol=1e-9) and z.max() > r.rows[0].own


def test_group_refusals():
    with pytest.raises(Refusal):
        group.design(SAND, None, [group.Footing("A", 0, 0, 2, 2, 1, 1), group.Footing("B", 1, 1, 2, 2, 1, 1)])
    with pytest.raises(Refusal):
        group.design(SAND, None, [group.Footing("A", 0, 0, 2, 2, 21, 1)])
    with pytest.raises(Refusal):
        group.design([Soil("T", 0, 9, 11, 1)], None, [group.Footing("A", 0, 0, 2, 2, 1, 900)])


def clay(*rows):
    return [co.Stratum(str(i), *r) for i, r in enumerate(rows)]


def test_terzaghi_and_two_layers():
    s = co.Solver(clay((0, 3, 1, 1e-9)), True, False, lambda z: 1.0)
    assert s.degree(365) == pytest.approx(.6586, abs=5e-4) and s.when(.9) == pytest.approx(883, abs=1)
    s = co.Solver(clay((0, 3, 1, 1e-9), (3, 6, 4, 1e-9)), True, False, lambda z: 1.0)
    assert s.dissipated(365) == pytest.approx(.421, abs=1e-3) and s.degree(365) == pytest.approx(.532, abs=1e-3)


def test_two_layers_by_finite_differences():
    """Explicit differences with different kf, Es and thickness, as an independent way."""
    rows = [(0, 2, 2, 2e-9), (2, 5, 1, 5e-10)]
    dz, days = .05, 400
    n = 100
    mv = np.array([1 / 2000 if i * dz + dz / 2 < 2 else 1 / 1000 for i in range(n)])
    k = np.array([2e-9 if i * dz + dz / 2 < 2 else 5e-10 for i in range(n)]) / 10
    u, dt = np.ones(n), 2000.0
    gap = dz / (2 / (1 / k[1:] + 1 / k[:-1]))      # resistance between cell centres
    for _ in range(int(days * 86400 / dt)):
        flow = (u[1:] - u[:-1]) / gap
        q = np.concatenate([[u[0] / (dz / 2 / k[0])], flow * 1.0, [0.0]])
        u = u + dt * (np.diff(np.concatenate([[q[0]], q[1:-1], [0.0]])) / (mv * dz))
    want = 1 - (u * mv).sum() / mv.sum()
    assert co.Solver(clay(*rows), True, False, lambda z: 1.0).degree(days) == pytest.approx(want, abs=.004)


def test_linear_loading_table():
    """HRB Proceedings 37, table 1: dissipation at the end of a load that rises linearly up to the time factor T."""
    s = co.Solver(clay((0, 4, 1, 1e-9)), True, True, lambda z: 1.0)
    for factor, want in ((.071, 20), (.28, 40), (.68, 60), (1.65, 80), (6.7, 95)):
        days = factor * 4 / 1e-7 / 86400
        assert s.degree(days, days) * 100 == pytest.approx(want, abs=.3)


def test_drains_combine_after_carrillo():
    d = co.Drains(1.5, co.band(.1, .005), smear=2, smear_k=3)
    with_, without = (co.Solver(clay((0, 10, 1, 5e-9)), True, True, lambda z: 1.0, x) for x in (d, None))
    for days in (30, 200, 500):
        want = 1 - (1 - without.degree(days)) * (1 - d.degree(5e-7, days * 86400))
        assert with_.degree(days) == pytest.approx(want, abs=1e-6)
    alone = co.Solver(clay((0, 10, 1, 5e-9)), False, False, lambda z: 1.0, d)
    assert alone.degree(100) == pytest.approx(d.degree(5e-7, 8.64e6), abs=1e-6)


def test_design_and_preload():
    s = clay((2, 6, 2, 1e-9))
    r = co.design(s, 50, True, False, 60, 365, 1.0)
    assert r.final == pytest.approx(50 * 4 / 2000 * 100) and r.surcharge > 0
    assert (50 + r.surcharge) / 50 * r.final * r.reached == pytest.approx(r.final - 1.0)
    r2 = co.design(s, 50, True, False, 60, r.solver.when(.9001, 60), 1.0)
    assert r2.checks[0].ok and not r2.surcharge
    narrow = co.design(s, 50, True, True, 0, 365, 1.0, 5, 5, 1.0)
    zs = np.linspace(1, 5, 4001)
    mean = np.trapezoid([4 * footing.corner_stress(2.5, 2.5, z) for z in zs], zs) / 4
    assert narrow.final == pytest.approx(mean * r.final, rel=1e-3)
    with pytest.raises(Refusal):
        co.design(s, 50, False, False, 0, 365, 1.0)
    with pytest.raises(Refusal):
        co.design(clay((0, 3, 0, 1e-9)), 50, True, False, 0, 365, 1.0)
    assert math.isfinite(r.t90)
