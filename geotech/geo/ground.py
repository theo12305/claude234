"""The ground model: which layers of the boreholes form one unit (Baugrundschicht), and the surfaces between them.

One model feeds the sections, the 3D view and the calculations, so they cannot disagree. Every borehole gets a base for
every unit, in order from top to bottom; between boreholes the bases are linear on a triangulation. Linear
interpolation keeps the order, so units never cross. Nothing is shown outside the outer boreholes. No Streamlit.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from geo import params, soils
from geo.i18n import t
from geo.model import Hole, Layer, Project, Unit, new_id


# ---------------------------------------------------------------- units: proposal

@dataclass
class _Run:
    """Neighbouring layers of a borehole that belong together."""
    layers: list[Layer]
    mid: float  # height of the middle [m NHN] or minus depth
    thick: float

    @property
    def lead(self) -> Layer:
        return self.layers[0]


def _family(la: Layer) -> str:
    c = la.soil.cls
    return {"X": "G", "K": "F", "W": "F"}.get(c, c)


def _soft(la: Layer) -> bool:
    return la.state in ("breiig", "weich", "sehr locker") or _family(la) in ("H", "F")


def _alike(a: Layer, b: Layer) -> float:
    """How well two layers fit into one unit: above 0 they may, below 0 they must not."""
    fa, fb = _family(a), _family(b)
    if not fa or not fb or _soft(a) != _soft(b):
        return -9
    if fa != fb:
        near = {frozenset("UL"), frozenset("TL"), frozenset("LM"), frozenset("UT")}
        return .8 if frozenset((fa, fb)) in near else -9
    if fa == "R" and a.soil.main != b.soil.main:
        return -9
    score = 3.0
    if a.state and b.state and a.state != b.state:
        score -= 1.0
    if a.soil_group != b.soil_group:
        score -= .6
    return score


def _runs(h: Hole) -> list[_Run]:
    out: list[_Run] = []
    for la, top in zip(h.layers, h.tops()):
        mid, thick = (h.z or 0.0) - (top + la.bottom) / 2, la.bottom - top
        if out and _alike(out[-1].layers[-1], la) >= 2.4 and _alike(out[-1].lead, la) >= 2.4:
            r = out[-1]
            r.mid = (r.mid * r.thick + mid * thick) / (r.thick + thick)
            r.thick += thick
            r.layers.append(la)
        else:
            out.append(_Run([la], mid, thick))
    return out


def _align(units: list[list[_Run]], runs: list[_Run]) -> list[int | None]:
    """Needleman-Wunsch: for every run the index of its unit, or None for a new unit. Keeps the order."""
    def score(u: list[_Run], r: _Run) -> float:
        like = min(_alike(o.lead, r.lead) for o in u)
        if like <= 0:
            return -9
        mean = sum(o.mid for o in u) / len(u)
        return like + 1.0 - min(2.0, abs(mean - r.mid) / 3.0)
    n, m, gap = len(units), len(runs), -.4
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if i or j:
                best[i][j] = max(best[i - 1][j] + gap if i else -1e9, best[i][j - 1] + gap if j else -1e9,
                                 best[i - 1][j - 1] + score(units[i - 1], runs[j - 1]) if i and j else -1e9)
    out: list[int | None] = [None] * m
    i, j = n, m
    while i and j:
        if abs(best[i][j] - best[i - 1][j - 1] - score(units[i - 1], runs[j - 1])) < 1e-9:
            out[j - 1] = i - 1
            i, j = i - 1, j - 1
        elif abs(best[i][j] - best[i - 1][j] - gap) < 1e-9:
            i -= 1
        else:
            j -= 1
    return out


def suggest_units(p: Project) -> list[Unit]:
    """Groups the layers of all boreholes into units, sets ``layer.unit`` and returns the units from top to bottom.
    A proposal: the engineer confirms or changes it. Soft and organic layers are never merged with firm ones."""
    borings = sorted(p.borings, key=lambda h: -len(_runs(h)))
    units: list[list[_Run]] = []
    for h in borings:
        runs = _runs(h)
        where = _align(units, runs)
        merged: list[list[_Run]] = []
        i = 0
        for r, w in zip(runs, where):
            if w is None:
                merged.append([r])
                continue
            merged += units[i:w]
            merged.append(units[w] + [r])
            i = w + 1
        units = merged + units[i:]
    out, names = [], {}
    for members in units:
        thickest = max((r for r in members), key=lambda r: r.thick)
        lead = max(thickest.layers, key=lambda la: la.bottom)
        layers = [la for r in members for la in r.layers]
        states = [la.state for la in layers if la.state]
        # the least favourable state of the unit counts
        state = min(states, key=soils.STATES.index) if states else ""
        soil = lead.soil
        name = soils.describe(replace(soil, seconds=())) if soil.mains else t("Unbekannt")
        if soil.cls == "A":
            name = t("Auffüllung")
        names[name] = names.get(name, 0) + 1
        uid = new_id("s", [u.id for u in out])
        code, group = soils.to_code(soil), lead.soil_group
        u = Unit(uid, name if names[name] == 1 else f"{name} {names[name]}", code, group, state, soil.colour)
        apply_typical(u)
        out.append(u)
        for la in layers:
            la.unit = uid
    _separate_colours(out)
    return out


def _separate_colours(units: list[Unit]) -> None:
    """Units with the same soil type get different shades."""
    seen: dict[str, int] = {}
    for u in units:
        n = seen.get(u.colour, 0)
        seen[u.colour] = n + 1
        if n:
            rgb = [int(u.colour[i:i + 2], 16) for i in (1, 3, 5)]
            f = 1 - .16 * min(n, 4)
            u.colour = "#" + "".join(f"{round(c * f):02x}" for c in rgb)


def apply_typical(u: Unit) -> bool:
    """Fills the parameters with the cautious typical values of group and state. False when there are none."""
    typ = params.typical(u.group, u.state)
    for key in ("gamma", "gamma_sub", "phi", "c", "cu", "es", "ve", "we", "kf"):
        setattr(u, key, None)
    u.confirmed = False
    if typ is None:
        u.source = ""
        return False
    for key, value in typ.proposal().items():
        setattr(u, key, value)
    u.source = params.SOURCE
    return True


# ---------------------------------------------------------------- surfaces

class GroundError(ValueError):
    """Why there is no model; the text is meant for the user."""


@dataclass
class Ground:
    units: list[Unit]
    holes: list[Hole]
    z: np.ndarray                     # ground level per hole [m NHN]
    bases: np.ndarray                 # base per hole and unit [m NHN]
    ends: np.ndarray                  # height of the final depth per hole
    triangles: np.ndarray | None      # corner indices, None with fewer than 3 boreholes or all in one line
    estimated: set[str] = field(default_factory=set)       # holes that end above bases other holes know
    open_units: set[str] = field(default_factory=set)      # units whose base no borehole reached
    known: np.ndarray | None = None                        # True where a base was drilled through

    @property
    def xy(self) -> np.ndarray:
        return np.array([[h.x, h.y] for h in self.holes], float)


def order_problems(p: Project) -> list[str]:
    """Boreholes where units are missing or not in the order of the unit list."""
    rank = {u.id: i for i, u in enumerate(p.units)}
    out = []
    for h in p.borings:
        ranks = [rank.get(la.unit) for la in h.layers]
        if None in ranks:
            out.append(t("{hole}: Schicht {i} ist keiner Baugrundschicht zugeordnet.", hole=h.name, i=ranks.index(None) + 1))
        elif any(b < a for a, b in zip(ranks, ranks[1:])):
            i = next(i for i, (a, b) in enumerate(zip(ranks, ranks[1:])) if b < a)
            out.append(t("{hole}: „{lower}“ liegt unter „{upper}“, in der Liste aber darüber. Reihenfolge ändern oder "
                         "eine eigene Schicht (Linse) anlegen.", hole=h.name, upper=p.units[ranks[i]].name,
                         lower=p.units[ranks[i + 1]].name))
    return out


def build(p: Project) -> Ground:
    """The model from the units assigned to the layers. Raises GroundError with the reason when it is not possible."""
    holes = [h for h in p.borings if h.placed]
    if len(holes) < 2:
        raise GroundError(t("Für Schnitt und Modell braucht es mindestens zwei Bohrungen mit Lage und Ansatzhöhe."))
    if not p.units:
        raise GroundError(t("Zuerst unter „Schichten & Kennwerte“ die Baugrundschichten festlegen."))
    problems = order_problems(p)
    if problems:
        raise GroundError(" ".join(problems))
    for h in holes:
        if any(b <= a for a, b in zip([0.0] + [la.bottom for la in h.layers], [la.bottom for la in h.layers])):
            raise GroundError(t("{hole}: Schichttiefen prüfen.", hole=h.name))
    xy = np.array([[h.x, h.y] for h in holes], float)
    for i in range(len(holes)):
        if any(math.hypot(*(xy[i] - xy[j])) < .05 for j in range(i)):
            raise GroundError(t("Zwei Bohrungen am selben Punkt."))
    used = {la.unit for h in holes for la in h.layers}
    units = [u for u in p.units if u.id in used]
    rank = {u.id: i for i, u in enumerate(units)}
    n, k = len(holes), len(units)
    z = np.array([h.z for h in holes], float)
    ends = np.array([h.z - h.layers[-1].bottom for h in holes], float)
    base = np.full((n, k), np.nan)
    known = np.zeros((n, k), bool)
    for i, h in enumerate(holes):
        last = rank[h.layers[-1].unit]
        level = h.z
        for u in range(last):  # units above the last one are drilled through or absent (no thickness)
            bottoms = [la.bottom for la in h.layers if rank[la.unit] == u]
            if bottoms:
                level = h.z - max(bottoms)
            base[i, u], known[i, u] = level, True
    estimated, open_units = set(), set()
    for u in range(k):
        have = np.where(known[:, u])[0]
        reached = [i for i, h in enumerate(holes) if any(rank[la.unit] == u for la in h.layers)]
        if len(have) == 0:
            open_units.add(units[u].id)
        for i in range(n):
            if known[i, u]:
                continue
            above = base[i, u - 1] if u else z[i]
            if len(have):
                guess = _idw(xy, base[:, u], have, i)
                value = min(guess, above, ends[i])
                estimated.add(holes[i].id)
            else:  # nobody knows the base: the model ends at the depth that was explored
                value = ends[i] if i in reached else min(above, _idw(xy, ends, np.array(reached), i))
            base[i, u] = min(value, above)
    return Ground(units, holes, z, base, ends, _triangulate(xy), estimated, open_units, known)


def _idw(xy: np.ndarray, values: np.ndarray, have: np.ndarray, i: int) -> float:
    """Inverse distance weighting: stays within the range of the known values."""
    d2 = ((xy[have] - xy[i]) ** 2).sum(axis=1)
    if d2.min() < 1e-9:
        return float(values[have][d2.argmin()])
    w = 1 / d2
    return float((values[have] * w).sum() / w.sum())


def _triangulate(xy: np.ndarray) -> np.ndarray | None:
    if len(xy) < 3:
        return None
    c = xy - xy.mean(axis=0)
    sv = np.linalg.svd(c, compute_uv=False)
    if sv[1] < 1e-3 * sv[0]:  # all in one line
        return None
    from scipy.spatial import Delaunay, QhullError
    try:
        tri = Delaunay(c).simplices
    except QhullError:
        return None
    a, b, d = c[tri[:, 0]], c[tri[:, 1]], c[tri[:, 2]]
    area = np.abs((b - a)[:, 0] * (d - a)[:, 1] - (b - a)[:, 1] * (d - a)[:, 0]) / 2
    return tri[area > 1e-6 * area.max()]


def weights(g: Ground, x: float, y: float) -> list[tuple[int, float]] | None:
    """Boreholes and their weights for the point, None outside the outer boreholes."""
    if g.triangles is None:
        return None
    xy = g.xy
    for tri in g.triangles:
        a, b, c = xy[tri]
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / det
        v = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / det
        if u >= -1e-9 and v >= -1e-9 and u + v <= 1 + 1e-9:
            return [(int(tri[0]), 1 - u - v), (int(tri[1]), u), (int(tri[2]), v)]
    return None


# ---------------------------------------------------------------- section line

@dataclass
class Cut:
    length: float
    dist: list[float]
    ground: list[float]
    bases: list[list[float]]           # per unit
    holes: list[tuple[Hole, float]]
    water: list[tuple[float, float]]


def cut(p: Project, g: Ground, holes: list[Hole]) -> Cut:
    """The surfaces along the line through the boreholes. Bends of the triangulation are taken exactly."""
    index = {h.id: i for i, h in enumerate(g.holes)}
    chosen = [h for h in holes if h.id in index]
    if len(chosen) < 2:
        raise GroundError(t("Ein Schnitt braucht mindestens zwei Bohrungen mit Schichten, Lage und Ansatzhöhe."))
    if any(a.id == b.id for a, b in zip(chosen, chosen[1:])):
        raise GroundError(t("Eine Bohrung steht zweimal hintereinander in der Schnittlinie."))
    xy = g.xy
    edges = set()
    if g.triangles is not None:
        for tri in g.triangles:
            edges |= {tuple(sorted((int(tri[i]), int(tri[i - 1])))) for i in range(3)}
    dist, rows, marks, start = [], [], [], 0.0
    for n, (a, b) in enumerate(zip(chosen, chosen[1:])):
        ia, ib = index[a.id], index[b.id]
        pa, pb = xy[ia], xy[ib]
        length = float(np.hypot(*(pb - pa)))
        cuts = {0.0, 1.0}
        for e in edges:
            q, r = xy[e[0]], xy[e[1]]
            d, f = pb - pa, r - q
            det = d[0] * f[1] - d[1] * f[0]
            if abs(det) < 1e-9 * length * np.hypot(*f):
                continue
            s = ((q - pa)[0] * f[1] - (q - pa)[1] * f[0]) / det
            o = ((q - pa)[0] * d[1] - (q - pa)[1] * d[0]) / det
            if 1e-6 < s < 1 - 1e-6 and -1e-9 <= o <= 1 + 1e-9:
                cuts.add(float(s))
        for s in sorted(cuts):
            if n and s == 0.0:
                continue
            ws = [(ia, 1 - s), (ib, s)]
            if 0 < s < 1:
                point = pa + s * (pb - pa)
                ws = weights(g, *point) or ws
            dist.append(start + s * length)
            rows.append([sum(w * g.z[i] for i, w in ws)] + [sum(w * g.bases[i, k] for i, w in ws)
                                                           for k in range(len(g.units))])
        marks.append((a, start))
        start += length
    marks.append((chosen[-1], start))
    water = [(d, h.z - h.water_level) for h, d in marks if h.water_level is not None]
    cols = list(zip(*rows))
    return Cut(start, dist, list(map(float, cols[0])), [list(map(float, c)) for c in cols[1:]], marks,
               water if len(water) > 1 else [])


# ---------------------------------------------------------------- columns for calculations

@dataclass
class Column:
    """The ground at one place: (unit, top depth, bottom depth), the explored depth, the water and remarks."""
    layers: list[tuple[Unit, float, float]]
    explored: float
    z: float | None
    water: float | None
    notes: list[str] = field(default_factory=list)


def column_of_hole(p: Project, h: Hole) -> Column:
    out: list[tuple[Unit, float, float]] = []
    for la, top in zip(h.layers, h.tops()):
        u = p.unit(la.unit)
        if u is None:
            raise GroundError(t("{hole}: Schicht bis {b:.2f} m ist keiner Baugrundschicht zugeordnet.", hole=h.name,
                                b=la.bottom))
        if out and out[-1][0].id == u.id:
            out[-1] = (u, out[-1][1], la.bottom)
        else:
            out.append((u, top, la.bottom))
    if not out:
        raise GroundError(t("{hole} hat keine Schichten.", hole=h.name))
    return Column(out, h.layers[-1].bottom, h.z, h.water_level)


def column_at(g: Ground, x: float, y: float) -> Column:
    ws = weights(g, x, y)
    if ws is None:
        raise GroundError(t("Der Punkt liegt außerhalb der äußeren Bohrungen."))
    z = sum(w * g.z[i] for i, w in ws)
    base = [sum(w * g.bases[i, k] for i, w in ws) for k in range(len(g.units))]
    end = sum(w * g.ends[i] for i, w in ws)
    out, top = [], z
    for u, b in zip(g.units, base):
        if top - b > 1e-6:
            out.append((u, z - top, z - b))
        top = min(top, b)
    used = [(g.holes[i], w) for i, w in ws if w > 1e-9]
    levels = [(h.z - h.water_level, w) for h, w in used if h.water_level is not None]
    water = z - sum(v * w for v, w in levels) if len(levels) == len(used) else None
    near = min(math.hypot(h.x - x, h.y - y) for h in g.holes)
    notes = [t("Interpoliert zwischen {names}, nächste Bohrung {d:.1f} m entfernt.",
               names=", ".join(h.name for h, _ in used), d=near)]
    if any(h.id in g.estimated for h, _ in used):
        notes.append(t("Unterkanten unter der Endteufe einzelner Bohrungen sind geschätzt."))
    return Column(out, z - end, z, water, notes)


def leave_one_out(p: Project) -> list[tuple[str, str, float]]:
    """How far the model misses each inner borehole when it is left out: (hole, unit, predicted minus drilled [m])."""
    full = build(p)
    out = []
    for h in full.holes:
        rest = replace(p, holes=[o for o in p.holes if o.id != h.id])
        try:
            g = build(rest)
        except GroundError:
            continue
        ws = weights(g, h.x, h.y)
        if ws is None:
            continue
        i = full.holes.index(h)
        for k, u in enumerate(full.units):
            if not full.known[i, k] or u.id not in [v.id for v in g.units]:
                continue
            j = [v.id for v in g.units].index(u.id)
            out.append((h.name, u.name, float(sum(w * g.bases[a, j] for a, w in ws) - full.bases[i, k])))
    return out


def volumes(g: Ground) -> list[tuple[Unit, float]]:
    """Volume of each unit between the outer boreholes [m³], exact for the triangulated model."""
    if g.triangles is None:
        return []
    out, xy = [], g.xy
    for k, u in enumerate(g.units):
        upper = g.bases[:, k - 1] if k else g.z
        thick = upper - g.bases[:, k]
        total = 0.0
        for tri in g.triangles:
            a, b, c = xy[tri]
            area = abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2
            total += area * float(thick[tri].mean())
        out.append((u, total))
    return out
