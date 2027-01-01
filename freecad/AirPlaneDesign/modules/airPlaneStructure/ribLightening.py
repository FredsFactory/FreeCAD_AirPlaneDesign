"""A pattern of lightening holes in the ribs of a wing (roadmap 0.8.4b, step 8.4b.2).

``WingLightening`` is a structure element like a spar or a comb: it covers a range of the span (``YStart`` to ``YEnd``, mm) and is listed in the ``Cutouts`` of the ribs in
that range. In each rib it makes ``Count`` holes side by side between two positions of the chord (``ChordFrom`` and ``ChordTo``, % of the chord: typically from the main
spar to the rear spar), each of the shape ``HoleShape`` and as high as ``HeightFraction`` % of the thickness of the rib where it is. The shape ``profile`` follows the outer
profile of the rib instead: each hole is a strip of the profile pulled in by ``MinMaterial``, so the material left all round is even, its four corners rounded by ``CornerRadius``
(``HeightFraction`` does not apply to it).

A hole keeps ``MinMaterial`` to everything else that goes through the rib: the other elements that cut it (the spars, the combs, the cut-outs, the other lightenings) and the
wing key, which a rib with a thickness gets as a solid cutter and not in its profile (the rib hands the sections of the other elements as ``obstacles``).

**Reuse:** the holes of a rib are kept with everything they were made from (the settings, the profile of the rib as the elements before left it, the other elements that go
through it). A recompute makes them again only when one of these changes: a change of an element redoes it and the lightenings that come after it, not those before.

**Remaining material:** ``MinMaterial`` (mm) is the least width left between a hole and the outline of the rib, the slots of the spars and the combs (the rib is cut by them
first, so their edges are part of its outline) and the next hole. A hole that does not keep it is reduced about its centre; one that would have to be too small is left out,
and it is counted. The rib asks the element for its holes with ``ribSectionIn(obj, rib, face)``; ``report(obj)`` says what was made in each rib.
"""

__title__ = "FreeCAD airPlaneStructure - lightening pattern of the ribs"

import FreeCAD
import Part

from . import lightening
from .view import attachView

_LAST = {}  # (document, element, rib) -> what was made in that rib at the last recompute, and from what (not saved: it is recomputed with the rib)


def _thickness(face, x):
    """``(centre, height)`` of the profile across the chord at ``x``: the longest stretch of material on that vertical line (a slot can cut the line in several), or None."""
    line = Part.makeLine(FreeCAD.Vector(x, 0, -1.0e5), FreeCAD.Vector(x, 0, 1.0e5))
    try:
        common = face.common(line)
    except Exception:  # noqa: BLE001 - a line that only touches the outline
        return None
    best = max(common.Edges, key=lambda e: e.Length, default=None)
    if best is None or best.Length <= 1e-6:
        return None
    return (best.BoundBox.ZMin + best.BoundBox.ZMax) / 2.0, best.Length


def _madeFrom(obj, rib, face, obstacles):
    """Everything the holes of ``rib`` depend on (see ``WingLightening.holes``), as a value that compares equal only when nothing of it has changed."""
    settings = (int(obj.Count), float(obj.ChordFrom), float(obj.ChordTo), float(obj.MinMaterial), str(obj.HoleShape), float(obj.HeightFraction), float(obj.CornerRadius))
    profile = tuple((v.x, v.z) for v in rib.Coordinates)
    return settings, float(rib.Chord), profile, face.exportBrepToString(), tuple(other.exportBrepToString() for other in obstacles)


