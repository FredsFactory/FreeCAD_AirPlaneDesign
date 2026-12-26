"""Lightening holes of ribs and combs: the geometry (roadmap 0.8.4b, step 8.4b.1).

A lightening hole is a planar face in the plane of a rib, or of the web of a comb, in the frame where the profile is drawn (chord along X, the profile in the XZ plane,
Y = 0). Four shapes: ``circle`` (``width`` is the diameter), ``oblong`` (a slot: a rectangle whose short sides are half circles), ``rounded`` (a rectangle with rounded
corners, ``radius``) and ``rectangle``. ``outline(shape, cx, cz, width, height, radius)`` gives the face.

The **remaining material** is a margin in mm, ``margin``: the least width left between a hole and the outline of the rib, between a hole and an obstacle (the slot of a
spar or of a comb) and between two holes. ``allowedRegion`` is where a hole may lie: inside the outline, at least the margin from it, from the obstacles and from the holes already
there (a distance test, not an offset of the outline). ``fitHole`` keeps a hole whole when it fits, shrinks it about its centre when it does not, and refuses it (None) when it would have to
become smaller than ``MIN_SCALE`` of what was asked. ``remainingFraction`` is the share of the area that is left.

Everything here is geometry: no document, no interface.
"""

__title__ = "FreeCAD airPlaneStructure - lightening holes"

import math

import FreeCAD
import Part

SHAPES = ("circle", "oblong", "rounded", "rectangle")
MIN_SCALE = 0.35  # a hole that has to be smaller than this part of what was asked is refused: it would no longer lighten anything
EPSILON = 1e-6  # relative tolerance on areas


def effectiveSize(shape, width, height=None, radius=0.0):
    """``(width, height, radius)`` as drawn: a circle is square with the radius of a half side, an oblong has half circles at the short sides, a rounded rectangle
    has a radius that cannot exceed half of its short side."""
    if shape not in SHAPES:
        raise ValueError("unknown shape %r (one of %s)" % (shape, ", ".join(SHAPES)))
    width = float(width)
    height = width if height is None else float(height)
    if shape == "circle":
        height = width
    if width <= 0 or height <= 0:
        raise ValueError("a hole needs a positive size")
    half_short = min(width, height) / 2.0
    if shape in ("circle", "oblong"):
        radius = half_short
    elif shape == "rectangle":
        radius = 0.0
    else:
        radius = max(0.0, min(float(radius), half_short))
    return width, height, radius


def _point(x, z):
    return FreeCAD.Vector(x, 0.0, z)


def outline(shape, cx, cz, width, height=None, radius=0.0):
    """The face of a hole centred at (``cx``, ``cz``)."""
    width, height, radius = effectiveSize(shape, width, height, radius)
    if shape == "circle":
        return Part.Face(Part.Wire(Part.makeCircle(radius, _point(cx, cz), FreeCAD.Vector(0, 1, 0))))
    hw, hh, r = width / 2.0, height / 2.0, radius
    if r <= 1e-9:
        pts = [_point(cx - hw, cz - hh), _point(cx + hw, cz - hh), _point(cx + hw, cz + hh), _point(cx - hw, cz + hh)]
        return Part.Face(Part.makePolygon(pts + [pts[0]]))
    k = r * (1.0 - math.sqrt(0.5))  # the middle of a quarter of a circle, measured from the corner of the square that holds it
    x0, x1, z0, z1 = cx - hw, cx + hw, cz - hh, cz + hh
    edges = []

    def line(a, b):
        if a.distanceToPoint(b) > 1e-9:  # an oblong has no straight part on its short sides
            edges.append(Part.LineSegment(a, b).toShape())

    def arc(a, mid, b):
        edges.append(Part.Arc(a, mid, b).toShape())

    line(_point(x0 + r, z0), _point(x1 - r, z0))
    arc(_point(x1 - r, z0), _point(x1 - k, z0 + k), _point(x1, z0 + r))
    line(_point(x1, z0 + r), _point(x1, z1 - r))
    arc(_point(x1, z1 - r), _point(x1 - k, z1 - k), _point(x1 - r, z1))
    line(_point(x1 - r, z1), _point(x0 + r, z1))
    arc(_point(x0 + r, z1), _point(x0 + k, z1 - k), _point(x0, z1 - r))
    line(_point(x0, z1 - r), _point(x0, z0 + r))
    arc(_point(x0, z0 + r), _point(x0 + k, z0 + k), _point(x0 + r, z0))
    return Part.Face(Part.Wire(Part.sortEdges(edges)[0]))


