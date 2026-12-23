"""Lateral pile, beam on elastic ground, slip lines, nails, gabions and underpinning against closed forms and published values."""
import math
from dataclasses import replace

import numpy as np
import pytest

from geo.calc import beam, slipline, slope, wall
from geo.calc.trace import Refusal, Soil, stress

SAND = [Soil("S", 0, 40, 19, 11, 32.5, 0, es=40)]


def _pile(h=0.0, m=0.0, **kw):
    x = np.linspace(0, 12, 241)
    return beam.solve(x, 6e5, lambda z: 3000 * z, forces=[(0, h)], moments=[(0, m)], **kw)


def test_pile_of_the_example_sheet():
    r = _pile(200)
    assert r.w[0] * 1000 == pytest.approx(19.5, abs=.05) and abs(r.m).max() == pytest.approx(444, abs=1)
    assert abs(r.m[-1]) < .01 and abs(r.v[-1]) < .01        # free end


def test_equilibrium_and_superposition():
    a, b, both = _pile(100), _pile(0, -80), _pile(100, -80)
    assert np.allclose(a.w + b.w, both.w) and np.allclose(a.m + b.m, both.m)
    assert np.trapezoid(a.p, a.x) == pytest.approx(100, rel=1e-3) and abs(np.trapezoid(a.p * a.x, a.x)) < .3


def test_endless_beam():
    x, k, ei = np.linspace(-40, 40, 801), 5e4, 1e5
    lam = (k / 4 / ei) ** .25
    r = beam.solve(x, ei, lambda _: k, forces=[(400, 1000)])
    assert r.w.max() == pytest.approx(1000 * lam / 2 / k, rel=1e-3) and -r.m.min() == pytest.approx(1000 / 4 / lam, rel=1e-3) or r.m.max() == pytest.approx(1000 / 4 / lam, rel=1e-3)
    r = beam.solve(x, ei, lambda _: k, moments=[(400, 1000)])
    assert abs(r.turn[400]) == pytest.approx(1000 * lam ** 3 / k, rel=2e-3)


def test_reaction_never_exceeds_the_passive_pressure():
    r = beam.lateral(SAND, None, 0, 10, .6, 30000, 150, 50, 0, 0)
    assert r.capped > 0 and (np.abs(r.line.p) <= r.limit + 1e-6).all()
    assert np.trapezoid(r.line.p, r.line.x) == pytest.approx(200, rel=.02)
    free = beam.lateral(SAND, None, 0, 10, .6, 30000, 15, 5, 0, 0)
    assert r.line.w[0] > 10 * free.line.w[0]            # softer than proportional


def test_moment_acts_like_a_longer_lever():
    low = beam.lateral(SAND, None, 0, 10, .9, 30000, 50, 0, 0, 0)
    high = beam.lateral(SAND, None, 0, 10, .9, 30000, 50, 0, 100, 0)
    assert high.line.w[0] > low.line.w[0] and abs(high.line.m[0]) == pytest.approx(100) and abs(high.line.m).max() > 100
    fixed = beam.lateral(SAND, None, 0, 10, .9, 30000, 50, 0, 0, 0, fixed=True)
    assert abs(fixed.line.turn[0]) < 1e-9 and fixed.line.w[0] < low.line.w[0]


def test_ground_support_by_hand():
    r = beam.lateral(SAND, None, 0, 12, .9, 30000, 100, 100, 0, 0)
    able = math.tan(math.radians(45 + 16.25)) ** 2 * 19 * r.zero ** 2 / 2 * .9 / 1.4
    e = float(r.checks[0].detail.split("≤ ")[1].split()[0])
    assert e == pytest.approx(able, rel=.01)


def test_too_weak_ground_is_refused():
    with pytest.raises(Refusal):
        beam.lateral([Soil("S", 0, 40, 18, 10, 25, 0, es=2)], None, 0, 2, .5, 30000, 500, 0, 0, 0)


def test_rigid_beam_with_central_load():
    r = beam.beam(4, 1, 3, 30000, 10, [(2, 400, 0)])
    assert r.line.p == pytest.approx(np.full(len(r.line.p), 100), rel=.01)      # uniform reaction
    assert r.line.m.max() == pytest.approx(400 * 4 / 8, rel=.01) and r.line.w[0] == pytest.approx(400 / 4 / 1e4, rel=.01)


