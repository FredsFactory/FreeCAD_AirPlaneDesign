"""Lightening holes in the web of a comb (roadmap 0.8.4b, step 8.4b.3).

The web of a comb between two ribs (a *bay*: from the slot of one rib to the slot of the next) is a plate of the thickness ``Width``, seen from the side as a quadrilateral
(along the span, and from the bottom edge to the top edge). A comb with ``HoleShape`` other than ``none`` gets, in each bay, ``HolesPerBay`` holes of that shape (circle, oblong,
rectangle with rounded corners or rectangle), as high as ``HoleHeightFraction`` % of the web where they are; the shape ``profile`` follows the outline of the bay instead: the
quadrilateral pulled in by ``MinMaterial``, its four corners rounded by ``HoleCornerRadius`` (one hole per bay).

**Remaining material:** ``MinMaterial`` (mm) is the least width left between a hole and the edges of the bay (the slots of the ribs, the top and the bottom edge of the web) and
the next hole. A hole that does not keep it is reduced; one that would have to be too small is left out, and it is counted. A hole goes straight through the thickness of the web,
across the chord. ``report(comb)`` says what was made in each bay of the last recompute.
"""

__title__ = "FreeCAD airPlaneStructure - lightening holes of the combs"

import FreeCAD
import Part

from . import lightening

HOLE_SHAPES = ("none",) + lightening.HOLE_SHAPES  # none: a comb without holes (what a comb is until a shape is chosen)
_LAST = {}  # (document, comb, bay) -> what was made in that bay at the last recompute


def addProperties(obj):
    """The properties of the holes of a comb (also added to a comb saved before: it keeps no hole)."""
    if "HoleShape" not in obj.PropertiesList:
        obj.addProperty("App::PropertyEnumeration", "HoleShape", "Lightening", "Shape of the lightening holes of the web, one or more in each bay between two ribs (none = no hole)")
        obj.HoleShape = list(HOLE_SHAPES)
        obj.HoleShape = "none"
    if "HolesPerBay" not in obj.PropertiesList:
        obj.addProperty("App::PropertyInteger", "HolesPerBay", "Lightening", "Number of holes in a bay (the profile shape makes one)").HolesPerBay = 1
    if "HoleHeightFraction" not in obj.PropertiesList:
        obj.addProperty("App::PropertyFloat", "HoleHeightFraction", "Lightening", "Height of a hole, % of the height of the web where it is (not for the profile shape)").HoleHeightFraction = 60.0
    if "HoleCornerRadius" not in obj.PropertiesList:
        obj.addProperty("App::PropertyLength", "HoleCornerRadius", "Lightening", "Radius of the corners of a rounded rectangle or of the profile shape (mm)").HoleCornerRadius = 3.0
    if "MinMaterial" not in obj.PropertiesList:
        obj.addProperty("App::PropertyLength", "MinMaterial", "Lightening", "Least material left around a hole (mm)").MinMaterial = 3.0


def active(obj):
    return getattr(obj, "HoleShape", "none") != "none"


def _bay(a, b):
    """The outline of the web in a bay as ``[(y, z), ...]`` (bottom left, bottom right, top right, top left) from the four corners (global points) of the web at the slot of each rib:
    corners 0 and 1 are at the bottom edge, 2 and 3 at the top edge."""
    def mid(p, q):
        return ((p.y + q.y) / 2.0, (p.z + q.z) / 2.0)

    return [mid(a[0], a[1]), mid(b[0], b[1]), mid(b[2], b[3]), mid(a[2], a[3])]


def _face(points):
    polygon = [FreeCAD.Vector(x, 0.0, z) for x, z in points]
    return Part.Face(Part.makePolygon(polygon + [polygon[0]]))


