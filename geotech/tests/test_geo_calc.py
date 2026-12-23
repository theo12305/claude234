"""The calculations against known solutions and against independent numerical methods."""
import math

import numpy as np
import pytest

from geo import benchmarks
from geo.calc import footing, pile, slope, wall
from geo.calc.footing import Loads
from geo.calc.trace import Refusal, Soil, stress

SAND = Soil("Sand", 0, 20, 19, 11, 32.5, 0, None, 40)


def test_benchmarks():
    bad = [r for r in benchmarks.run() if not r["ok"]]
    assert not bad


# ---------------------------------------------------------------- earth pressure: trial wedges

def _wedge(phi, delta, beta, c=0.0, gamma=20.0, h=5.0):
    """Largest horizontal earth pressure over all plane wedges behind a vertical wall, from equilibrium only."""
    p, d, b = (math.radians(v) for v in (phi, delta, beta))
    best = 0.0
    for th in np.linspace(b + 1e-3, math.pi / 2 - 1e-3, 6000):
        x = h / (math.tan(th) - math.tan(b))
        length = x / math.cos(th)
        w = gamma * h * x / 2
        # unknown E (at delta) and Q (at phi to the normal of the slip plane); cohesion acts up the plane
        a = np.array([[math.cos(d), -math.sin(th - p)], [math.sin(d), math.cos(th - p)]])
        r = np.array([-c * length * math.cos(th), w - c * length * math.sin(th)])
        e = np.linalg.solve(a, r)[0]
        best = max(best, e * math.cos(d))
    return best


@pytest.mark.parametrize("phi,delta,beta", [(30, 0, 0), (30, 20, 0), (35, 23.3, 10), (27.5, 15, 15), (32.5, 0, 20)])
def test_kagh_against_wedges(phi, delta, beta):
    assert wall.kagh(phi, delta, beta) == pytest.approx(_wedge(phi, delta, beta) / (20 * 25 / 2), rel=1e-3)


@pytest.mark.parametrize("phi,delta,beta", [(25, 0, 0), (25, 16.7, 0), (25, 10, 10)])
def test_cohesion_against_wedges(phi, delta, beta):
    c, h = 5.0, 5.0
    simple = wall.kagh(phi, delta, beta) * 20 * h * h / 2 - c * wall.kach(phi, delta, beta) * h
    exact = _wedge(phi, delta, beta, c)
    assert exact * .999 <= simple <= exact * (1.001 if beta == 0 and delta == 0 else 1.08)  # superposition: safe side


def test_active_pressure_layers_and_water():
    layers = [Soil("a", 0, 2, 18, 10, 30, 0), Soil("b", 2, 6, 20, 11, 35, 0)]
    r = wall.active(layers, 3.0, 5.0, 10.0, 0.0, 2 / 3)
    z = np.linspace(0, 5, 50001)
    mid = (z[1:] + z[:-1]) / 2
    sv = np.interp(mid, [0, 2, 3, 5], [0, 36, 56, 78])
    k = np.where(mid < 2, wall.kagh(30, 20), wall.kagh(35, 70 / 3))
    dz = z[1] - z[0]
    assert r.eg == pytest.approx((sv * k).sum() * dz, rel=1e-4)
    assert r.eg * r.yg == pytest.approx((sv * k * mid).sum() * dz, rel=1e-4)
    assert r.eq == pytest.approx((10 * k).sum() * dz, rel=1e-4)


# ---------------------------------------------------------------- footing

def test_stress_against_integration():
    a, b, z = 3.0, 2.0, 1.7
    n = 400
    x, y = (np.arange(n) + .5) / n * b, (np.arange(n) + .5) / n * a
    xx, yy = np.meshgrid(x, y)
    px, py = b / 2 + .37 * b, a / 2 + .37 * a
    r2 = (xx - px) ** 2 + (yy - py) ** 2 + z * z
    boussinesq = (3 * z ** 3 / (2 * math.pi * r2 ** 2.5)).sum() * (a / n) * (b / n)
    assert footing.point_stress(a, b, z) == pytest.approx(boussinesq, rel=2e-3)


