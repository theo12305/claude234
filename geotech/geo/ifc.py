"""IFC4 file of the ground model: every unit as a closed body, every borehole as cylinders with its layers, parameters as properties.
Written as plain STEP text, without a library. No Streamlit."""
from __future__ import annotations

import re
import uuid
from datetime import datetime

import numpy as np

from geo.ground import Ground
from geo.i18n import t
from geo.model import Project

_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"
_SPACE = uuid.UUID("6f0e2a3c-6a1b-4f7e-9c55-0b6a4d1c9e21")
RADIUS = .15  # m, drawn radius of the boreholes


def guid(*parts) -> str:
    """Compressed GUID of 22 characters; the same object keeps its GUID in the next export."""
    n = uuid.uuid5(_SPACE, "/".join(map(str, parts))).int
    out = ""
    for _ in range(22):
        out = _CHARS[n % 64] + out
        n //= 64
    return out


def text(value) -> str:
    out = ""
    for ch in str(value).replace("\\", "\\\\").replace("'", "''").replace("\n", " "):
        out += ch if 32 <= ord(ch) < 127 else "\\X2\\" + ch.encode("utf-16-be").hex().upper() + "\\X0\\"
    return f"'{out}'"


def real(v: float) -> str:
    s = f"{float(v):.6f}".rstrip("0")
    return s if s != "-0." else "0."


class File:
    def __init__(self):
        self.lines: list[str] = []

    def add(self, kind: str, *args) -> str:
        """Arguments: ready STEP text ('#12', '$', real(...)), lists become (...)."""
        def show(a):
            return "(" + ",".join(show(v) for v in a) + ")" if isinstance(a, (list, tuple)) else str(a)
        self.lines.append(f"#{len(self.lines) + 1}={kind}({','.join(show(a) for a in args)});")
        return f"#{len(self.lines)}"

    def point(self, *xyz) -> str:
        return self.add("IFCCARTESIANPOINT", [real(v) for v in xyz])


def body(g: Ground, k: int) -> tuple[np.ndarray, list[tuple[int, int, int]]]:
    """Points [m, heights m NHN] and outward triangles of unit k; where it thins out, top and bottom share their points."""
    n = len(g.holes)
    top = g.bases[:, k - 1] if k else g.z
    low = g.bases[:, k]
    pts = np.vstack([np.column_stack([g.xy, top]), np.column_stack([g.xy, low])])
    thick = top - low > 1e-6
    under = [i + n if thick[i] else i for i in range(n)]
    faces, edges = [], {}
    for tri in g.triangles:
        a, b, c = (int(v) for v in tri)
        pa, pb, pc = g.xy[a], g.xy[b], g.xy[c]
        if (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pc[0] - pa[0]) * (pb[1] - pa[1]) < 0:
            b, c = c, b
        if not (thick[a] or thick[b] or thick[c]):
            continue
        faces += [(a, b, c), (under[a], under[c], under[b])]
        for e in ((a, b), (b, c), (c, a)):
            edges[e] = edges.get(e, 0) + 1
    for a, b in edges:
        if (b, a) not in edges:         # outer edge: side faces
            faces += [f for f in ((a, under[a], under[b]), (a, under[b], b)) if len(set(f)) == 3]
    used = sorted({i for f in faces for i in f})
    where = {v: i for i, v in enumerate(used)}
    return pts[used], [tuple(where[i] for i in f) for f in faces]


def _epsg(crs: str) -> str:
    m = re.search(r"EPSG:\s*(\d+)", crs)
    return f"EPSG:{m.group(1)}" if m else crs


