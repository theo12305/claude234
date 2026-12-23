"""Excavation wall: published walls (EAB seminar TU München 2006, HTW Dresden), independent closed forms, balances."""
import math

import numpy as np
import pytest

from geo.calc import pitwall as w
from geo.calc.trace import FACTORS, Refusal, Soil
from geo.calc.wall import kagh

F = FACTORS["BS-T"]
SAND = [Soil("S", 0, 40, 19, 11, 32.5, 0)]


def closed(r, pit):
    """Sums of all forces and moments of the design loads vanish."""
    z, s = r.z, r.state
    load = F["g"] * s.load_g + F["q"] * s.load_q
    c = s.design(F, "c")
    a_h = s.design(F, "a")
    assert w.integral(load, z) + c == pytest.approx(a_h + s.b_d, abs=1e-6)
    about = w.integral(load * z, z) + c * z[-1]
    assert about == pytest.approx(a_h * (pit.anchor or 0) + w.integral(r.front * z, z), abs=.05)


def test_passive_coefficient():
    assert w.kpgh(35, 70 / 3) == pytest.approx(7.262, abs=1e-3) and w.kpgh(35, 35) == pytest.approx(9.027, abs=1e-3) and w.kpgh(35) == pytest.approx(3.690, abs=1e-3)


def test_published_walls(monkeypatch):
    monkeypatch.setattr(w, "kpgh", lambda phi, delta=0: 6.56)
    sand = [Soil("S", 0, 40, 18, 10, 35, 0)]
    for support, t, a, b, c, m, built in (("free", 2.12, 169.34, 169.82, 0, 226.94, 2.12), ("fixed", 3.65, 154.37, 509.25, 237.47, 159.0, 4.38)):
        r = w.design(sand, w.Pit("sheet", 10, 2, 0, support, p=10, kappa=2 / 3, delta_a=.5, delta_p=.5, weight=0))
        g = r.state.g
        assert (r.state.end - 10, g.a, g.b, r.embed) == pytest.approx((t, a, b, built), rel=.006) and g.c == pytest.approx(c, rel=.006, abs=1e-6)
        assert abs(r.moment).max() / 1.2 == pytest.approx(m, rel=.002)


def test_against_formulas_for_uniform_sand(monkeypatch):
    """Five independent calculations gave these numbers for the plane coefficient 4.742 with the whole surcharge variable."""
    monkeypatch.setattr(w, "kpgh", lambda phi, delta=0: 4.742)
    monkeypatch.setattr(w, "split", lambda p: (0.0, p))
    r = w.design(SAND, w.Pit("sheet", 6, 1.5, 0, p=10, redistribute=False, kappa=2 / 3, delta_p=1 / 3))
    assert (r.embed, r.anchor_d, abs(r.moment).max()) == pytest.approx((1.925, 76.9, 111.2), rel=.001)
    r = w.design(SAND, w.Pit("sheet", 3, None, p=10, delta_p=1 / 3, weight=5))
    assert (r.embed, abs(r.moment).max()) == pytest.approx((3.256, 81.0), rel=.001)


def test_soldier_piles():
    pit = w.Pit("soldier", 7, .7, 10, embed=2.0, p=20, girder=.4, spacing=2.5, weight=.93 / 2.5)
    r = w.design([Soil("S", 0, 30, 20, 11, 35, 0)], pit)
    s = r.state
    assert (s.g.a, s.q.a, s.g.b, s.q.b, sum(s.down), r.vertical_d) == pytest.approx((78.757, 9.845, 46.919, 5.865, 79.958, 96.801), rel=.001)
    assert s.info["single"] == pytest.approx(301.422, rel=.04) and s.info["single"] < 301.422      # published K 7.12, here 6.89
    assert r.checks[0].mu == pytest.approx(.689, rel=.04)
    closed(r, pit)
    with pytest.raises(Refusal):
        w.design(SAND, w.Pit("soldier", 5, water_out=3.0))
    assert w.girder_width(2, .6, 35) == pytest.approx(.6 + 1.2 * math.tan(math.radians(35)))


