"""Charts of the laboratory trials (trials.py). No Streamlit."""
from __future__ import annotations

import math

from geo.draw.plot import GREEN, RED, TEAL, curve, dots, frame
from geo.draw.scene import GREY, INK, Scene
from geo.i18n import num, t
from geo.trials import KINDS, Evaluation


def sheet(kind: str, name: str, e: Evaluation) -> Scene | None:
    """The chart of a trial, None for trials without one (single numbers)."""
    draw = {"shear": _shear, "proctor": _proctor, "oedometer": _oedometer, "uniaxial": _uniaxial}.get(kind)
    if draw is None:
        return None
    s = Scene(190, 118)
    s.text(8, 7, f"{t(KINDS[kind][0])}: {name}", 3, bold=True)
    s.text(182, 7, e.answer, 2.6, bold=True, anchor="end", colour=TEAL)
    draw(s, e.figure)
    return s


def _shear(s: Scene, f: dict) -> None:
    top_x = max(a for a, _ in f["peak"]) * 1.2
    phi, c = f["line"]
    tan = math.tan(math.radians(phi))
    top_y = max([b for _, b in f["peak"]] + [c + top_x * tan]) * 1.08
    k = min(160 / top_x, 86 / top_y)  # same scale on both axes, so that the angle is true
    px, py = frame(s, 20, 18, top_x * k, top_y * k, (0, top_x), (0, top_y), "", "σ' [kN/m²]", "τ [kN/m²]")
    curve(s, px, py, (0, top_x), (c, c + top_x * tan)), dots(s, px, py, f["peak"])
    if f.get("rest_line"):
        pr, cr = f["rest_line"]
        curve(s, px, py, (0, top_x), (cr, cr + top_x * math.tan(math.radians(pr))), RED, .4, (2, 1))
    dots(s, px, py, f["rest"], RED)
    s.circle(24, 13, .9, fill=INK, colour=None), s.text(26, 13.8, t("Bruch"), 2.1)
    if f["rest"]:
        s.circle(44, 13, .9, fill=RED, colour=None), s.text(46, 13.8, t("Restscherfestigkeit"), 2.1)


def _proctor(s: Scene, f: dict) -> None:
    xs, ys = f["curve"]
    w, rho = f["opt"]
    lo, hi = min(p[1] for p in f["points"]), max(max(ys), f["field"] or 0)
    x0, x1 = max(0.0, math.floor(xs[0] - 1)), math.ceil(xs[-1] + 1)
    y0, y1 = math.floor((min(lo, f["field"] or lo) - .03) * 20) / 20, math.ceil((hi + .03) * 20) / 20
    px, py = frame(s, 22, 16, 160, 88, (x0, x1), (y0, y1), "", "w [%]", "ρd [g/cm³]")
    if f["rho_s"]:
        for sr, colour, dash in ((1.0, GREY, None), (.8, GREY, (2, 1))):
            pts = [(x0 + (x1 - x0) * i / 200, 0) for i in range(201)]
            pts = [(a, f["rho_s"] / (1 + a / 100 * f["rho_s"] / sr)) for a, _ in pts]
            pts = [p for p in pts if y0 <= p[1] <= y1]
            if len(pts) > 1:
                curve(s, px, py, *zip(*pts), colour, .35, dash)
                a, b = pts[len(pts) // 8]
                s.text(px(a) + 1, py(b) + 1, f"Sr = {num(sr * 100, 0)} %", 2, colour=GREY)
    for share in (1.0, .97, .95):
        if share * rho >= y0:
            s.line(px(x0), py(share * rho), px(x1), py(share * rho), .2, GREEN, dash=(1, 1))
            s.text(px(x1) - 1, py(share * rho) - .7, f"{num(share * 100, 0)} %", 2, anchor="end", colour=GREEN)
    if f["field"]:
        s.line(px(x0), py(f["field"]), px(x1), py(f["field"]), .3, RED), s.text(px(x0) + 1, py(f["field"]) - .7, t("ρd im Feld"), 2, colour=RED)
    curve(s, px, py, xs, ys), dots(s, px, py, f["points"])
    s.line(px(w), py(rho), px(w), py(y0), .25, TEAL, dash=(2, 1)), s.circle(px(w), py(rho), 1.2, fill="#ffffff", colour=TEAL, width=.5)


def _oedometer(s: Scene, f: dict) -> None:
    pts = [(a, b) for a, b in f["points"] if a > 0]
    lo, hi = min(a for a, _ in pts) * .7, max(a for a, _ in pts) * 1.4
    top = max(max(b for _, b in f["points"]), .5) * 1.12
    px, py = frame(s, 20, 18, 96, 86, (lo, hi), (min(0.0, min(b for _, b in f["points"])), top), t("Druck-Setzungs-Linie"), "σ' [kN/m²]", "ε [%]",
                   down=True, log=True)
    curve(s, px, py, *zip(*pts)), dots(s, px, py, pts)
    ms = f["moduli"]
    big = max(m[2] for m in ms) * 1.15
    px, py = frame(s, 134, 18, 48, 86, (0, len(ms)), (0, big), t("Steifemodul [MN/m²]"), t("Laststufe [kN/m²]"), "", xt=[])
    for i, (a, b, e, first) in enumerate(ms):
        s.rect(px(i + .15), py(e), px(.7) - px(0), py(0) - py(e), fill=TEAL if first else "#a5cdd6", colour=None)
        s.text(px(i + .5), py(e) - .8, num(e, 1), 1.9, anchor="middle")
        s.text(px(i + .5), py(0) + 3, num(b, 0), 1.7, anchor="middle")


def _uniaxial(s: Scene, f: dict) -> None:
    xs, ys = zip(*f["curve"])
    e, qu = f["peak"]
    px, py = frame(s, 22, 16, 160, 88, (0, max(xs) * 1.05), (0, max(ys) * 1.12), "", "ε [%]", "σ [kN/m²]")
    curve(s, px, py, xs, ys), dots(s, px, py, f["curve"])
    s.line(px(0), py(qu), px(e), py(qu), .25, RED, dash=(2, 1)), s.text(px(0) + 1, py(qu) - .9, f"qu = {num(qu, 0)} kN/m²", 2.2, colour=RED)
