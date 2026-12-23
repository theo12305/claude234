"""Read borehole positions from GIS files.

Supported: an ESRI shapefile with point (or multipoint) features, uploaded either as
a .zip or as the separate .shp/.shx/.dbf(/.prj) files. Coordinates in degrees
(a geographic .prj, e.g. WGS 84) are converted to metres around the field's centre;
projected coordinates in metres or feet are used as they are.
"""
from __future__ import annotations

import io
import math
import zipfile
from dataclasses import dataclass, field

import numpy as np
import shapefile  # pyshp

from ghe_web.i18n import t

EARTH_RADIUS = 6_371_000.0  # m
FOOT = 0.3048
POINT_TYPES = {shapefile.POINT, shapefile.POINTZ, shapefile.POINTM,
               shapefile.MULTIPOINT, shapefile.MULTIPOINTZ, shapefile.MULTIPOINTM}


class GeometryError(ValueError):
    """A problem with the uploaded file, worded for the user."""


@dataclass
class ReadResult:
    points: list[tuple[float, float]]  # metres, shifted so the lower left borehole area starts at (0, 0)
    notes: list[str] = field(default_factory=list)
    lengths: list[float] = field(default_factory=list)  # per borehole from an attribute, or empty


# attribute names that hold the borehole length (compared in lower case, without spaces, - and _)
LENGTH_FIELDS = ("length", "len", "h", "laenge", "länge", "sondenlaenge", "sondenlänge", "bohrtiefe", "tiefe",
                 "depth", "endteufe", "teufe", "boreholelength", "lengthm", "laengem", "tiefem")


def _length_field(reader) -> str | None:
    for f in reader.fields[1:]:
        name, kind = f[0], f[1]
        if kind in ("N", "F") and name.lower().replace(" ", "").replace("_", "").replace("-", "") in LENGTH_FIELDS:
            return name
    return None


def read_shapefile(files: dict[str, bytes]) -> ReadResult:
    """``files`` maps file names to their content: either one .zip or the shapefile parts."""
    parts = _collect_parts(files)
    for ext in ("shp", "shx", "dbf"):
        if ext not in parts:
            raise GeometryError(t("The .{ext} file is missing. A shapefile needs at least .shp, .shx and .dbf.",
                                  ext=ext))

    try:
        reader = shapefile.Reader(shp=io.BytesIO(parts["shp"]), shx=io.BytesIO(parts["shx"]),
                                  dbf=io.BytesIO(parts["dbf"]))
        shapes = reader.shapes()
    except Exception as exc:
        raise GeometryError(t("Could not read the shapefile: {error}", error=exc)) from exc

    if reader.shapeType not in POINT_TYPES:
        raise GeometryError(t("The shapefile contains {kind} features. Each borehole must be a point.",
                              kind=reader.shapeTypeName.lower()))
    raw = [tuple(p[:2]) for s in shapes for p in s.points]
    length_field = _length_field(reader)
    lengths = []
    if length_field and all(len(s.points) == 1 for s in shapes):  # one value per point
        try:
            lengths = [float(r[length_field]) for r in reader.records()]
        except (TypeError, ValueError):
            lengths = []
        if not lengths or any(not h > 0 for h in lengths):
            lengths = []
    if not raw:
        raise GeometryError(t("The shapefile contains no points."))

    notes = []
    prj = parts.get("prj", b"").decode(errors="ignore").strip().upper()
    if not prj:
        notes.append(t("No .prj file found, so the coordinates are assumed to be in metres."))
        points = raw
    elif prj.startswith("GEOGCS") or prj.startswith("GEOGCRS"):
        points = _degrees_to_metres(raw)
        notes.append(t("The coordinates were in degrees and have been converted to metres."))
    elif "FOOT" in prj or "FEET" in prj:
        points = [(x * FOOT, y * FOOT) for x, y in raw]
        notes.append(t("The coordinates were in feet and have been converted to metres."))
    else:
        points = raw

    x0 = min(x for x, _ in points)
    y0 = min(y for _, y in points)
    if lengths:
        notes.append(t("Borehole lengths read from the attribute \"{field}\" ({lo:.0f} to {hi:.0f} m). They are used "
                       "when a given length is checked (Calculation).", field=length_field, lo=min(lengths),
                       hi=max(lengths)))
    return ReadResult([(round(x - x0, 3), round(y - y0, 3)) for x, y in points], notes, lengths)


def _collect_parts(files: dict[str, bytes]) -> dict[str, bytes]:
    parts: dict[str, bytes] = {}
    for name, content in files.items():
        if name.lower().endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(content)) as zf:
                    shp_names = [n for n in zf.namelist() if n.lower().endswith(".shp")
                                 and not n.startswith("__MACOSX")]
                    if len(shp_names) != 1:
                        raise GeometryError(t("The zip file must contain exactly one .shp file, found {n}.",
                                              n=len(shp_names)))
                    stem = shp_names[0][:-4]
                    for n in zf.namelist():
                        if n[:-4] == stem:
                            parts[n[-3:].lower()] = zf.read(n)
            except zipfile.BadZipFile as exc:
                raise GeometryError(t("The zip file could not be opened.")) from exc
        else:
            parts[name.rsplit(".", 1)[-1].lower()] = content
    return parts


def _degrees_to_metres(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Local equirectangular projection; accurate to well under 0.1 % over a few kilometres."""
    lat0 = math.radians(sum(lat for _, lat in points) / len(points))
    return [(EARTH_RADIUS * math.radians(lon) * math.cos(lat0), EARTH_RADIUS * math.radians(lat))
            for lon, lat in points]


def spread_order(points) -> list[int]:
    """The positions in the order of farthest-point sampling: the first k of the order are k positions spread over
    the whole field as far as possible (starting at the position farthest from the centre). Each k includes the
    positions of k - 1, so a growing field only adds boreholes."""
    pts = np.asarray(points, dtype=float).reshape(-1, 2)
    if not len(pts):
        return []
    order = [int(np.argmax(((pts - pts.mean(axis=0)) ** 2).sum(axis=1)))]
    dist = ((pts - pts[order[0]]) ** 2).sum(axis=1)
    dist[order[0]] = -1.0
    while len(order) < len(pts):
        k = int(np.argmax(dist))
        order.append(k)
        dist = np.minimum(dist, ((pts - pts[k]) ** 2).sum(axis=1))
        dist[order] = -1.0
    return order


def closest_pair(points: list[tuple[float, float]]) -> tuple[float, int, int] | None:
    """Smallest distance between two boreholes and their (1-based) numbers."""
    best = None
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            d = math.dist(points[i], points[j])
            if best is None or d < best[0]:
                best = (d, i + 1, j + 1)
    return best
