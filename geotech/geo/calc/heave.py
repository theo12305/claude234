"""Hydraulic heave (limit state HYD) inside a sheet-piled excavation: steady plane seepage around the wall by finite volumes,
symmetrical excavation, layers with their own permeability; stability of the soil body after Terzaghi. No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from geo.calc.trace import FACTORS, WATER, Check, Refusal, Soil, Trace, cuts
from geo.i18n import num, t


def _axis(marks: list[float], step: float, end: float, growth: float = 1.15) -> np.ndarray:
    """Nodes from marks[0] to ``end`` that hit every mark: about ``step`` between the marks, growing beyond the last one."""
    out = [marks[0]]
    for a, b in zip(marks, marks[1:]):
        n = max(1, math.ceil((b - a) / step - 1e-9))
        out += [a + (b - a) * (i + 1) / n for i in range(n)]
    d = step
    while out[-1] < end - 1e-9:
        d *= growth
        out.append(min(out[-1] + d, end) if end - out[-1] - d > .5 * d else end)
    return np.array(out)


@dataclass
class Flow:
    x: np.ndarray        # m, 0 = wall, negative outside
    y: np.ndarray        # m below the outer water level
    head: np.ndarray     # potential above the inner water level [m], x by y
    split: int           # first column inside
    toe: float

    def mean(self, z: float, width: float) -> float:
        """Mean potential on the level z (m below the outer level) over ``width`` from the wall."""
        j = int(np.argmin(abs(self.y - z)))
        inner = self.head[self.split:, j]
        first = (self.head[self.split - 1, j] + inner[0]) / 2 if z >= self.toe - 1e-9 else inner[0]
        xs, hs = np.concatenate([[0.0], self.x[self.split:]]), np.concatenate([[first], inner])
        g = np.linspace(0, width, 1001)
        return float(np.trapezoid(np.interp(g, xs, hs), g) / width)


def seepage(dh: float, toe: float, half: float | None, layers: list[tuple[float, float]] | None = None, base: float | None = None, inner: float | None = None,
            fine: int = 24, wide: float = 1.0) -> Flow:
    """``dh``: difference of the water levels, ``toe``: wall toe, ``inner``: inner surface where the potential is 0 (default dh), ``base``: impervious
    base, all in m below the outer level; ``half``: half width of the excavation (None = wide); ``layers``: (lower edge, kf)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    inner = dh if inner is None else inner
    t_in = toe - inner
    size = max(t_in, .3 * toe)
    step = min(t_in, toe) / fine
    far = 40 * max(toe, 2.0) * wide
    bottom = base if base is not None else far
    edges = [z for z, _ in layers or [] if 1e-6 < z < bottom - 1e-6]
    marks = [0.0]
    for v in sorted({inner, toe, *edges, min(toe + size, bottom)}):
        if v - marks[-1] > 1e-6 and v <= bottom + 1e-9:
            marks.append(v)
    near = [m for m in marks if m <= max(toe + size, inner) + 1e-9]
    y = _axis(near, step, near[-1])
    later = [m for m in marks if m > near[-1] + 1e-9] + [bottom]
    for a in later:  # growing steps between deeper layer boundaries
        if a > y[-1] + 1e-9:
            d = (y[-1] - y[-2]) if len(y) > 1 else step
            more = _axis([0.0], d, a - y[-1])[1:] + y[-1]
            y = np.concatenate([y, more])

    def side(length, uniform):
        faces = _axis([0.0, min(uniform, length)], step, length)
        return (faces[1:] + faces[:-1]) / 2, np.diff(faces)
    xo, wo = side(far, 1.5 * size)
    xi, wi = side(half if half else far, 1.5 * size)
    x, w, split = np.concatenate([-xo[::-1], xi]), np.concatenate([wo[::-1], wi]), len(xo)
    nx, ny = len(x), len(y)
    dy = np.diff(y)
    mid = (y[1:] + y[:-1]) / 2
    k = np.ones(ny - 1)
    if layers:
        ends, ks = np.array([z for z, _ in layers]), np.array([v for _, v in layers])
        k = ks[np.minimum(np.searchsorted(ends, mid), len(ks) - 1)]
        k = k / k.max()
    # conductances: vertical between rows, horizontal between columns (upper and lower half of a row apart)
    vert = w[:, None] * (k / dy)[None, :]
    half_row = k * dy / 2
    upper = np.concatenate([[0], half_row])   # part of the row above the node
    lower = np.concatenate([half_row, [0]])
    horiz = np.repeat(((upper + lower)[None, :]), nx - 1, 0) / np.diff(x)[:, None]
    wall = np.where(y > toe + 1e-9, upper + lower, np.where(abs(y - toe) <= 1e-9, lower, 0.0))
    horiz[split - 1] = wall / (x[split] - x[split - 1])
    fixed = np.zeros((nx, ny), bool)
    value = np.zeros((nx, ny))
    fixed[:split, 0], value[:split, 0] = True, dh
    fixed[split:, y <= inner + 1e-9] = True
    idx = np.arange(nx * ny).reshape(nx, ny)
    a = np.concatenate([idx[:, :-1].ravel(), idx[:-1].ravel()])
    b = np.concatenate([idx[:, 1:].ravel(), idx[1:].ravel()])
    c = np.concatenate([vert.ravel(), horiz.ravel()])
    free = ~fixed.ravel()
    diag = np.bincount(a, c, nx * ny) + np.bincount(b, c, nx * ny)
    new = np.cumsum(free) - 1
    val = value.ravel()
    both = free[a] & free[b]
    rows = np.concatenate([new[a[both]], new[b[both]], new[free.nonzero()[0]]])
    cols = np.concatenate([new[b[both]], new[a[both]], new[free.nonzero()[0]]])
    m = coo_matrix((np.concatenate([-c[both], -c[both], diag[free]]), (rows, cols))).tocsc()
    rhs = np.zeros(nx * ny)
    one, two = free[a] & ~free[b], free[b] & ~free[a]
    np.add.at(rhs, a[one], c[one] * val[b[one]]), np.add.at(rhs, b[two], c[two] * val[a[two]])
    out = val.copy()
    out[free] = spsolve(m, rhs[free])
    return Flow(x, y, out.reshape(nx, ny), split, toe)


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    flow: Flow
    needed: float | None = None  # wall toe [m below ground] at which mu = 1
    figure: dict = field(default_factory=dict)


