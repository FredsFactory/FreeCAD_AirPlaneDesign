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

import copy
import math

import FreeCAD
import Part

from . import nearness

SHAPES = ("circle", "oblong", "rounded", "rectangle")
PROFILE = "profile"  # a hole that follows the outer profile of the rib (a lightening pattern only: it needs the outline of the rib)
HOLE_SHAPES = SHAPES + (PROFILE,)
MIN_SCALE = 0.35  # a hole that has to be smaller than this part of what was asked is refused: it would no longer lighten anything
EPSILON = 1e-6  # relative tolerance on areas
DEFLECTION = 0.01  # mm: how far the polyline that stands for a curved outline may be from it, in the distance test
BISECTIONS = 7  # halvings to find the size of a reduced hole: (1 - MIN_SCALE) / 2**7 is half a percent of what was asked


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


def _distanceOutline(wire):
    """``(shape, slack)``: what the distance to ``wire`` is measured on, and how much more than the margin it must be. The distance to a spline is very slow in
    OpenCascade (a tenth of a second for the outline of a rib), so each curved edge is replaced by a polyline within ``DEFLECTION`` of it, and ``DEFLECTION`` is added
    to the margin. Straight edges are kept as they are (edge by edge, so that no corner is cut)."""
    edges, slack = [], 0.0
    for edge in wire.Edges:
        if edge.Curve.TypeId == "Part::GeomLine":
            edges.append(edge)
        else:
            edges.extend(Part.makePolygon(edge.discretize(Deflection=DEFLECTION)).Edges)
            slack = DEFLECTION
    return Part.makeCompound(edges), slack


class Region:
    """Where a hole may lie so that the remaining material is at least ``margin`` everywhere: inside ``face`` (the profile of the rib, cut by the slots of the spars and the
    combs: their edges are part of its wires) and not nearer than ``margin`` to any wire of it, nor to the ``keep`` faces (the holes already there, obstacles).

    It is a test (``accepts``) and not an offset of the outline: the 2D offset of OpenCascade is not safe on the spline outline of a real profile (it can end the process)."""

    def __init__(self, face, margin, keep=()):
        self.face, self.margin, self.keep = face, float(margin), list(keep)
        self.outlines = [_distanceOutline(wire) for part in face.Faces for wire in part.Wires]
        # the same as segments, for the quick look (see nearness)
        self.axes = nearness.frame(face)
        self.loops = [nearness.segments(wire.Edges, self.axes) for part in face.Faces for wire in part.Wires]
        self.near = [(nearness.segments(outline.Edges, self.axes), slack) for outline, slack in self.outlines]
        self.kept = [nearness.segments(other.Edges, self.axes) for other in self.keep]

    def quick(self, hole):
        """True or False when the hole is clearly allowed or not, None when the exact test must tell."""
        limit = self.margin - 1e-6
        edges = nearness.segments(hole.Edges, self.axes)
        clear = True
        for segs, slack in self.near + [(segs, 0.0) for segs in self.kept]:
            distance = nearness.gap(edges, segs)
            if distance < limit + slack - nearness.BAND:
                return False
            clear = clear and distance >= limit + slack + nearness.BAND
        if not clear:
            return None
        start = edges[0, :2]
        if not nearness.inside(start, nearness.np.vstack(self.loops)) or any(nearness.inside(loop[0, :2], edges) for loop in self.loops):
            return False  # outside the profile, or around one of its cuts
        return not any(nearness.inside(start, segs) or nearness.inside(segs[0, :2], edges) for segs in self.kept)

    def accepts(self, hole):
        """True when ``hole`` is inside the face and keeps the margin to every wire and to every kept face."""
        if self.margin > 0.0:
            answer = self.quick(hole)
            if answer is not None:
                return answer
        if area(hole.cut(self.face)) > EPSILON * area(hole) + 1e-9:
            return False
        if self.margin <= 0.0:
            return not any(hole.common(other).Area > 0.0 for other in self.keep)
        limit = self.margin - 1e-6
        return all(hole.distToShape(outline)[0] >= limit + slack for outline, slack in self.outlines) and all(hole.distToShape(other)[0] >= limit for other in self.keep)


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
    reserved = copy.copy(region)  # the outlines of the face are made once
    reserved.keep = region.keep + [hole]
    reserved.kept = region.kept + [nearness.segments(hole.Edges, region.axes)]
    return reserved


def fits(face, region):
    """True when the hole ``face`` is allowed by ``region``."""
    return region is not None and region.accepts(face)


def fitMade(make, region):
    """The hole ``make(scale)`` (a face, or None when it cannot be drawn at that scale), kept whole when it fits in ``region``, shrunk when it does not.

    Returns ``(face, scale)`` where ``scale`` is 1.0 for a hole kept whole and less for a reduced one, or ``None`` when the hole would have to be smaller than ``MIN_SCALE``
    of what was asked."""
    def ok(scale):
        face = make(scale)
        return face if face is not None and fits(face, region) else None

    whole = ok(1.0)
    if whole is not None:
        return whole, 1.0
    if ok(MIN_SCALE) is None:
        return None
    lo, hi = MIN_SCALE, 1.0  # lo fits, hi does not
    for _ in range(BISECTIONS):
        mid = (lo + hi) / 2.0
        if ok(mid) is not None:
            lo = mid
        else:
            hi = mid
    return ok(lo), lo