def area(face):
    return abs(face.Area) if face is not None else 0.0


class Region:
    """Where a hole may lie so that the remaining material is at least ``margin`` everywhere: inside ``face`` (the profile of the rib, cut by the slots of the spars and the
    combs: their edges are part of its wires) and not nearer than ``margin`` to any wire of it, nor to the ``keep`` faces (the holes already there, obstacles).

    It is a test (``accepts``) and not an offset of the outline: the 2D offset of OpenCascade is not safe on the spline outline of a real profile (it can end the process)."""

    def __init__(self, face, margin, keep=()):
        self.face, self.margin, self.keep = face, float(margin), list(keep)
        self.wires = [wire for part in face.Faces for wire in part.Wires]

    def accepts(self, hole):
        """True when ``hole`` is inside the face and keeps the margin to every wire and to every kept face."""
        if area(hole.cut(self.face)) > EPSILON * area(hole) + 1e-9:
            return False
        if self.margin <= 0.0:
            return not any(hole.common(other).Area > 0.0 for other in self.keep)
        limit = self.margin - 1e-6
        return all(hole.distToShape(wire)[0] >= limit for wire in self.wires) and all(hole.distToShape(other)[0] >= limit for other in self.keep)


def allowedRegion(rib_face, margin, obstacles=(), holes=()):
    """The ``Region`` where a hole keeps ``margin`` mm of material to the outline of ``rib_face``, to the ``obstacles`` and to the ``holes`` (faces). ``None`` when the face is
    too small for any hole to keep it (the margin on both sides is more than the smaller size of every part of the face)."""
    margin = float(margin)
    if margin < 0:
        raise ValueError("the margin cannot be negative")
    if margin > 0 and all(2.0 * margin >= min(part.BoundBox.XLength, part.BoundBox.ZLength) for part in rib_face.Faces):
        return None
    return Region(rib_face, margin, list(obstacles) + list(holes))


def reserve(region, hole, margin=None):
    """``region`` once ``hole`` is placed: the next holes keep the margin to it too."""
    return Region(region.face, region.margin, region.keep + [hole])


def fits(face, region):
    """True when the hole ``face`` is allowed by ``region``."""
    return region is not None and region.accepts(face)


def fitHole(shape, cx, cz, width, height, radius, region):
    """The hole asked for, kept whole when it fits in ``region``, shrunk about its centre when it does not.

    Returns ``(face, scale)`` where ``scale`` is 1.0 for a hole kept whole and less for a reduced one, or ``None`` when the hole would have to be smaller than ``MIN_SCALE``
    of what was asked (or its centre is outside the allowed region)."""
    def at(scale):
        return outline(shape, cx, cz, width * scale, height * scale, radius * scale)

    whole = at(1.0)
    if fits(whole, region):
        return whole, 1.0
    if not fits(at(MIN_SCALE), region):
        return None
    lo, hi = MIN_SCALE, 1.0  # lo fits, hi does not
    for _ in range(18):
        mid = (lo + hi) / 2.0
        if fits(at(mid), region):
            lo = mid
        else:
            hi = mid
    return at(lo), lo


def remainingFraction(rib_face, holes):
    """The share of the area of ``rib_face`` that is left once the ``holes`` are taken out (1.0 without holes). Holes that overlap are counted once."""
    total = area(rib_face)
    if total <= 0.0:
        raise ValueError("the rib has no area")
    left = rib_face
    for hole in holes:
        left = left.cut(hole)
    return max(0.0, min(1.0, area(left) / total))


def marginBetween(face, others):
    """The least distance in mm between ``face`` and each of ``others`` (faces), or None without any: what the margin check measures, for the tests and the report."""
    best = None
    for other in others:
        distance = face.distToShape(other)[0]
        best = distance if best is None else min(best, distance)
    return best