def _bodies(layers: list[Soil], flow: Flow, outside: float, pit: float, inside: float, toe: float, half: float | None):
    """Terzaghi bodies from the wall toe and from every layer boundary inside the embedment: (lower edge, width, head, S, G)."""
    ends = [toe] + [la.bottom for la in layers if pit + .2 < la.bottom < toe - 1e-6]
    out = []
    for z in ends:
        width = min((z - pit) / 2, half or 1e9)
        head = flow.mean(z - outside, width)
        weight = sum((b - a) * g for a, b, _, g in cuts(layers, inside, pit, z))
        out.append((z, width, head, WATER * head * width, weight * width))
    return out


def _prepare(layers: list[Soil], kfs: list[float | None], outside: float) -> list[tuple[float, float]] | None:
    if any(v is None for v in kfs):
        return None
    return [(la.bottom - outside, v) for la, v in zip(layers, kfs) if la.bottom > outside + 1e-6]


def utilisation(layers, kfs, outside, pit, inside, toe, half, base, gamma_h, g_stb, layered, fine=24):
    flow = seepage(inside - outside, toe - outside, half, _prepare(layers, kfs, outside) if layered else None, None if base is None else base - outside,
                   fine=fine)
    bodies = _bodies(layers, flow, outside, pit, inside, toe, half)
    mus = [s * gamma_h / (g * g_stb) if g > 0 else 99.0 for *_, s, g in bodies]
    return flow, bodies, mus