CASES = [dict(), dict(support="fixed"), dict(anchor=None, depth=3), dict(water_out=2.0), dict(water_out=2.0, seep=False), dict(water_out=2.0, support="fixed"), dict(kind="soldier"), dict(kind="soldier", support="fixed"),
         dict(kind="soldier", anchor=None, depth=3), dict(p=25.0, anchor=.4), dict(anchor=2.4)]


@pytest.mark.parametrize("kw", CASES, ids=str)
@pytest.mark.parametrize("ground", ["sand", "layers"])
def test_balance_and_least_embedment(kw, ground):
    layers = SAND if ground == "sand" else [Soil("A", 0, 1.5, 18, 9, 30, 0), Soil("T", 1.5, 4.2, 20, 10, 25, 8, cohesive=True), Soil("K", 4.2, 30, 20, 12, 35, 0)]
    pit = w.Pit(**kw)
    r = w.design(layers, pit)
    closed(r, pit)
    assert all(c.ok for c in r.checks), [(c.name, c.mu) for c in r.checks]
    factor = 1.0 if pit.anchor is not None and pit.support == "free" else 1.2
    if r.needed / factor > w.T_MIN + .031:
        shorter = w.balanced(layers, pit, F, (r.needed / factor) - .03)
        assert max(shorter.mu, w.joined(layers, pit, F, shorter)) > 1
    assert w.upward(r.state) <= 1.0001
    # redistribution keeps the force above the base
    if pit.anchor is not None:
        up = r.z <= pit.depth + 1e-9
        n = int(np.flatnonzero(np.isclose(r.z, pit.depth))[0]) + 1
        assert w.integral((r.state.load_g - r.state.pr.w)[:n], r.z[:n]) == pytest.approx(w.integral(r.state.pr.eg[:n], r.z[:n]), rel=.03) and up.any()


def test_water_pressure_closes_at_the_toe():
    pr = w.profile(SAND, w.Pit(depth=5, water_out=1.0, water_in=5.0), 9)
    grad = 4 / (8 + 4)
    assert pr.w[-1] == pytest.approx(0, abs=1e-9) and pr.w.max() == pytest.approx(40 * (1 - grad))
    assert pr.sig_o[-1] == pytest.approx(19 + 8 * (11 + 10 * grad)) and pr.sig_i[-1] == pytest.approx(4 * (11 - 10 * grad))
    still = w.profile(SAND, w.Pit(depth=5, water_out=1.0, water_in=5.0, seep=False), 9)
    assert still.w[-1] == pytest.approx(40)


def test_deep_plane():
    assert w.kranz(1560.466, 204.217, 79.033, 109.415, 16.22, 35, 20) == pytest.approx(566.805, rel=1e-4)
    # uniform sand, by hand: trapezium weight, Coulomb on both sides
    pit = w.Pit("sheet", 6, 1.5, 15, p=0, grout=4)
    pl = w.deep_plane(SAND, pit, F, 8.0, 12.0, (100, 0))
    x, y, _ = pl.point
    assert (x, y) == pytest.approx((10 * math.cos(math.radians(15)), 1.5 + 10 * math.sin(math.radians(15))))
    assert pl.weight == pytest.approx(19 * (8 + y) / 2 * x, rel=1e-3) and pl.phi == pytest.approx(32.5)
    assert pl.e1[0] == pytest.approx(kagh(32.5, 65 / 3) * 19 * 32, rel=1e-3) and pl.e2 == pytest.approx(kagh(32.5) * 19 * y * y / 2, rel=1e-3)
    assert w.deep_plane(SAND, pit, F, 8.0, 14.0, (100, 0)).mu < pl.mu


def test_redistribution_figures_and_refusals():
    assert [w.ratio("sheet", v)[0] for v in (.1, .15, .25)] == [1, 1.2, 1.5] and [w.ratio("soldier", v)[0] for v in (.1, .15, .25)] == [1, 1.5, 2] and not w.ratio("sheet", .35)[1]
    for kw in (dict(anchor=6.0), dict(depth=39.9, anchor=1.0), dict(length=3.0)):
        with pytest.raises(Refusal):
            w.design(SAND, w.Pit(**kw))
    with pytest.raises(Refusal):
        w.design([Soil("S", 0, 6, 19, 11, 30, 0)], w.Pit(depth=5, anchor=None))