def test_settlement_against_integration():
    r = footing.settlement([SAND], None, 2.0, 2.0, 1.0, 200.0)
    s1 = 200 - 19
    z = (np.arange(20000) + .5) / 20000 * (r.limit - 1)
    by_hand = sum(footing.point_stress(2, 2, v) for v in z) * s1 * (r.limit - 1) / 20000 / 40000 * 100
    assert r.s == pytest.approx(by_hand, rel=.01)
    # DIN 4019: the limit depth is where the additional stress is 20 % of the overburden stress
    assert footing.point_stress(2, 2, r.limit - 1) * s1 == pytest.approx(.2 * stress([SAND], None, r.limit), rel=.02)


def test_footing_design_by_hand():
    """2 x 2 m on sand, d = 1 m, centric: only Nd and Nb with the shape factors of a square."""
    r = footing.design([SAND], None, 2.0, 2.0, 1.0, .6, Loads(1000), Loads(400))
    p = math.radians(32.5)
    nd = math.tan(math.pi / 4 + p / 2) ** 2 * math.exp(math.pi * math.tan(p))
    nb = (nd - 1) * math.tan(p)
    rk = 2 * 2 * (19 * 1 * nd * (1 + math.sin(p)) + 19 * 2 * nb * .7)
    ed = 1.35 * (1000 + 25 * 2 * 2 * .6) + 1.5 * 400
    mu = next(c.mu for c in r.checks if c.name == "Grundbruch")
    assert mu == pytest.approx(ed / (rk / 1.4), rel=2e-3)


def test_footing_is_monotonic():
    def mu(**kw):
        d = dict(a=2.0, b=2.0, d=1.0, v=1000.0, h=0.0, m=0.0, w=None) | kw
        r = footing.design([SAND], d["w"], d["a"], d["b"], d["d"], .6, Loads(d["v"], d["h"], 0, d["m"]), Loads(100))
        return next(c.mu for c in r.checks if c.name == "Grundbruch")
    base = mu()
    assert mu(v=1200) > base and mu(b=2.4) < base and mu(d=1.4) < base
    assert mu(h=150) > base and mu(m=200) > base and mu(w=1.0) > base


def test_footing_symmetry():
    """Swapping the sides together with the loads must not change anything."""
    a = footing.design([SAND], 2.0, 3.0, 2.0, 1.0, .6, Loads(800, 60, 20, 90, 40), Loads(100))
    b = footing.design([SAND], 2.0, 2.0, 3.0, 1.0, .6, Loads(800, 20, 60, 40, 90), Loads(100))
    assert sorted(c.mu for c in a.checks) == pytest.approx(sorted(c.mu for c in b.checks), rel=1e-6)
    assert a.settlement.s == pytest.approx(b.settlement.s, rel=1e-9)


def test_soft_layer_is_not_hidden():
    clay = Soil("Ton", 2, 20, 19, 9, 20, 2, 20, 2, cohesive=True)
    strong = footing.design([SAND], None, 2, 2, 1, .6, Loads(600), Loads(0))
    weak = footing.design([Soil("Sand", 0, 2, 19, 11, 32.5, 0, None, 40), clay], None, 2, 2, 1, .6, Loads(600), Loads(0))
    assert max(c.mu for c in weak.checks) > 1.5 * max(c.mu for c in strong.checks)


@pytest.mark.parametrize("change", [dict(phi=None), dict(gamma=None), dict(gamma_sub=None)])
def test_missing_values_are_refused(change):
    s = Soil(**{**vars(SAND), **change})
    with pytest.raises(Refusal):
        footing.design([s], .5, 2, 2, 1, .6, Loads(600), Loads(0))


def test_exploration_too_short_is_refused():
    with pytest.raises(Refusal):
        footing.design([Soil("Sand", 0, 1.5, 19, 11, 32.5, 0, None, 40)], None, 2, 2, 1, .6, Loads(600), Loads(0))