class WingLightening:
    """Proxy of the ``WingLightening`` object."""

    def __init__(self, obj, y_start=0.0, y_end=100.0, chord_from=0.0, chord_to=65.0, count=3, shape="profile", height_fraction=60.0, corner_radius=3.0, min_material=3.0):
        obj.Proxy = self
        obj.addProperty("App::PropertyLength", "YStart", "Lightening", "Where the holes start along the span (mm)").YStart = y_start
        obj.addProperty("App::PropertyLength", "YEnd", "Lightening", "Where the holes end along the span (mm)").YEnd = y_end
        obj.addProperty("App::PropertyFloat", "ChordFrom", "Lightening", "First hole starts here, % of the chord").ChordFrom = chord_from
        obj.addProperty("App::PropertyFloat", "ChordTo", "Lightening", "Last hole ends here, % of the chord").ChordTo = chord_to
        obj.addProperty("App::PropertyInteger", "Count", "Lightening", "Number of holes in a rib").Count = count
        obj.addProperty("App::PropertyEnumeration", "HoleShape", "Lightening", "Shape of the holes")
        obj.HoleShape = list(lightening.HOLE_SHAPES)
        obj.HoleShape = shape if shape in lightening.HOLE_SHAPES else "profile"
        obj.addProperty("App::PropertyFloat", "HeightFraction", "Lightening", "Height of a hole, % of the thickness of the rib at its place").HeightFraction = height_fraction
        obj.addProperty("App::PropertyLength", "CornerRadius", "Lightening", "Radius of the corners of a rounded rectangle (mm)").CornerRadius = corner_radius
        obj.addProperty("App::PropertyLength", "MinMaterial", "Lightening", "Least material left around a hole (mm)").MinMaterial = min_material

    def execute(self, obj):
        pass  # no shape of its own: it only cuts the ribs

    def covers(self, obj, y, tolerance=1e-6):
        return float(obj.YStart) - tolerance <= y <= float(obj.YEnd) + tolerance

    # ------------------------------------------------------------------ the holes of a rib
    def holes(self, obj, rib, face, obstacles=()):
        """The hole faces for ``rib`` whose profile (cut by the other elements) is ``face``, and the counts ``(holes, reduced, left out)``. ``obstacles``: faces of what else
        goes through the rib (to keep the margin to them, even where the profile was not cut by them)."""
        chord = float(rib.Chord)
        count = max(0, int(obj.Count))
        first, last = float(obj.ChordFrom), float(obj.ChordTo)
        margin = float(obj.MinMaterial)
        if count == 0 or last <= first or chord <= 0.0:
            return [], (0, 0, count)
        region = lightening.allowedRegion(face, margin, obstacles)
        profile = self._profile(rib) if obj.HoleShape == lightening.PROFILE else None  # the outer profile of the rib, in mm
        pitch = (last - first) / 100.0 * chord / count  # the room of one hole along the chord
        faces, reduced, left_out = [], 0, 0
        for i in range(count):
            cx = (first + (last - first) * (i + 0.5) / count) / 100.0 * chord
            across = _thickness(face, cx)
            if region is None or across is None:
                left_out += 1
                continue
            centre, height = across
            if profile is not None:
                fitted = lightening.fitMade(lambda scale, cx=cx: lightening.profileHole(profile, margin, cx - max(pitch - margin, 0.0) * scale / 2.0, cx + max(pitch - margin, 0.0) * scale / 2.0, radius=float(obj.CornerRadius)), region)
                if fitted is None:
                    left_out += 1
                    continue
                hole, scale = fitted
                if scale < 1.0 - 1e-9:
                    reduced += 1
                faces.append(hole)
                region = lightening.reserve(region, hole, margin)
                if region is None:
                    left_out += count - i - 1
                    break
                continue
            asked_height = height * float(obj.HeightFraction) / 100.0
            width = max(pitch - margin, 0.0)  # the web between two holes is the margin
            if width <= 1e-6 or asked_height <= 1e-6:
                left_out += 1
                continue
            if obj.HoleShape == "circle":
                width = asked_height = min(width, asked_height)
            fitted = lightening.fitHole(str(obj.HoleShape), cx, centre, width, asked_height, float(obj.CornerRadius), region)
            if fitted is None:
                left_out += 1
                continue
            hole, scale = fitted
            if scale < 1.0 - 1e-9:
                reduced += 1
            faces.append(hole)
            region = lightening.reserve(region, hole, margin)
            if region is None:
                left_out += count - i - 1
                break
        return faces, (len(faces), reduced, left_out)

    @staticmethod
    def _profile(rib):
        """The outer profile of ``rib`` as ``[(x, z), ...]`` in mm (its frame), or None when it has no coordinates yet."""
        chord = float(rib.Chord)
        points = [(v.x * chord, v.z * chord) for v in list(rib.Coordinates)]
        return points if len(points) >= 6 else None

    def ribSectionIn(self, obj, rib, face, obstacles=()):
        """What the rib subtracts from its profile ``face`` (already cut by the spars, the combs and the cut-outs); ``obstacles``: the sections of the other elements."""
        slot = (obj.Document.Name, obj.Name, rib.Name)
        source = _madeFrom(obj, rib, face, obstacles)
        last = _LAST.get(slot)
        if last is not None and last["source"] == source:
            last["rib"] = rib.Label
            return list(last["faces"])
        holes, (made, reduced, left_out) = self.holes(obj, rib, face, obstacles)
        removed = sum(lightening.area(hole) for hole in holes)
        _LAST[slot] = {"rib": rib.Label, "area": lightening.area(face), "removed": removed, "holes": made, "reduced": reduced, "left_out": left_out, "faces": holes, "source": source}
        return list(holes)

    def ribSection(self, obj, rib):
        """The holes of the rib as they were made at the last recompute, or on the bare profile before the first one (for the places that draw a section without cutting:
        the handles and the editor)."""
        last = _LAST.get((obj.Document.Name, obj.Name, rib.Name))
        if last is not None:
            return list(last["faces"])
        from freecad.AirPlaneDesign.modules.airPlaneRib.ribObject import blendedCoordinates, profileFace

        face, _coordinates = profileFace(rib, blendedCoordinates(rib))
        return self.holes(obj, rib, face)[0]

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def report(obj):
    """What the element made in each rib at the last recompute: ``[{rib, area, removed, holes, reduced, left_out, remaining}]`` (``remaining``: share of the area left, 0 to 1)."""
    rows = []
    for (doc_name, element, rib_name), row in sorted(_LAST.items(), key=lambda kv: kv[1]["rib"]):
        if doc_name == obj.Document.Name and element == obj.Name and obj.Document.getObject(rib_name) is not None:
            rows.append(dict({k: v for k, v in row.items() if k != "source"}, remaining=1.0 - row["removed"] / row["area"] if row["area"] > 0 else 1.0))
    return rows


