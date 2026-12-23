"""System drawings for excavations: uplift. No Streamlit."""
from __future__ import annotations

from geo.calc import uplift
from geo.calc.trace import Soil
from geo.draw.calc_sheets import CONC, RED, _arrow, _dim, _ground
from geo.draw.scene import BLUE, INK, Scene
from geo.i18n import num, t


def _level(s: Scene, x0: float, x1: float, y: float, text: str, anchor: str = "start") -> None:
    s.line(x0, y, x1, y, .35, BLUE)
    s.poly([(x0 + 2, y - 2.1), (x0 + 4.4, y - 2.1), (x0 + 3.2, y)], fill=BLUE, colour=None)
    s.text(x0 + 6 if anchor == "start" else x1, y - .8, text, 2, colour=BLUE, anchor=anchor)


def _pressure(s: Scene, x0: float, x1: float, y: float, text: str, n: int = 9) -> None:
    for i in range(n):
        x = x0 + (x1 - x0) * (i + .5) / n
        _arrow(s, x, y + 7, x, y + .3, BLUE, .3)
    s.text((x0 + x1) / 2, y + 10, text, 2.3, anchor="middle", colour=BLUE, bold=True)


def uplift_layer(layers: list[Soil], pit: float, base: float, head: float, flood: float = 0.0, r: uplift.Result | None = None) -> Scene:
    s = Scene(190, 120)
    top = min(0.0, head) - .6
    depth = min(max(base * 1.3, base + 1.5), max(layers[-1].bottom, base + .5))
    k = 92 / (depth - top)

    def py(z):
        return 16 + (z - top) * k
    _ground(s, layers, 8, 118, py, depth, None, 122)
    s.poly([(30, py(0) - .4), (30, py(pit)), (88, py(pit)), (88, py(0) - .4)], fill="#ffffff", colour=None)
    s.poly([(30, py(0)), (30, py(pit)), (88, py(pit)), (88, py(0))], closed=False, width=.5)
    if flood:
        s.rect(30.3, py(pit - flood), 57.4, flood * k - .3, fill="#cfe5f7", colour=None), _level(s, 30, 88, py(pit - flood), "")
    s.line(8, py(base), 118, py(base), .5, INK)
    s.rect(101, py(head) - 1.5, 3, py(base) - py(head) + 5, fill="#ffffff", width=.25)
    s.rect(101.2, py(head), 2.6, py(base) - py(head) + 3.3, fill="#9cc8ec", colour=None)
    s.text(105, py(head) + .8, t("Druckspiegel"), 2, colour=BLUE), s.text(105, py(head) + 3.6, f"{num(head)} m", 2, colour=BLUE)
    s.text(59, py(pit) - 1.2 - flood * k, f"{t('Baugrubensohle')} {num(pit)} m", 2.2, anchor="middle")
    _pressure(s, 32, 86, py(base), f"u = {num(r.figure['u'], 1)} kN/m²" if r else "u")
    if r:
        s.text(59, (py(pit) + py(base)) / 2 + 1, f"G = {num(r.figure['g'], 1)} kN/m²", 2.4, bold=True, anchor="middle")
        s.text(182, 7, f"μ = {num(r.checks[0].mu)}", 3.4, bold=True, anchor="end", colour=RED)
    s.text(8, 7, t("Auftrieb der Baugrubensohle"), 2.8, bold=True)
    return s


def uplift_box(layers: list[Soil], water: float, a: float, b: float, depth: float, weight: float, r: uplift.Result | None = None) -> Scene:
    s = Scene(190, 120)
    end = min(depth * 1.35 + .5, max(layers[-1].bottom, depth + .3))
    k = min(88 / (end + .8), 70 / b)

    def py(z):
        return 20 + (z + .8) * k
    _ground(s, layers, 8, 118, py, end, water, 122)
    x0, x1 = 63 - b / 2 * k, 63 + b / 2 * k
    wall = max(1.4, min(.35 * k, 4))
    s.rect(x0, py(-.3), x1 - x0, py(depth) - py(-.3), fill=CONC, width=.45)
    s.rect(x0 + wall, py(-.3) - .3, x1 - x0 - 2 * wall, py(depth) - py(-.3) - wall + .3, fill="#ffffff", colour=None)
    s.poly([(x0 + wall, py(-.3)), (x0 + wall, py(depth) - wall), (x1 - wall, py(depth) - wall), (x1 - wall, py(-.3))], closed=False, width=.3)
    _arrow(s, 63, py(depth * .3), 63, py(depth * .3) + 9)
    s.text(65, py(depth * .3) + 5, f"G = {num(weight, 0)} kN", 2.3, bold=True, colour=RED)
    if depth > water:
        _pressure(s, x0, x1, py(depth), f"A = {num(r.figure['force'], 0)} kN" if r else "A")
    if r and r.figure["shear"]:
        for x in (x0 - 1.6, x1 + 1.6):
            _arrow(s, x, py(depth * .35), x, py(depth * .75))
        s.text(x1 + 3, py(depth * .6), f"T = {num(r.figure['shear'], 0)} kN", 2, colour=RED)
    _dim(s, x0, x1, 14, f"b = {num(b)} m, a = {num(a)} m")
    if r:
        s.text(182, 7, f"μ = {num(r.checks[0].mu)}", 3.4, bold=True, anchor="end", colour=RED)
    s.text(8, 7, t("Auftrieb des Bauwerks"), 2.8, bold=True)
    return s