def test_uniform_load_gives_no_moment_and_edges_lift():
    r = beam.beam(10, 1, .5, 30000, 20, [], 50)
    assert np.abs(r.line.m).max() < .01 and r.line.w == pytest.approx(np.full(len(r.line.w), 50 / 2e4))
    r = beam.beam(20, 1, .5, 30000, 50, [(10, 500, 0)])
    assert r.lift and r.line.p.min() >= 0 and np.trapezoid(r.line.p, r.line.x) == pytest.approx(500, rel=.01)


def test_modulus_matches_the_settlement():
    ks, s = beam.modulus(SAND, None, 4, 2, 1, 200)
    assert ks == pytest.approx(200 / (s / 100) / 1000)
    assert .2 < s < 2


# ---------------------------------------------------------------- slip lines

def _wedge_model(nails=()):
    la = Soil("S", 0, 1, 20, 10, 30, 5)
    return slope.Model([(-20, 0), (0, 0), (5, 5), (30, 5)], [(la, [(-20, -10), (30, -10)])], nails=list(nails))


def _wedge(phi, c, h=5.0, beta=45.0, theta=30.0, gamma=20.0):
    """Plane slip surface through the toe: exact safety. Weight of the wedge between slope and plane."""
    t, b = math.radians(theta), math.radians(beta)
    w = gamma * h * h / 2 * (1 / math.tan(t) - 1 / math.tan(b))
    return (w * math.cos(t) * math.tan(math.radians(phi)) + c * h / math.sin(t)) / (w * math.sin(t))


def test_plane_slip_surface_is_exact():
    m = _wedge_model()
    line = [(0, 0), (5 / math.tan(math.radians(30)), 5)]
    mu = slipline.utilisation(m, line, slope._strength(m, False, 1), 1, 400)
    assert 1 / mu == pytest.approx(_wedge(30, 5), rel=.01)


def test_nail_on_a_plane_by_hand():
    nail = slope.Nail(2.5, 12, 10, 1.5, 100, 1000, 1000)
    m, th = _wedge_model([nail]), math.radians(30)
    line = [(0, 0), (5 / math.tan(th), 5)]
    n = 100 / 1.5                                   # the tendon governs
    w = 20 * 25 / 2 * (1 / math.tan(th) - 1)
    e = math.radians(10)
    normal, along = w * math.cos(th) + n * math.sin(th + e), w * math.sin(th) - n * math.cos(th + e)
    want = (normal * math.tan(math.radians(30)) + 5 * 5 / math.sin(th)) / along
    # with a safety on the strength both balances give the same on a plane
    assert 1 / slipline.utilisation(m, line, slope._strength(m, False, 1), 1, 800) == pytest.approx(want, rel=.01)


def test_nail_force_limits():
    m = _wedge_model([slope.Nail(2.5, 6, 0, 1, 1e9, 20, 0), slope.Nail(2.5, 6, 0, 1, 1e9, 20, 1e9), slope.Nail(2.5, 6, 0, 1, 7, 20, 1e9)])
    x = np.linspace(0, 8.66, 100)
    front = 2.5 / math.tan(math.radians(30)) - 2.5
    forces = [f[1] for f in slope.nail_forces(m, x, x * math.tan(math.radians(30)))]
    assert forces == pytest.approx([20 * front, 20 * (6 - front), 7])


def test_nails_help_the_circle_too():
    plain = slope.design(_wedge_model())
    nailed = slope.design(_wedge_model([slope.Nail(z, 8, 10, 1.5, 200, 30, 100) for z in (1, 2.5, 4)]))
    assert nailed.checks[0].mu < .9 * plain.checks[0].mu
    assert any(s.label.startswith("Nägel") for s in nailed.trace.steps)


def test_block_search_finds_the_weak_layer_and_is_not_beaten():
    a, weak = Soil("1", 0, 1, 18.84, 8.84, 20, 28.5), Soil("2", 0, 1, 18.84, 8.84, 10, 0)
    layers = [(a, [(20, 27), (84, 27)]), (weak, [(20, 26.5), (84, 26.5)]), (a, [(20, 20), (84, 20)])]
    m = slope.Model([(20, 27.75), (43, 27.75), (67.5, 40), (84, 40)], layers)
    r = slipline.design(m, layer=1)
    assert r.f_char <= 1.2 and r.checks[0].mu > slope.design(m).checks[0].mu
    s = slope._strength(m, False, 1.25)
    rng = np.random.default_rng(1)
    for _ in range(300):
        x1, x2 = rng.uniform(25, 60), rng.uniform(50, 80)
        line = slipline.block_line(m, 1, x1, x2, rng.uniform(5, 45), rng.uniform(30, 75))
        mu = line and slipline.utilisation(m, line, s, 1.3)
        assert not mu or mu <= r.checks[0].mu * 1.01