def holes(obj, a, b):
    """The hole faces of the bay between the web corners ``a`` and ``b`` (four global points each): in the plane XZ with ``x`` the position along the span, the counts
    ``(holes, reduced, left out)`` and the areas ``(of the bay, taken out)``."""
    quad = _bay(a, b)
    outline = _face(quad)
    margin = float(obj.MinMaterial)
    total = lightening.area(outline)
    count = max(1, int(obj.HolesPerBay))
    shape = str(obj.HoleShape)
    radius = float(obj.HoleCornerRadius)
    region = lightening.allowedRegion(outline, margin)
    if region is None:
        return [], (0, 0, 1 if shape == lightening.PROFILE else count), (total, 0.0)
    if shape == lightening.PROFILE:
        hole = lightening.quadHole(quad, margin, radius)
        if hole is None or not lightening.fits(hole, region):
            return [], (0, 0, 1), (total, 0.0)
        return [hole], (1, 0, 0), (total, lightening.area(hole))
    (y0, zb0), (y1, zb1), (_y, zt1), (_y2, zt0) = quad
    length = y1 - y0
    faces, reduced, left_out = [], 0, 0
    cell = length / count
    for i in range(count):
        u = y0 + cell * (i + 0.5)
        t = (u - y0) / length if length else 0.5
        bottom, top = zb0 + (zb1 - zb0) * t, zt0 + (zt1 - zt0) * t
        height = (top - bottom) * float(obj.HoleHeightFraction) / 100.0
        width = max(cell - margin, 0.0)
        if shape == "circle":
            width = height = min(width, height)
        if region is None or width <= 1e-6 or height <= 1e-6:
            left_out += 1
            continue
        fitted = lightening.fitHole(shape, u, (bottom + top) / 2.0, width, height, radius, region)
        if fitted is None:
            left_out += 1
            continue
        hole, scale = fitted
        reduced += 1 if scale < 1.0 - 1e-9 else 0
        faces.append(hole)
        region = lightening.reserve(region, hole, margin)
    return faces, (len(faces), reduced, left_out), (total, sum(lightening.area(f) for f in faces))


def cutter(faces, x_min, x_max):
    """The solid that takes ``faces`` (in the plane XZ, ``x`` along the span) out of a web through its whole thickness: each face turned into the plane YZ and extruded along the
    chord between ``x_min`` and ``x_max`` (global X)."""
    solids = []
    for face in faces:
        flat = face.copy()
        flat.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), 90.0)  # (x, 0, z) -> (0, x, z): the span is Y
        flat.translate(FreeCAD.Vector(x_min, 0, 0))
        solids.append(flat.extrude(FreeCAD.Vector(x_max - x_min, 0, 0)))
    return Part.makeCompound(solids)


def lightened(obj, strip, bay, a, b):
    """The solid(s) of the strip of a web between two slots with its holes (``bay``: its number, for the report), as a list. ``a`` and ``b``: the web corners at the two slots."""
    if not active(obj):
        return [strip]
    faces, (made, reduced, left_out), (total, removed) = holes(obj, a, b)
    _LAST[(obj.Document.Name, obj.Name, bay)] = {"area": total, "removed": removed, "holes": made, "reduced": reduced, "left_out": left_out, "faces": faces, "outline": _face(_bay(a, b))}
    if not faces:
        return [strip]
    box = strip.BoundBox
    result = strip.cut(cutter(faces, box.XMin - 1.0, box.XMax + 1.0))
    solids = [s for s in result.Solids if s.Volume > 1e-9]
    return solids or [strip]


def forget(obj):
    """Drop what the last recompute of ``obj`` reported (before it makes its pieces again)."""
    for key in [k for k in _LAST if k[0] == obj.Document.Name and k[1] == obj.Name]:
        del _LAST[key]


def records(obj):
    """What the last recompute of ``obj`` reported, to be given back by ``restore`` with the shape it goes with."""
    return {key[2]: row for key, row in _LAST.items() if key[0] == obj.Document.Name and key[1] == obj.Name}


def restore(obj, rows):
    forget(obj)
    _LAST.update({(obj.Document.Name, obj.Name, bay): row for bay, row in rows.items()})


def report(obj):
    """What was made in each bay at the last recompute: ``[{bay, area, removed, holes, reduced, left_out, faces, outline, remaining}]`` (``faces`` and ``outline`` in the plane XZ,
    ``x`` along the span)."""
    rows = []
    for (doc_name, name, bay), row in sorted(_LAST.items(), key=lambda kv: kv[0][2]):
        if doc_name == obj.Document.Name and name == obj.Name:
            rows.append(dict(row, bay=bay, remaining=1.0 - row["removed"] / row["area"] if row["area"] > 0 else 1.0))
    return rows


def remainingFraction(obj):
    """The share of the web (seen from the side, between the slots) that is left, or None before the first recompute or without holes."""
    rows = report(obj)
    area = sum(r["area"] for r in rows)
    return None if area <= 0 else 1.0 - sum(r["removed"] for r in rows) / area