def fitHole(shape, cx, cz, width, height, radius, region):
    """The hole asked for, kept whole when it fits in ``region``, shrunk about its centre when it does not (see ``fitMade``)."""
    return fitMade(lambda scale: outline(shape, cx, cz, width * scale, height * scale, radius * scale), region)


# ---- a hole that follows the outer profile
def _surfaces(points):
    """The upper and the lower surface of a closed profile given as ``[(x, z), ...]``: two lists from the leading edge to the trailing edge, ``x`` increasing."""
    pts = list(points)
    if len(pts) > 2 and abs(pts[0][0] - pts[-1][0]) < 1e-9 and abs(pts[0][1] - pts[-1][1]) < 1e-9:
        pts = pts[:-1]
    n = len(pts)
    le = min(range(n), key=lambda i: pts[i][0])
    te = max(range(n), key=lambda i: pts[i][0])
    first = [pts[(le + k) % n] for k in range((te - le) % n + 1)]  # leading edge -> trailing edge going forward
    second = [pts[(le - k) % n] for k in range((le - te) % n + 1)]  # leading edge -> trailing edge going backward
    mid = (pts[le][0] + pts[te][0]) / 2.0

    def height(chain):
        best = min(chain, key=lambda p: abs(p[0] - mid))
        return best[1]

    upper, lower = (first, second) if height(first) >= height(second) else (second, first)

    def increasing(chain):
        out = [chain[0]]
        for p in chain[1:]:
            if p[0] > out[-1][0] + 1e-9:
                out.append(p)
        return out

    return increasing(upper), increasing(lower)


def _inset(chain, distance, down):
    """``chain`` moved by ``distance`` along its normal, towards the inside of the profile (``down``: for the upper surface)."""
    moved = []
    for k, (x, z) in enumerate(chain):
        a, b = chain[max(k - 1, 0)], chain[min(k + 1, len(chain) - 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / length, tx / length  # the normal on the left of the direction of travel (up for a surface drawn from the front to the back)
        if down:
            nx, nz = -nx, -nz
        moved.append((x + nx * distance, z + nz * distance))
    out = [moved[0]]
    for p in moved[1:]:  # the nose folds back on itself: keep what goes on
        if p[0] > out[-1][0] + 1e-9:
            out.append(p)
    return out


def _at(chain, x):
    """The height of the polyline ``chain`` (``x`` increasing) at ``x``, or None outside it."""
    if x < chain[0][0] - 1e-9 or x > chain[-1][0] + 1e-9:
        return None
    lo, hi = 0, len(chain) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if chain[mid][0] <= x:
            lo = mid
        else:
            hi = mid
    (x0, z0), (x1, z1) = chain[lo], chain[hi]
    return z0 if x1 == x0 else z0 + (z1 - z0) * (x - x0) / (x1 - x0)


def _roundCorners(polygon, corners, radius, samples=8):
    """``polygon`` (``[(x, z), ...]``, closed, not repeated) with the vertices ``corners`` (indexes) rounded: each is replaced by a curve that leaves the polygon at ``radius`` mm
    (along the perimeter) before the corner and meets it again ``radius`` mm after. The curve is the quadratic Bezier of the two points and the corner, close to a circle of
    that radius for a right angle. The distance is cut down so that two corners never share an edge (45 % of the shortest stretch between corners)."""
    n = len(polygon)
    cum = [0.0]
    for i in range(n):
        cum.append(cum[-1] + math.dist(polygon[i], polygon[(i + 1) % n]))
    perimeter = cum[-1]
    order = sorted(corners)
    stretch = min(((cum[order[(k + 1) % len(order)]] - cum[c]) % perimeter) or perimeter for k, c in enumerate(order))
    reach = min(float(radius), 0.45 * stretch)
    if reach <= 1e-6:
        return polygon

    def at(position):
        position %= perimeter
        lo, hi = 0, n
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if cum[mid] <= position:
                lo = mid
            else:
                hi = mid
        a, b = polygon[lo], polygon[(lo + 1) % n]
        span = cum[lo + 1] - cum[lo]
        u = 0.0 if span == 0 else (position - cum[lo]) / span
        return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)

    out = []
    for k, c in enumerate(order):
        start, corner, end = at(cum[c] - reach), polygon[c], at(cum[c] + reach)
        for j in range(samples + 1):
            u = j / samples
            out.append(((1 - u) ** 2 * start[0] + 2 * u * (1 - u) * corner[0] + u * u * end[0], (1 - u) ** 2 * start[1] + 2 * u * (1 - u) * corner[1] + u * u * end[1]))
        following = order[k + 1] if k + 1 < len(order) else None
        low = cum[c] + reach
        high = (cum[following] - reach) if following is not None else (cum[order[0]] + perimeter - reach)
        first = c + 1
        last = following if following is not None else n + order[0]
        for i in range(first, last):
            position = cum[i] if i < n else cum[i - n] + perimeter
            if low + 1e-9 < position < high - 1e-9:
                out.append(polygon[i % n])
    return out


def insetConvex(points, distance):
    """The convex polygon ``points`` (``[(x, z), ...]``, in order) pulled in by ``distance`` mm on every side: each side moves along its normal and the neighbouring sides
    are intersected again. ``None`` when nothing is left (the polygon is narrower than twice the distance)."""
    n = len(points)
    area2 = sum(points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1] for i in range(n))
    if abs(area2) < 1e-9:
        return None
    sign = 1.0 if area2 > 0 else -1.0  # counter-clockwise: the inside is on the left of each side
    lines = []
    for i in range(n):
        (x0, z0), (x1, z1) = points[i], points[(i + 1) % n]
        dx, dz = x1 - x0, z1 - z0
        length = math.hypot(dx, dz)
        if length < 1e-9:
            return None
        nx, nz = -dz / length * sign, dx / length * sign  # towards the inside
        lines.append(((x0 + nx * distance, z0 + nz * distance), (dx / length, dz / length)))
    moved = []
    for i in range(n):
        (px, pz), (ux, uz) = lines[i - 1]
        (qx, qz), (vx, vz) = lines[i]
        det = ux * (-vz) - uz * (-vx)
        if abs(det) < 1e-9:
            return None  # two parallel sides meet: not a corner
        t = ((qx - px) * (-vz) - (qz - pz) * (-vx)) / det
        moved.append((px + ux * t, pz + uz * t))
    for i in range(n):  # a side that now runs backwards: the sides next to it have crossed (a web that is wide enough at one end only)
        (x0, z0), (x1, z1), (ux, uz) = moved[i], moved[(i + 1) % n], lines[i][1]
        if (x1 - x0) * ux + (z1 - z0) * uz <= 1e-9:
            return None
    inner = sum(moved[i][0] * moved[(i + 1) % n][1] - moved[(i + 1) % n][0] * moved[i][1] for i in range(n))
    if inner * sign <= 1e-9 or abs(inner) >= abs(area2):
        return None  # it turned inside out: nothing is left
    return moved


