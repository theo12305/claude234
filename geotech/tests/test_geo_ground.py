"""The ground model: exact at the boreholes, no layer with negative thickness, section = column = model."""
import copy

import numpy as np
import pytest

from geo import example, ground
from geo.model import Hole, Layer, Project, Unit


def _random(seed: int) -> Project:
    rng = np.random.default_rng(seed)
    n, k = int(rng.integers(3, 9)), int(rng.integers(2, 7))
    p = Project(units=[Unit(f"s{i}", f"S{i}") for i in range(k)])
    for i in range(n):
        present = [u for u in range(k) if rng.random() < .75] or [0]
        present = present[:int(rng.integers(1, len(present) + 1))]
        bottoms = np.cumsum(rng.uniform(.2, 4, len(present))).round(2)
        p.holes.append(Hole(f"h{i}", f"B{i}", "BK", *map(float, rng.uniform(0, 100, 2)), float(rng.uniform(48, 53)),
                            layers=[Layer(float(b), unit=f"s{u}") for u, b in zip(present, bottoms)]))
    return p


@pytest.mark.parametrize("seed", range(60))
def test_model_is_consistent(seed):
    p = _random(seed)
    g = ground.build(p)
    levels = np.column_stack([g.z, g.bases])
    assert (np.diff(levels, axis=1) <= 1e-9).all()  # never crossing
    rank = {u.id: i for i, u in enumerate(g.units)}
    for i, h in enumerate(g.holes):  # every drilled boundary is met exactly
        for la in h.layers[:-1]:
            assert g.bases[i, rank[la.unit]] == pytest.approx(h.z - la.bottom, abs=1e-9)
        assert g.bases[i, rank[h.layers[-1].unit]] <= h.z - h.layers[-1].bottom + 1e-9
    if g.triangles is None:
        return
    c = ground.cut(p, g, [g.holes[0], g.holes[1], g.holes[2]])
    a, b = g.xy[0], g.xy[1]
    first = np.hypot(*(b - a))
    for s in (.25, .5, .8):
        x, y = a + s * (b - a)
        if ground.weights(g, x, y) is None:
            continue
        col = ground.column_at(g, x, y)
        z = np.interp(s * first, c.dist, c.ground)
        assert col.z == pytest.approx(z, abs=1e-6)
        for u, top, bottom in col.layers:
            base = np.interp(s * first, c.dist, c.bases[rank[u.id]])
            assert z - bottom == pytest.approx(base, abs=1e-5)
            assert bottom > top


def test_volume_of_a_prism():
    p = Project(units=[Unit("a", "A"), Unit("b", "B")])
    for i, (x, y) in enumerate([(0, 0), (10, 0), (10, 20), (0, 20)]):
        p.holes.append(Hole(f"h{i}", f"B{i}", "BK", x, y, 50.0, layers=[Layer(2.0, unit="a"), Layer(5.0, unit="b")]))
    assert [round(v, 6) for _, v in ground.volumes(ground.build(p))] == [400.0, 600.0]


def test_example_units():
    p = example.project()
    assert [u.name for u in p.units] == ["Mutterboden", "Auffüllung", "Feinsand", "Torf", "Ton", "Kies"]
    assert not ground.order_problems(p)


def test_repeated_layer_becomes_its_own_unit():
    p = Project()
    for i in range(3):
        p.holes.append(Hole(f"h{i}", f"B{i}", "BK", i * 10.0, float(i % 2) * 10, 50.0, layers=[
            Layer(2.0, code="S"), Layer(4.0 + i / 10, code="T"), Layer(8.0, code="S")]))
    p.units = ground.suggest_units(p)
    assert len(p.units) == 3
    assert not ground.order_problems(p)
    ground.build(p)


def test_wrong_order_is_reported_not_repaired():
    p = example.project()
    p.units = p.units[::-1]
    with pytest.raises(ground.GroundError):
        ground.build(p)


def test_same_place_is_refused():
    p = example.project()
    twin = copy.deepcopy(p.holes[0])
    twin.id, twin.name = "h9", "BK9"
    p.holes.append(twin)
    with pytest.raises(ground.GroundError):
        ground.build(p)


def test_point_outside_is_refused():
    p = example.project()
    with pytest.raises(ground.GroundError):
        ground.column_at(ground.build(p), 0.0, 0.0)