# ---------------------------------------------------------------- slope

def _cut(h=5.0, n=2.0, flip=False, water=None, loads=()):
    pts = [(-20, 0), (0, 0), (h * n, h), (h * n + 25, h)]
    base = [(-20, -8), (h * n + 25, -8)]
    if flip:
        pts, base = [(-x, z) for x, z in pts[::-1]], [(-x, z) for x, z in base[::-1]]
    return slope.Model(pts, [(Soil("a", 0, 1, 19, 9, 27.5, 5, 30, cohesive=True), base)], water, list(loads))


def test_slope_mirror():
    a, b = (slope.design(_cut(flip=f)).checks[0].mu for f in (False, True))
    assert a == pytest.approx(b, rel=1e-3)


def test_slope_influences():
    base = slope.design(_cut()).checks[0].mu
    wet = slope.design(_cut(water=[(-20, 0), (0, 0), (10, 4), (35, 4)])).checks[0].mu
    load = slope.design(_cut(loads=[slope.Surcharge(11, 16, 30)])).checks[0].mu
    steep = slope.design(_cut(n=1.5)).checks[0].mu
    assert wet > base and load > base and steep > base


def test_slope_search_beats_random_circles():
    m = _cut()
    st = slope._strength(m, False, 1.25)
    best, _ = slope.search(m, st, 1.3)
    found = slope.utilisation(m, best, st, 1.3, 160)
    rng = np.random.default_rng(1)
    for _ in range(4000):
        x1, x2 = rng.uniform(-15, 9), rng.uniform(1, 34)
        if x2 <= x1:
            continue
        z1, z2 = (float(np.interp(x, m.gx, m.gz)) for x in (x1, x2))
        c = slope._circle(x1, z1, x2, z2, rng.uniform(.03, .49) * math.hypot(x2 - x1, z2 - z1))
        mu = slope.utilisation(m, c, st, 1.3, 80) if c else None
        zs = np.linspace(x1, x2, 60)
        if mu and (np.interp(zs, m.gx, m.gz) - (c.z - np.sqrt(np.maximum(c.r ** 2 - (zs - c.x) ** 2, 0)))).max() >= .5:
            assert mu <= found * 1.01


# ---------------------------------------------------------------- wall and pile

def test_gravity_wall_by_hand():
    w = wall.Wall("gewicht", 3.0, 1.5, 0, 1.5)
    back = [Soil("H", 0, 5, 19, 11, 30, 0)]
    r = wall.design(w, back, [SAND], .8, 0.0)
    k = wall.kagh(30, 20)
    e = 19 * 9 / 2 * k
    g = 25 * 4.5
    mu = next(c.mu for c in r.checks if c.name == "Kippen")
    assert mu == pytest.approx(1.1 * e * 1.0 / (.9 * (g * .75 + e * math.tan(math.radians(20)) * 1.5)), rel=2e-3)


def test_pile_by_hand():
    layers = [Soil("Ton", 0, 8, 20, 10, 25, 10, 100, cohesive=True), Soil("Kies", 8, 20, 20, 12, 35, 0, None, 100, qc=15)]
    c = pile.capacity(layers, 0.0, 12.0, 1.0)
    parts = sum(math.pi * (z1 - z0) * qs for _, z0, z1, qs, _ in c.rows)
    assert c.rs == pytest.approx(parts, rel=1e-6)
    assert c.rs + c.rb[.10] == pytest.approx(c.total, rel=1e-9)
    r = pile.design(layers, 0.0, 12.0, 1.0, 1500, 500)
    assert r.checks[0].mu == pytest.approx((1.35 * 1500 + 1.5 * 500) / (c.total / 1.4), rel=1e-6)
    longer = pile.design(layers, 0.0, 13.0, 1.0, 1500, 500)
    assert longer.checks[0].mu < r.checks[0].mu


def test_pile_below_the_exploration_is_refused():
    with pytest.raises(Refusal):
        pile.design([SAND], 0.0, 25.0, 1.0, 1000, 0)