def test_slip_line_does_not_depend_on_the_direction():
    m = _wedge_model()
    other = slope.Model([(-x, z) for x, z in m.surface[::-1]], [(la, [(-x, z) for x, z in b[::-1]]) for la, b in m.layers])
    line = [(0, 0), (3, .5), (9, 5)]
    a, b = slipline.design(m, line=line), slipline.design(other, line=[(-x, z) for x, z in line])
    assert a.checks[0].mu == pytest.approx(b.checks[0].mu, rel=1e-6)


def test_bad_lines_are_refused():
    m = _wedge_model()
    for line in ([(0, 0)], [(0, -2), (9, 5)], [(0, 0), (4, 4.6), (9, 5)], [(-40, 0), (9, 5)]):
        with pytest.raises(Refusal):
            slipline.design(m, line=line)


# ---------------------------------------------------------------- walls

BACK = [Soil("B", 0, 9, 18, 10, 35, 0)]
GROUND = [Soil("G", 0, 20, 19, 11, 35, 0, es=60)]


def test_gabion_of_equal_courses_is_a_gravity_wall():
    g = wall.design(wall.gabion([1.5, 1.5, 1.5], unit=25), BACK, GROUND, .5, 10)
    v = wall.design(wall.Wall("gewicht", 3, 1.5, 0, 1.5), BACK, GROUND, .5, 10)
    assert [c.mu for c in g.checks[:len(v.checks)]] == pytest.approx([c.mu for c in v.checks])


def test_gabion_joint_by_hand():
    w = wall.gabion([1, 1.5], unit=17, joint=30)
    checks, rows = wall.joints(w, BACK, 10, dict(g=1.35, q=1.5, rh=1.1), 0)
    k = wall.kagh(35, 70 / 3)
    eg, eq, tan = 18 * k / 2, 10 * k, math.tan(math.radians(70 / 3))
    n = 17 + eg * tan
    assert checks[0].mu == pytest.approx((1.35 * eg + 1.5 * eq) / (n * math.tan(math.radians(30)) / 1.1))
    e = ((eg / 3 + eq / 2) - (eg + eq) * tan * .5) / (n + eq * tan)
    assert rows[0][6] == pytest.approx(abs(e) / (1 / 3))


def test_steps_at_the_back_carry_soil():
    a, b = (wall._weights(wall.gabion([1, 2], stepped=s), BACK, 0) for s in ("front", "back"))
    assert a[0] == b[0] == 51 and a[2] == 0 and b[2] == pytest.approx(18) and b[3] == pytest.approx(1.5)
    assert a[1] == pytest.approx((17 * 1.5 + 34 * 1) / 51) and b[1] == pytest.approx((17 * .5 + 34 * 1) / 51)


def test_pressure_at_rest():
    p = wall.active(BACK, None, 3, 10, 0, 2 / 3, 1.0)
    k0 = 1 - math.sin(math.radians(35))
    assert p.eg == pytest.approx(k0 * 18 * 4.5) and p.eq == pytest.approx(30 * k0) and p.eg_v == 0
    half, act = wall.active(BACK, None, 3, 10, 0, 2 / 3, .5), wall.active(BACK, None, 3, 10, 0, 2 / 3)
    assert half.eg == pytest.approx((p.eg + act.eg) / 2) and half.eg_v == pytest.approx(act.eg_v / 2)


def test_underpinning():
    ground = [Soil("G", 0, 20, 19, 11, 35, 0, es=60)]
    r, w, rules = wall.underpinning(ground, None, 1.5, 1.2, .8, .5, 90, 20, .4, 15)
    assert all(ok for ok, _ in rules) and stress(ground, None, 1.5) == 28.5
    k = .5 * wall.kagh(35, 70 / 3) + .5 * (1 - math.sin(math.radians(35)))
    assert r.pressure.eg == pytest.approx(19 * k * 1.2 ** 2 / 2)
    heavy, _, rules = wall.underpinning(ground, 3.0, 1.5, 1.2, .8, .5, 260, 20, .4, 15)
    assert [ok for ok, _ in rules] == [False, False]
    assert max(c.mu for c in heavy.checks if c.name == "Grundbruch") > max(c.mu for c in r.checks if c.name == "Grundbruch")
    with pytest.raises(Refusal):
        wall.underpinning(ground, 2.0, 1.5, 1.2, .8, .5, 90, 20, .4, 15)


def test_replace_keeps_the_nails():
    m = _wedge_model([slope.Nail(2.5, 6, 10, 1.5, 100, 20)])
    assert replace(m, nails=[]).bars == [] and len(m.bars) == 1