def design(layers: list[Soil], kfs: list[float | None], outside: float, pit: float, inside: float, toe: float, width: float | None, situation: str = "BS-T",
           favourable: bool = False, base: float | None = None) -> Result:
    """All levels in m below ground: ``outside`` water level behind the wall, ``pit`` excavation base, ``inside`` water level inside (at or below the base),
    ``toe`` wall toe, ``base`` impervious base. ``width``: clear width of the excavation, None = very wide."""
    if not toe > pit > 0:
        raise Refusal(t("Der Wandfuß muss unter der Baugrubensohle liegen."))
    if inside < pit - 1e-9 or inside >= toe:
        raise Refusal(t("Der Innenwasserstand muss zwischen Baugrubensohle und Wandfuß liegen."))
    if inside - outside <= .01:
        raise Refusal(t("Der Wasserstand außen liegt nicht über dem Innenwasserstand: keine Strömung in die Baugrube."))
    if layers[-1].bottom < toe - 1e-6:
        raise Refusal(t("Die Erkundung reicht nicht bis zum Wandfuß."))
    if base is not None and base < toe + .1:
        raise Refusal(t("Die Wand bindet in die dichte Schicht ein: Es gibt keine Umströmung. Dann ist der Auftrieb der dichten Schicht zu prüfen."))
    if width is not None and width < .5:
        raise Refusal(t("Die Baugrube ist zu schmal."))
    f, tr, notes = FACTORS[situation], Trace(), []
    gamma_h, half = f["h_fav" if favourable else "h_unf"], width / 2 if width else None
    args = (outside, pit, inside, toe, half, base, gamma_h, f["u_stb"])
    runs = {t("einheitlicher Boden"): utilisation(layers, kfs, *args, False)}
    layered = _prepare(layers, kfs, outside) is not None and len({v for v in kfs}) > 1
    if layered:
        runs[t("kf-Werte der Schichten")] = utilisation(layers, kfs, *args, True)
    else:
        notes.append(t("Mit einheitlicher Durchlässigkeit gerechnet: Unterschiede zwischen den Schichten können das Ergebnis verschlechtern."))
    checks, best = [], None
    tr.head(t("Eingangswerte"))
    tr.add("Δh", f"{num(inside)} − {num(outside)}", inside - outside, "m"), tr.add("t", f"{num(toe)} − {num(pit)}", toe - pit, "m")
    tr.add("γ_H; γ_G,stb", t("günstiger Untergrund") if favourable else t("ungünstiger Untergrund"), f"{num(gamma_h)}; {num(f['u_stb'])}")
    for name, (flow, bodies, mus) in runs.items():
        tr.head(t("Strömung: {name}", name=name))
        for (z, wide, head, s, g), mu in zip(bodies, mus):
            label = t("Körper bis {z:.2f} m", z=z)
            tr.add(f"{label}: h_m", t("mittlere Potentialhöhe über {b:.2f} m Breite", b=wide), head, "m", 3)
            tr.add(f"{label}: S_k", f"{num(WATER, 1)} · {num(head, 3)} · {num(wide)}", s, "kN/m", 1), tr.add(f"{label}: G'_k", t("Gewicht unter Auftrieb"), g, "kN/m", 1)
            tr.add(f"{label}: μ", f"{num(gamma_h)} · {num(s, 1)} / ({num(f['u_stb'])} · {num(g, 1)})", mu)
        i = int(np.argmax(mus))
        checks.append(Check(t("Hydraulischer Grundbruch, {name}", name=name), mus[i], t("Körper bis {z:.2f} m unter Gelände", z=bodies[i][0])))
        if best is None or mus[i] > best[0]:
            best = (mus[i], flow, bodies[i])
    # wall length at which the worst case is just fulfilled
    needed = None

    def worst(depth):
        a = (outside, pit, inside, depth, half, base, gamma_h, f["u_stb"])
        return max(max(utilisation(layers, kfs, *a, m, 12)[2]) for m in ((False, True) if layered else (False,)))
    lo, hi = max(pit, inside) + .3, min(layers[-1].bottom, (base or 1e9) - .15)
    if hi > lo and worst(hi) <= 1:
        for _ in range(9):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if worst(mid) <= 1 else (mid, hi)
        needed = math.ceil(hi * 20) / 20
    if width is None:
        notes.append(t("Für eine sehr breite Baugrube gerechnet. In einer schmalen Baugrube ist die Ausnutzung bis doppelt so hoch: Breite eingeben."))
    notes += [t("Ebene Strömung, also für lange Wandabschnitte. In den Ecken der Baugrube ist das Potential höher: dort die Wand länger ausführen."),
              t("Der Wasserstand außen ist ohne Absenkung durch den Zufluss angesetzt (sichere Seite)."),
              t("Unter der erkundeten Tiefe wird die letzte Schicht fortgesetzt, wenn keine dichte Schicht eingegeben ist.")]
    return Result(checks, tr, notes, best[1], needed, {"body": best[2], "outside": outside, "pit": pit, "inside": inside, "toe": toe, "half": half})