def remainingFraction(obj):
    """The share of the material left over all the ribs the element lightens (area after / area before), or None before the first recompute."""
    rows = report(obj)
    area = sum(r["area"] for r in rows)
    return None if area <= 0 else 1.0 - sum(r["removed"] for r in rows) / area


def makeLightening(wing, y_start=None, y_end=None, chord_from=0.0, chord_to=65.0, count=3, shape="profile", height_fraction=60.0, corner_radius=3.0, min_material=3.0, name="WingLightening"):
    """Create a ``WingLightening`` for ``wing`` (the whole span by default) and make it cut the ribs in its range."""
    from freecad.AirPlaneDesign.modules.airPlaneRib.ribProfile import requireRoot

    from .spar import ribsOfWing

    requireRoot(wing)
    doc = wing.Document
    ribs = ribsOfWing(wing)
    ys = [r.Placement.Base.y for r in ribs]
    y_start = min(ys) if y_start is None else y_start
    y_end = max(ys) if y_end is None else y_end
    obj = doc.addObject("Part::FeaturePython", name)
    attachView(obj)
    WingLightening(obj, y_start, y_end, chord_from, chord_to, count, shape, height_fraction, corner_radius, min_material)
    for rib in ribs:
        if obj.Proxy.covers(obj, rib.Placement.Base.y):
            rib.Cutouts = list(rib.Cutouts) + [obj]
    return obj