def export(p: Project, g: Ground, now: datetime | None = None) -> bytes:
    now = now or datetime.now()
    f = File()
    origin = np.floor(np.append(g.xy.min(axis=0), 0.0))        # local origin: large coordinates lose digits in many viewers
    person = f.add("IFCPERSON", "$", text(p.author or "-"), "$", "$", "$", "$", "$", "$")
    org = f.add("IFCORGANIZATION", "$", text("Baugrund & Co."), "$", "$", "$")
    both = f.add("IFCPERSONANDORGANIZATION", person, org, "$")
    app = f.add("IFCAPPLICATION", org, text("1"), text("Baugrund & Co."), text("baugrund-co"))
    owner = f.add("IFCOWNERHISTORY", both, app, "$", ".NOCHANGE.", "$", "$", "$", str(int(now.timestamp())))
    zero = f.point(0, 0, 0)
    up, east = f.add("IFCDIRECTION", ["0.", "0.", "1."]), f.add("IFCDIRECTION", ["1.", "0.", "0."])
    axes = f.add("IFCAXIS2PLACEMENT3D", zero, up, east)
    context = f.add("IFCGEOMETRICREPRESENTATIONCONTEXT", "$", text("Model"), "3", "1.E-05", axes, "$")
    units = f.add("IFCUNITASSIGNMENT", [f.add("IFCSIUNIT", "*", ".LENGTHUNIT.", "$", ".METRE."), f.add("IFCSIUNIT", "*", ".AREAUNIT.", "$", ".SQUARE_METRE."),
                                        f.add("IFCSIUNIT", "*", ".VOLUMEUNIT.", "$", ".CUBIC_METRE."), f.add("IFCSIUNIT", "*", ".PLANEANGLEUNIT.", "$", ".RADIAN.")])
    project = f.add("IFCPROJECT", text(guid(p.name, p.number, "project")), owner, text(p.name or t("Baugrund")), "$", "$", "$", "$", [context], units)
    crs = f.add("IFCPROJECTEDCRS", text(_epsg(p.crs)), text(p.crs), "$", text(p.height_system), "$", "$", "$")
    f.add("IFCMAPCONVERSION", context, crs, real(origin[0]), real(origin[1]), "0.", "1.", "0.", "1.")
    place = f.add("IFCLOCALPLACEMENT", "$", axes)
    site = f.add("IFCSITE", text(guid(p.name, p.number, "site")), owner, text(t("Baugrundmodell")), "$", "$", place, "$", "$", ".ELEMENT.", "$", "$", "$", "$", "$")
    f.add("IFCRELAGGREGATES", text(guid(p.name, p.number, "rel")), owner, "$", "$", project, [site])

    styles: dict[str, str] = {}

    def style(colour: str) -> str:
        if colour not in styles:
            rgb = f.add("IFCCOLOURRGB", "$", *(real(int(colour[i:i + 2], 16) / 255) for i in (1, 3, 5)))
            shade = f.add("IFCSURFACESTYLESHADING", rgb, "0.")
            styles[colour] = f.add("IFCSURFACESTYLE", text(colour), ".BOTH.", [shade])
        return styles[colour]
    parts = []

    def element(key, name: str, kind: str, items: list[tuple[str, str]], shape: str, props: list[tuple[str, object]]) -> None:
        for item, colour in items:
            f.add("IFCSTYLEDITEM", item, [style(colour)], "$")
        rep = f.add("IFCSHAPEREPRESENTATION", context, text("Body"), text(shape), [i for i, _ in items])
        whole = f.add("IFCPRODUCTDEFINITIONSHAPE", "$", "$", [rep])
        el = f.add("IFCGEOGRAPHICELEMENT", text(guid(p.name, p.number, key)), owner, text(name), "$", text(kind), f.add("IFCLOCALPLACEMENT", place, axes), whole, "$", ".USERDEFINED.")
        single = [f.add("IFCPROPERTYSINGLEVALUE", text(a), "$", f"IFCREAL({real(v)})" if isinstance(v, (int, float)) and not isinstance(v, bool)
                        else f"IFCBOOLEAN({'.T.' if v else '.F.'})" if isinstance(v, bool) else f"IFCTEXT({text(v)})", "$") for a, v in props if v is not None and v != ""]
        if single:
            pset = f.add("IFCPROPERTYSET", text(guid(p.name, p.number, key, "pset")), owner, text(t("Baugrund")), "$", single)
            f.add("IFCRELDEFINESBYPROPERTIES", text(guid(p.name, p.number, key, "def")), owner, "$", "$", [el], pset)
        parts.append(el)

    for k, u in enumerate(g.units):
        if g.triangles is None:
            break
        pts, faces = body(g, k)
        if not faces:
            continue
        cloud = f.add("IFCCARTESIANPOINTLIST3D", [[real(v) for v in q - origin] for q in pts])
        mesh = f.add("IFCTRIANGULATEDFACESET", cloud, "$", ".T.", [[str(i + 1) for i in face] for face in faces], "$")
        element(f"unit/{u.id}", u.name, t("Baugrundschicht"), [(mesh, u.colour)], "Tessellation", [
            (t("Kurzzeichen"), u.code), (t("Bodengruppe"), u.group), (t("Zustand"), t(u.state) if u.state else ""), ("γ [kN/m³]", u.gamma), ("γ' [kN/m³]", u.gamma_sub), ("φ' [°]", u.phi),
            ("c' [kN/m²]", u.c), ("cu [kN/m²]", u.cu), ("Es [MN/m²]", u.es), ("kf [m/s]", f"{u.kf:.1e}" if u.kf else None), ("qc [MN/m²]", u.qc), (t("Quelle"), u.source), (t("bestätigt"), bool(u.confirmed))])
    flat = f.add("IFCAXIS2PLACEMENT2D", f.add("IFCCARTESIANPOINT", ["0.", "0."]), "$")
    circle = f.add("IFCCIRCLEPROFILEDEF", ".AREA.", "$", flat, real(RADIUS))
    for h in g.holes:
        items = []
        for la, top in zip(h.layers, h.tops()):
            at = f.add("IFCAXIS2PLACEMENT3D", f.point(h.x - origin[0], h.y - origin[1], h.z - la.bottom), up, east)
            unit = p.unit(la.unit)
            items.append((f.add("IFCEXTRUDEDAREASOLID", circle, at, up, real(la.bottom - top)), unit.colour if unit else la.soil.colour))
        logs = [(f"{t('Schicht')} {i:02d}", f"{top:.2f}–{la.bottom:.2f} m: {la.text or la.code}") for i, (la, top) in enumerate(zip(h.layers, h.tops()), 1)]
        element(f"hole/{h.id}", h.name, t("Bohrung"), items, "SweptSolid",
                [(t("Rechtswert"), h.x), (t("Hochwert"), h.y), (t("Ansatzhöhe [m NHN]"), h.z), (t("Endteufe [m]"), h.depth), (t("Grundwasser unter GOK [m]"), h.water_level), *logs])
    f.add("IFCRELCONTAINEDINSPATIALSTRUCTURE", text(guid(p.name, p.number, "contains")), owner, "$", "$", parts, site)
    head = ["ISO-10303-21;", "HEADER;", "FILE_DESCRIPTION(('ViewDefinition [ReferenceView_V1.2]'),'2;1');",
            f"FILE_NAME({text((p.name or 'baugrund') + '.ifc')},'{now:%Y-%m-%dT%H:%M:%S}',({text(p.author)}),(''),'Baugrund & Co.','Baugrund & Co.','');", "FILE_SCHEMA(('IFC4'));", "ENDSEC;", "DATA;"]
    return "\n".join([*head, *f.lines, "ENDSEC;", "END-ISO-10303-21;", ""]).encode("ascii")