def quadHole(points, margin, radius=0.0):
    """The hole that follows the outline of the web of a comb: the quadrilateral ``points`` (``[(x, z), ...]``) pulled in by ``margin`` mm (a little more: 1 % and 0.03 mm), its
    four corners rounded by ``radius``. A face in the plane XZ, or ``None`` when nothing is left."""
    if margin < 0:
        raise ValueError("the margin cannot be negative")
    inner = insetConvex(points, margin * 1.01 + 0.03)
    if inner is None:
        return None
    ring = _roundCorners(inner, list(range(len(inner))), radius) if radius > 1e-6 else inner
    polygon = [_point(x, z) for x, z in ring]
    return Part.Face(Part.makePolygon(polygon + [polygon[0]]))


def profileHole(points, margin, x0, x1, steps=48, least=0.3, radius=0.0):
    """The hole that follows the outer profile: the profile ``points`` (``[(x, z), ...]`` in mm, the frame of the rib) pulled in by ``margin`` mm along its normal, between
    the chord positions ``x0`` and ``x1`` (the sides are straight, across the profile). ``None`` when the profile is too thin there for a hole (less than ``least`` mm of
    opening) or when ``x0`` to ``x1`` is empty.

    ``radius`` rounds the four corners of the hole (mm).

    The margin is a little more than asked (1 % and 0.03 mm): the profile is a polyline of a few hundredths of a millimetre, and a hole must never be nearer than asked."""
    if margin < 0:
        raise ValueError("the margin cannot be negative")
    upper, lower = _surfaces(points)
    distance = margin * 1.01 + 0.03
    top, bottom = _inset(upper, distance, True), _inset(lower, distance, False)
    start = max(x0, top[0][0], bottom[0][0])
    end = min(x1, top[-1][0], bottom[-1][0])
    if end - start <= 1e-6:
        return None
    xs = [start + (end - start) * i / steps for i in range(steps + 1)]
    up, down = [_at(top, x) for x in xs], [_at(bottom, x) for x in xs]
    if any(u is None or d is None or u - d < least for u, d in zip(up, down)):
        return None
    ring = list(zip(xs, up)) + list(zip(reversed(xs), reversed(down)))
    if radius > 1e-6:
        ring = _roundCorners(ring, [0, steps, steps + 1, 2 * steps + 1], radius)
    polygon = [_point(x, z) for x, z in ring]
    return Part.Face(Part.makePolygon(polygon + [polygon[0]]))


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
