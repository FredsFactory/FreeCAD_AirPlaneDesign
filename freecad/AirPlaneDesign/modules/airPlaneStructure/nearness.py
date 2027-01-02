"""A quick look in the plane before the exact tests of a lightening hole (``lightening.Region.accepts``).

OpenCascade takes milliseconds to measure the distance between a hole and the outline of a rib, and as long to see that the hole is inside it;
a rib asks hundreds of times. With the edges taken as segments, the clear cases are answered in a few microseconds; the close ones, within
``BAND`` of the limit, are left to the exact test: the holes are the same.
"""

__title__ = "FreeCAD airPlaneStructure - quick nearness of planar shapes"

import numpy as np

import FreeCAD

DEFLECTION = 0.002  # mm: how far the segments may be from a curved edge
BAND = 0.01  # mm: nearer the limit than this, the exact test decides


def frame(face):
    """Two unit vectors of the plane of ``face``."""
    normal = face.Faces[0].normalAt(0, 0)
    u = normal.cross(FreeCAD.Vector(0, 0, 1) if abs(normal.z) < 0.9 else FreeCAD.Vector(1, 0, 0))
    u.normalize()
    return u, normal.cross(u)


def segments(edges, axes):
    """``edges`` as an array of segments ``[[x1, y1, x2, y2], ...]`` in the plane ``axes``."""
    u, v = axes
    out = []
    for edge in edges:
        points = [(p.dot(u), p.dot(v)) for p in edge.discretize(Deflection=DEFLECTION)]
        out += [a + b for a, b in zip(points, points[1:])]
    return np.array(out, dtype=float).reshape(-1, 4)


def _toSegments(points, segs):
    """The least distance from any of ``points`` to any of ``segs``."""
    start, along = segs[:, :2], segs[:, 2:] - segs[:, :2]
    offset = points[:, None, :] - start[None, :, :]
    length = np.maximum((along * along).sum(axis=1), 1e-18)
    t = np.clip((offset * along[None, :, :]).sum(axis=2) / length, 0.0, 1.0)
    off = offset - t[:, :, None] * along[None, :, :]
    return float(np.sqrt((off * off).sum(axis=2).min()))


def _cross(a, b):
    """True when a segment of ``a`` crosses one of ``b``."""

    def side(segs, points):
        along = segs[:, 2:] - segs[:, :2]
        offset = points[None, :, :] - segs[:, None, :2]
        return along[:, None, 0] * offset[:, :, 1] - along[:, None, 1] * offset[:, :, 0]

    ab = side(a, b[:, :2]) * side(a, b[:, 2:]) < 0.0  # the ends of b on both sides of a
    ba = side(b, a[:, :2]) * side(b, a[:, 2:]) < 0.0
    return bool(np.any(ab & ba.T))


def gap(a, b):
    """The distance between the two sets of segments (0 when they cross)."""
    if _cross(a, b):
        return 0.0
    return min(_toSegments(a.reshape(-1, 2), b), _toSegments(b.reshape(-1, 2), a))


def inside(point, segs):
    """True when ``point`` is inside the closed loops ``segs`` make (even-odd: a point in a hole of the loops is outside)."""
    # a ray through a vertex, where two segments meet within the noise of the floats, could count it once, twice or not at all:
    # it is drawn a hair off the point, at a height no vertex of a drawing has
    x, y = point[0], point[1] + 3.17e-6
    x1, y1, x2, y2 = segs.T
    across = (y1 > y) != (y2 > y)
    at = x1[across] + (y - y1[across]) / (y2[across] - y1[across]) * (x2[across] - x1[across])
    return bool(np.count_nonzero(at > x) % 2)
