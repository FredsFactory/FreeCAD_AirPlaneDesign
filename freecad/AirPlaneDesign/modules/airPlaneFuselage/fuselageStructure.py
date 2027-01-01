"""The traditional structure of a fuselage (roadmap 8.7.6 and 8.7.4b): **formers** across it and **stringers** along it, each an object of
its own, shown under the fuselage in the tree (as the ribs under their wing).

The first former is the **motor former** (the firewall): what is ahead of it, the spinner of the drawing, carries no structure. A former can be
lightened: central opening, opening with cross pieces, round holes or a rectangular passage.

A stringer is flat (width x thickness) or round (diameter), placed by its angle around the section (0 degrees: side, 90: top) at its two ends,
under the skin, and by default on both sides. A **rigid** one is a straight rod from the first former to the last; a **flexible** one is a loft
anchored on every former. The formers are notched (or drilled) where the stringers cross them.

Formers and stringers do not link to each other (each would depend on the other): each is computed from the *properties* of the others, and a
change touches them all. Positions are from the nose of the fuselage, mm; a former goes from its position towards the tail by its thickness."""

__title__ = "AirPlaneDesign - structure of the fuselage"

import math
import os
import re

import FreeCAD
import Part

from freecad.AirPlaneDesign.core import fuselage as F
from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.undo import undoStep

from . import fuselageObject as FO

GROUP = "Structure"
MOTOR_THICKNESS, FORMER_THICKNESS, STRINGER_SIZE = 4.0, 3.0, 5.0
LEAST_FORMERS = 3  # besides the motor former
LIGHTENINGS = ("none", "opening", "crossbars", "holes", "rectangle")
SECTIONS = ("flat", "round")
REINFORCEMENTS = ("none", "doubler", "thick")
# (key, property, type, default, tooltip)
FORMER_FIELDS = (("x", "X", "App::PropertyFloat", 0.0, "Position from the nose (mm)"),
                 ("thickness", "Thickness", "App::PropertyFloat", FORMER_THICKNESS, "Thickness (mm)"),
                 ("lightening", "Lightening", "App::PropertyEnumeration", "opening", "none, opening, crossbars, holes or rectangle"),
                 ("border", "Border", "App::PropertyFloat", 20.0,"Least width of the rim left around the openings (mm)"),

                 ("bar_width", "BarWidth", "App::PropertyFloat", 6.0, "Width of the cross pieces (mm)"),
                 ("hole_diameter", "HoleDiameter", "App::PropertyFloat", 20.0, "Diameter of the round holes (mm), reduced in a small former"),
                 ("passage_width", "PassageWidth", "App::PropertyFloat", 30.0, "Width of the rectangular passage (mm)"),
                 ("passage_height", "PassageHeight", "App::PropertyFloat", 30.0, "Height of the rectangular passage (mm)"),
                 ("motor", "Motor", "App::PropertyBool", False, "The motor former: the first one, nothing is built ahead of it"),
                 ("own", "Own", "App::PropertyBool", False, "Lightened on its own: the settings of its segment leave it alone"),
                 ("reinforcement", "Reinforcement", "App::PropertyEnumeration", "none", "none, doubler (a second part glued behind) or thick"),
                 ("reinforcement_thickness", "ReinforcementThickness", "App::PropertyFloat", 3.0, "Thickness of the doubler, or of the thick former (mm)"),
                 ("reinforcement_width", "ReinforcementWidth", "App::PropertyFloat", 8.0, "Width of the reinforcement around the edge and the seats (mm)"),
                 ("motor_holes", "MotorHoles", "App::PropertyBool", False, "Drill the motor former: four screws in a rectangle and a hole at the centre"),
                 ("holes_width", "HolesWidth", "App::PropertyFloat", 31.0, "Distance between the screws, spanwise (mm)"),
                 ("holes_height", "HolesHeight", "App::PropertyFloat", 31.0, "Distance between the screws, up and down (mm)"),
                 ("screw_diameter", "ScrewDiameter", "App::PropertyFloat", 3.2, "Diameter of the screw holes (mm)"),
                 ("centre_hole", "CentreHole", "App::PropertyFloat", 10.0, "Diameter of the central hole (mm; 0: none)"),
                 ("holes_offset", "HolesOffset", "App::PropertyFloat", 0.0, "Height of the motor axis above the middle of the former (mm)"),
                 ("tab", "Tab", "App::PropertyBool", False, "A building tab down to the common reference line"),
                 ("tab_width", "TabWidth", "App::PropertyFloat", 15.0, "Width of the building tab (mm)"))
STRINGER_FIELDS = (("section", "Section", "App::PropertyEnumeration", "flat", "flat or round"),
                   ("width", "Width", "App::PropertyFloat", STRINGER_SIZE, "Width of a flat stringer, along the skin (mm)"),
                   ("thickness", "Thickness", "App::PropertyFloat", STRINGER_SIZE, "Thickness of a flat stringer, towards the inside (mm)"),
                   ("diameter", "Diameter", "App::PropertyFloat", STRINGER_SIZE, "Diameter of a round stringer (mm)"),
                   ("rigid", "Rigid", "App::PropertyBool", False, "A straight rod; else it bends to the shape, anchored on every former"),
                   ("angle_start", "AngleStart", "App::PropertyFloat", 45.0, "Angle around the section at the first former (degrees; 0 side, 90 top)"),
                   ("angle_end", "AngleEnd", "App::PropertyFloat", 45.0, "Angle around the section at the last former (degrees)"),
                   ("symmetric", "Symmetric", "App::PropertyBool", True, "Also on the other side"))
ENUMS = {"lightening": LIGHTENINGS, "reinforcement": REINFORCEMENTS, "section": SECTIONS}
TAB_BELOW = 10.0  # the building tabs end on a line so far under the lowest point of the fuselage
TAB_FOOT = 4.0  # height of the foot of a building tab (an upside down T), mm
METHODS = ("traditional", "print3d", "hotwire")  # as for the wings; only the first is made for a fuselage so far
HATCH_FIELDS = (("start", "Start", "App::PropertyFloat", 0.0, "Front of the hatch, from the nose (mm)"),
                ("end", "End", "App::PropertyFloat", 0.0, "Back of the hatch, from the nose (mm)"),
                ("depth", "Depth", "App::PropertyFloat", 30.0, "Depth of the hatch under the top of the fuselage (mm)"))
LIGHTENING_KEYS = ("lightening", "border", "bar_width", "hole_diameter", "passage_width", "passage_height")
X = FreeCAD.Vector(1, 0, 0)


def _kind(obj):
    return type(getattr(obj, "Proxy", None)).__name__


def isFormer(obj):
    return _kind(obj) == "FuselageFormer"


def isStringer(obj):
    return _kind(obj) == "FuselageStringer"


def formersOf(body):
    return sorted((o for o in body.Document.Objects if isFormer(o) and o.Fuselage is body), key=lambda o: (o.X, o.Name))


def stringersOf(body):
    return sorted((o for o in body.Document.Objects if isStringer(o) and o.Fuselage is body), key=lambda o: (len(o.Name), o.Name))


def hasStructure(body):
    return bool(formersOf(body) or stringersOf(body))


def _values(obj, fields):
    out = {}
    for key, name, kind, _default, _tip in fields:
        value = getattr(obj, name)
        out[key] = str(value) if kind == "App::PropertyEnumeration" else bool(value) if kind == "App::PropertyBool" else float(value)
    return out


def isHatch(obj):
    return _kind(obj) == "FuselageHatch"


def hatchOf(body):
    return next((o for o in body.Document.Objects if isHatch(o) and o.Fuselage is body), None)


def hatchValues(obj):
    return _values(obj, HATCH_FIELDS)


def formerValues(obj):
    return _values(obj, FORMER_FIELDS)


def stringerValues(obj):
    return _values(obj, STRINGER_FIELDS)


def _defaults(fields, **given):
    out = {key: default for key, _name, _kind_, default, _tip in fields}
    out.update(given)
    return out


# ---------------------------------------------------------------------- the fuselage under the structure
_cache = {}


def _cached(key, make):
    """The last results, by what they were computed from: the parts of one structure ask the same things in a row."""
    if key not in _cache:
        if len(_cache) > 400:
            _cache.clear()
        _cache[key] = make()
    return _cache[key]


# the formers built, apart from the cache of the sections: that one fills at each change of the fuselage, and a former whose section did not
# change must still be there
_formers = {}


def _shapeKey(body):
    return repr((FO.stationsOf(body), bool(body.Ruled), FO.spinnerOf(body)))


def _solid(body):
    """The whole loft of the fuselage (no seat, no spinner), in its own frame."""
    return _cached(("solid", _shapeKey(body)), lambda: FO.buildShape(FO.stationsOf(body), body.Ruled, FO.spinnerOf(body))[0])


def _length(body):
    stations = FO.stationsOf(body)
    return stations[0]["x"] + FO.spinnerOf(body), stations[-1]["x"]  # the structure starts behind the spinner


def _sectionWire(body, x):
    start, end = _length(body)

    def make():
        wires = _solid(body).slice(X, min(max(x, start + 1e-2), end - 1e-2))  # nearer a flat end, OCC gives no section
        if not wires:
            raise ValueError(translate("Fuselage", "there is no section at %.1f mm") % x)
        wire = max(wires, key=lambda w: w.BoundBox.YLength * w.BoundBox.ZLength)
        wire.translate(FreeCAD.Vector(x - wire.BoundBox.XMin, 0, 0))
        return wire

    return _cached(("wire", _shapeKey(body), round(x, 3)), make).copy()


def _points(body, x):
    """The edge of the section at ``x`` as points (y, z)."""
    return _cached(("points", _shapeKey(body), round(x, 3)), lambda: [(p.y, p.z) for p in _sectionWire(body, x).discretize(361)[:-1]])


def _onEdge(points, angle):
    """``(point, outward normal)`` in (y, z) where the ray at ``angle`` from the middle of the section meets its edge."""
    cy = (min(p[0] for p in points) + max(p[0] for p in points)) / 2.0
    cz = (min(p[1] for p in points) + max(p[1] for p in points)) / 2.0
    ray = (math.cos(angle), math.sin(angle))
    n = len(points)
    i = max(range(n), key=lambda k: ((points[k][0] - cy) * ray[0] + (points[k][1] - cz) * ray[1]) / (math.hypot(points[k][0] - cy, points[k][1] - cz) or 1.0))
    ta = (points[(i + 3) % n][0] - points[(i - 3) % n][0], points[(i + 3) % n][1] - points[(i - 3) % n][1])
    length = math.hypot(*ta) or 1.0
    normal = (ta[1] / length, -ta[0] / length)
    if normal[0] * ray[0] + normal[1] * ray[1] < 0:
        normal = (-normal[0], -normal[1])
    return points[i], normal


def _seats(body):
    """The room taken by the wing and the tail, in the frame of the fuselage."""
    from . import assembly

    surfaces = FO.seatedSurfaces(body)
    if not surfaces:
        return []
    back = body.Placement.inverse().toMatrix()
    prisms = assembly.seatPrisms(body, surfaces)
    for prism in prisms:
        prism.transformShape(back)
    return prisms


# ---------------------------------------------------------------------- the stringers
def _depth(values):
    """How far a stringer goes into the fuselage."""
    return values["diameter"] if values["section"] == "round" else values["thickness"]


def _across(values):
    return values["diameter"] if values["section"] == "round" else values["width"]


def _area(values):
    return math.pi * values["diameter"] ** 2 / 4.0 if values["section"] == "round" else values["width"] * values["thickness"]


def _anglesOf(values):
    """The angles (start, end) in radians of each side of a stringer."""
    first = (math.radians(values["angle_start"]), math.radians(values["angle_end"]))
    other = (math.pi - first[0], math.pi - first[1])
    middle = all(abs(math.cos(a)) < 1e-6 for a in first)  # on the top or bottom line: one is enough
    return [first, other] if values["symmetric"] and not middle else [first]


def _wireAt(values, x, centre, normal, outside=0.0, grow=0.0):
    """The section of a stringer (or of its notch, going on ``outside`` outwards) at ``x`` around ``centre`` = (y, z)."""
    (cy, cz), (ny, nz) = centre, normal
    across, depth = _across(values) / 2.0 + grow, _depth(values) / 2.0 + grow

    def v(d, s):
        return FreeCAD.Vector(x, cy + ny * d - nz * s, cz + nz * d + ny * s)

    if values["section"] == "round" and not outside:
        return Part.Wire([Part.makeCircle(across, FreeCAD.Vector(x, cy, cz), X)])
    corners = [v(-depth, -across), v(depth + outside, -across), v(depth + outside, across), v(-depth, across)]
    return Part.makePolygon(corners + corners[:1])


def _onSkin(body, values, x, angle):
    """``(centre, normal)`` of a stringer flush under the skin at ``x``."""
    (py, pz), (ny, nz) = _onEdge(_points(body, x), angle)
    half = _depth(values) / 2.0
    return (py - ny * half, pz - nz * half), (ny, nz)


def _anchors(body, values):
    """Where a stringer is held: the front face of the motor former, the middle of the others, the back face of the last."""
    motor = next((o.X for o in formersOf(body) if o.Motor), None)
    formers = [(o.X, o.Thickness) for o in formersOf(body) if motor is None or o.X >= motor]  # none in the cowl
    room = 2.0 * max(_across(values), _depth(values))

    def roomy(x):
        ys, zs = zip(*_points(body, x))
        return min(max(ys) - min(ys), max(zs) - min(zs)) >= room

    formers = [(x, t) for x, t in formers if roomy(x + t / 2.0)]
    if len(formers) < 2:
        return []
    return [formers[0][0]] + [x + t / 2.0 for x, t in formers[1:-1]] + [formers[-1][0] + formers[-1][1]]


def _followed(body, anchors):
    """``anchors`` and, between the first and the last, the places of the sections computed for the skin: a flexible stringer goes through all
    of them, so it follows the shape of the fuselage between its formers too."""
    stations = FO.stationsOf(body)
    if body.Ruled or not FO.SMOOTH_BY_SECTIONS:
        skin = [s["x"] for s in stations]
    else:
        skin = [values["x"] for _i, _t, values in F.betweenStations(stations, FO.SECTIONS_PER_BAY)]
    extra = [x for x in skin if anchors[0] < x < anchors[-1] and all(abs(x - a) > 1.0 for a in anchors)]
    return sorted(anchors + extra)


def _formerPlaces(body):
    return repr([(o.X, o.Thickness, o.Motor) for o in formersOf(body)])


def _paths(body, values):
    """One list ``[(x, centre, normal), ...]`` per side; kept, every former asks for those of every stringer."""
    return _cached(("paths", _shapeKey(body), repr(sorted(values.items())), _formerPlaces(body)), lambda: _trace(body, values))


def _trace(body, values):
    xs = _anchors(body, values)
    out = []
    if not xs:
        return out
    xs = [xs[0], xs[-1]] if values["rigid"] else _followed(body, xs)
    for start, end in _anglesOf(values):
        out.append([(x, *_onSkin(body, values, x, start + (end - start) * (x - xs[0]) / (xs[-1] - xs[0]))) for x in xs])
    return out


def _lofts(body, values):
    """The solids of a stringer, whole (before the seats), one per side."""
    def make():
        solids = []
        for path in _paths(body, values):
            wires = [_wireAt(values, x, centre, normal) for x, centre, normal in path]
            loft = Part.makeLoft(wires, True, True)  # straight bands from section to section, as the skin itself
            if loft.Volume < 0:
                loft.reverse()
            solids.append(loft)
        return solids

    return _cached(("lofts", _shapeKey(body), repr(sorted(values.items())), repr([(o.X, o.Thickness) for o in formersOf(body)])), make)


def _centreAt(body, values, side, x):
    """``(centre, normal)`` of the stringer at ``x``: between two places of its path it is straight, as the bands of its loft (no need to cut
    the solid to know it)."""
    path = _paths(body, values)[side]
    x = min(max(x, path[0][0]), path[-1][0])
    for (xa, ca, na), (xb, cb, nb) in zip(path, path[1:]):
        if x <= xb:
            break
    t = (x - xa) / (xb - xa) if xb > xa else 0.0
    normal = (na[0] + (nb[0] - na[0]) * t, na[1] + (nb[1] - na[1]) * t)
    size = math.hypot(*normal) or 1.0
    normal = (normal[0] / size, normal[1] / size)
    return (ca[0] + (cb[0] - ca[0]) * t, ca[1] + (cb[1] - ca[1]) * t), normal


# ---------------------------------------------------------------------- the formers
def _opening(face, values, rim):
    """The face to take out of the former ``face`` (None: nothing)."""
    kind = values["lightening"]
    if kind == "none":
        return None
    box = face.BoundBox
    width, height = box.YLength - 2.0 * rim, box.ZLength - 2.0 * rim
    if width < 10.0 or height < 10.0:
        return None  # too small to be worth it
    cy, cz = box.Center.y, box.Center.z
    points = face.OuterWire.discretize(91)[:-1]
    inner = [FreeCAD.Vector(box.XMin, cy + (p.y - cy) * width / box.YLength, cz + (p.z - cz) * height / box.ZLength) for p in points]
    hole = Part.Face(Part.makePolygon(inner + inner[:1]))

    def rectangle(w, h):
        corners = [FreeCAD.Vector(box.XMin, cy + a * w / 2.0, cz + b * h / 2.0) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        return Part.Face(Part.makePolygon(corners + corners[:1]))

    if kind == "crossbars":
        bar = values["bar_width"]
        return hole.cut([rectangle(bar, box.ZLength), rectangle(box.YLength, bar)])
    if kind == "holes":
        radius = min(values["hole_diameter"], 0.3 * min(width, height)) / 2.0
        circles = [Part.Face(Part.Wire([Part.makeCircle(radius, FreeCAD.Vector(box.XMin, cy + a * width / 4.0, cz + b * height / 4.0), X)]))
                   for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        return Part.makeCompound(circles).common(hole)
    if kind == "rectangle":
        return rectangle(values["passage_width"], values["passage_height"]).common(hole)
    return hole


def _scaled(face, rim):
    """The outline of ``face`` brought ``rim`` inwards (None when too small), as a face."""
    box = face.BoundBox
    width, height = box.YLength - 2.0 * rim, box.ZLength - 2.0 * rim
    if width < 2.0 or height < 2.0:
        return None
    points = face.OuterWire.discretize(91)[:-1]
    inner = [FreeCAD.Vector(box.XMin, box.Center.y + (p.y - box.Center.y) * width / box.YLength, box.Center.z + (p.z - box.Center.z) * height / box.ZLength) for p in points]
    return Part.Face(Part.makePolygon(inner + inner[:1]))


def _motorHoles(outline, values, x, length):
    """The drills of the motor former."""
    box = outline.BoundBox
    cy, cz = box.Center.y, box.Center.z + values["holes_offset"]
    holes = [(cy + a * values["holes_width"] / 2.0, cz + b * values["holes_height"] / 2.0, values["screw_diameter"] / 2.0) for a in (-1, 1) for b in (-1, 1)]
    if values["centre_hole"] > 0:
        holes.append((cy, cz, values["centre_hole"] / 2.0))
    out = []
    for y, z, radius in holes:
        if not all(outline.isInside(FreeCAD.Vector(box.XMin, y + radius * a, z + radius * b), 0.01, True) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            raise ValueError(translate("Fuselage", "a hole of the motor is outside its former: bring the screws closer or move the former"))
        out.append(Part.makeCylinder(radius, length, FreeCAD.Vector(x - 1.0, y, z), X))
    return out


def _tab(body, outline, values, x, t):
    """The building tab under a former, an upside down T: a stem from its edge down to the line common to all, on a foot twice as wide."""
    reference = min(s["z"] - s["height"] / 2.0 for s in FO.stationsOf(body)) - TAB_BELOW
    box = outline.BoundBox
    half = min(values["tab_width"], 0.8 * box.YLength) / 2.0
    under = Part.makeBox(t, 2.0 * half, box.Center.z - reference, FreeCAD.Vector(x, box.Center.y - half, reference))
    foot = Part.makeBox(t, 4.0 * half, TAB_FOOT, FreeCAD.Vector(x, box.Center.y - 2.0 * half, reference))
    return under.fuse(foot).cut(outline.extrude(FreeCAD.Vector(t, 0, 0))).removeSplitter()


def _doubler(outline, values, x, t, seats):
    """The ring glued behind a former, around its edge; only around the seats when they cross it. A solid, or None."""
    inner = _scaled(outline, values["reinforcement_width"])
    ring = outline if inner is None else outline.cut(inner)
    whole = outline.extrude(FreeCAD.Vector(t, 0, 0))
    around, wide = [], values["reinforcement_width"]
    for seat in seats:
        crossed = seat.common(whole)
        if crossed.Solids:
            box = crossed.BoundBox
            around.append(Part.makeBox(1.0, box.YLength + 2.0 * wide, box.ZLength + 2.0 * wide,
                                       FreeCAD.Vector(outline.BoundBox.XMin - 0.5, box.YMin - wide, box.ZMin - wide)))
    if around:
        ring = ring.common(Part.makeCompound(around))
    if not ring.Faces:
        return None
    solid = ring.extrude(FreeCAD.Vector(values["reinforcement_thickness"], 0, 0))
    solid.translate(FreeCAD.Vector(t, 0, 0))
    return solid


def hatchBox(body):
    """The room of the hatch, above its flat floor; None without a hatch."""
    hatch = hatchOf(body)
    if hatch is None:
        return None
    values = hatchValues(hatch)
    stations = FO.stationsOf(body)
    xs = [values["start"] + (values["end"] - values["start"]) * k / 20.0 for k in range(21)]

    def top(x):
        for a, b in zip(stations, stations[1:]):
            if x <= b["x"]:
                break
        share = (x - a["x"]) / (b["x"] - a["x"])
        return a["z"] + a["height"] / 2.0 + (b["z"] + b["height"] / 2.0 - a["z"] - a["height"] / 2.0) * share

    floor = min(top(x) for x in xs) - values["depth"]
    highest = max(s["z"] + s["height"] / 2.0 for s in stations)
    width = max(s["width"] for s in stations)
    return Part.makeBox(values["end"] - values["start"], width + 20.0, highest - floor + 20.0, FreeCAD.Vector(values["start"], -width / 2.0 - 10.0, floor))


def _canopyFrame(body, x, t, border):
    """The frame of the canopy standing on the former at ``x``: a solid, or None."""
    from . import canopy as C

    found = C.canopyOf(body)
    if found is None or not found.Frames:
        return None
    data = C.values(found)
    if not data["points"][0][0] < x + t / 2.0 < data["points"][-1][0]:
        return None
    bubble = _bubble(body, data)
    wires = bubble.slice(X, x + t / 2.0)
    if not wires:
        return None
    face = Part.Face(max(wires, key=lambda w: w.BoundBox.YLength * w.BoundBox.ZLength))
    face.translate(FreeCAD.Vector(x - face.BoundBox.XMin, 0, 0))
    inner = _scaled(face, border)
    ring = face if inner is None else face.cut(inner)
    return ring.extrude(FreeCAD.Vector(t, 0, 0)) if ring.Faces else None


def _formerShapes(body, values):
    """``(the parts of a former, what of it is in the hatch)``."""
    x, t = values["x"], values["thickness"]
    kind = values["reinforcement"]
    if kind == "thick":
        t = max(t, values["reinforcement_thickness"])
    stringers = [stringerValues(o) for o in stringersOf(body)]
    face = min((Part.Face(_sectionWire(body, at)) for at in (x, x + t)), key=lambda f: f.Area).copy()
    face.translate(FreeCAD.Vector(x - face.BoundBox.XMin, 0, 0))
    rim = max([values["border"] + (values["reinforcement_width"] if kind == "thick" else 0.0)] + [_depth(s) + 3.0 for s in stringers])  # the rim stays under the notches
    outline = face.copy()
    hole = _opening(face, values, rim)
    if hole is not None and hole.Faces:
        face = face.cut(hole)
    former = face.extrude(FreeCAD.Vector(t, 0, 0))
    if values["tab"]:
        former = former.fuse(_tab(body, outline, values, x, t)).removeSplitter()
    behind = values["reinforcement_thickness"] if kind == "doubler" else 0.0
    tools = []
    if values["motor"] and values["motor_holes"]:
        tools += _motorHoles(outline, values, x, t + behind + 2.0)
    for stringer in stringers:
        for side, path in enumerate(_paths(body, stringer)):
            if x + t <= path[0][0] + 1e-6 or x >= path[-1][0] - 1e-6:
                continue
            # a stringer slopes through the former: one notch, around where it is in the middle, wide enough for where it is on both faces
            centre, normal = _centreAt(body, stringer, side, x + t / 2.0)
            faces = [_centreAt(body, stringer, side, at)[0] for at in (x, x + t)]
            grow = max(math.hypot(c[0] - centre[0], c[1] - centre[1]) for c in faces)
            middle = _middle(body, x + t / 2.0)
            (py, pz), _n = _onEdge(_points(body, x + t / 2.0), math.atan2(centre[1] - middle[1], centre[0] - middle[0]))
            gap = math.hypot(py - centre[0], pz - centre[1]) - _depth(stringer) / 2.0
            outside = 4.0 * _depth(stringer) if gap < _depth(stringer) else 0.0  # near the edge: open notch; else a hole
            wires = [_wireAt(stringer, x - 1.0, centre, normal, outside, grow)]
            if stringer["section"] == "round" and outside:
                wires.append(_wireAt(stringer, x - 1.0, centre, normal, grow=grow))  # the round bottom of the notch
                wires[0] = _wireAt(dict(stringer, section="flat", width=stringer["diameter"], thickness=0.02), x - 1.0, centre, normal, outside, grow)
            tools += [Part.Face(w).extrude(FreeCAD.Vector(t + behind + 2.0, 0, 0)) for w in wires]
    seats = _seats(body)
    cut = former.cut(tools + seats) if tools or seats else former
    solids = list(cut.Solids)
    if kind == "doubler":
        doubler = _doubler(outline, values, x, t, seats)
        if doubler is not None:
            solids += (doubler.cut(tools + seats) if tools or seats else doubler).Solids
    frame = _canopyFrame(body, x, t, values["border"])
    hatch, upper = hatchBox(body), []
    if hatch is not None and hatch.BoundBox.XMin - 1e-6 <= x and x + t <= hatch.BoundBox.XMax + 1e-6:
        upper = [p for s in solids for p in s.common(hatch).Solids if p.Volume > 30.0 * t]
        solids = [p for s in solids for p in s.cut(hatch).Solids]
    if frame is not None:
        solids += frame.Solids  # the canopy stays when the hatch is off
    pieces = sorted((s for s in solids if s.Volume > 30.0 * t), key=lambda p: -p.BoundBox.ZMax)  # crumbs left by a seat are not parts
    if not pieces or not all(p.isValid() for p in pieces):
        raise ValueError(translate("Fuselage", "the former at %.1f mm cannot be made: move it") % x)
    return pieces[0] if len(pieces) == 1 else Part.makeCompound(pieces), Part.makeCompound(upper)


def _middle(body, x):
    ys, zs = zip(*_points(body, x))
    return (min(ys) + max(ys)) / 2.0, (min(zs) + max(zs)) / 2.0


def _stringerShapes(body, values):
    """``(the pieces of a stringer, those of it in the hatch)``."""
    seats = _seats(body)
    hatch = hatchBox(body)
    pieces, upper = [], []
    for loft in _lofts(body, values):
        cut = loft.cut(seats) if seats else loft
        if hatch is not None:
            upper += [s for s in cut.common(hatch).Solids if s.Volume > 5.0 * _area(values)]
            cut = cut.cut(hatch)
        pieces += [s for s in cut.Solids if s.Volume > 5.0 * _area(values)]
    if not pieces and hatch is None:
        raise ValueError(translate("Fuselage", "a stringer needs two formers, in sections large enough for it"))
    return Part.makeCompound(pieces), Part.makeCompound(upper)


def _bubble(body, data):
    """The solid of the canopy, from the last time when neither it nor the fuselage changed."""
    from . import canopy as C

    return _cached(("canopy", _shapeKey(body), repr(data)), lambda: C.solidOf(FO.stationsOf(body), _solid(body), data["points"], data["width"]))


def _crossing(body, x, t):
    """What a former at ``x`` of thickness ``t`` sees of the stringers: they are the same notches as long as this is."""
    found = []
    for stringer in (stringerValues(o) for o in stringersOf(body)):
        sides = []
        for side, path in enumerate(_paths(body, stringer)):
            if x + t <= path[0][0] + 1e-6 or x >= path[-1][0] - 1e-6:
                continue
            sides.append([(side, *(round(v, 4) for pair in _centreAt(body, stringer, side, at) for v in pair)) for at in (x, x + t / 2.0, x + t)])
        found.append((sorted(stringer.items()), sides))
    return repr(found)


def _around(body, values):
    """All a former takes from the fuselage, where it stands: a change elsewhere leaves it as it is."""
    from . import canopy as C

    x = values["x"]
    t = values["thickness"] if values["reinforcement"] != "thick" else max(values["thickness"], values["reinforcement_thickness"])
    sections = [[(round(y, 3), round(z, 3)) for y, z in _points(body, at)] for at in (x, x + t / 2.0, x + t)]
    tab = round(min(s["z"] - s["height"] / 2.0 for s in FO.stationsOf(body)), 3) if values["tab"] else None
    box = hatchBox(body)
    room = None if box is None else [round(v, 3) for v in (box.BoundBox.XMin, box.BoundBox.XMax, box.BoundBox.YLength, box.BoundBox.ZMin, box.BoundBox.ZMax)]
    canopy = C.canopyOf(body)
    frame = _shapeKey(body) if canopy is not None and canopy.Frames else None  # its bubble rests on the whole fuselage
    return repr((hash(repr(sections)), tab, room, frame, _crossing(body, x, t)))


def _built(make, body, values):
    """The part ``make(body, values)``, taken from the last time when nothing it is computed from has changed: a change of a wing
    recomputes the whole fuselage, most often without moving a seat."""
    from . import canopy as C

    seats = tuple(FO.fingerprint(s) for s in _seats(body))
    hatch, found = hatchOf(body), C.canopyOf(body)
    kept = repr(sorted(values.items())), seats, repr(hatch and hatchValues(hatch)), repr(found and C.values(found))
    if make is not _formerShapes:
        around = repr([sorted(stringerValues(o).items()) for o in stringersOf(body)]) + _formerPlaces(body)
        return _cached((make.__name__, _shapeKey(body), around) + kept, lambda: make(body, values))
    # only the seats that reach the former (and its doubler) count: the others are remade with the fuselage without touching it
    low, high = values["x"] - 1.0, values["x"] + max(values["thickness"], values["reinforcement_thickness"]) + values["reinforcement_thickness"] + 1.0
    reaching = tuple(FO.fingerprint(p) for p in _seats(body) if p.BoundBox.XMin < high and p.BoundBox.XMax > low)
    # moving a point or another former leaves this one as it is, unless its section, notches or seats move
    key = (_around(body, values), reaching) + kept[:1] + kept[2:]
    if key not in _formers:
        if len(_formers) > 200:
            _formers.clear()
        _formers[key] = make(body, values)
    return _formers[key]


def lengthsOf(obj):
    """The length of each piece of the stringer ``obj``."""
    area = _area(stringerValues(obj))
    return [round(s.Volume / area, 1) for s in obj.Shape.Solids]


# ---------------------------------------------------------------------- the objects
def _addProperties(obj, body, fields):
    obj.addProperty("App::PropertyLinkGlobal", "Fuselage", GROUP, "The fuselage it belongs to").Fuselage = body
    for _key, name, kind, default, tip in fields:
        _addProperty(obj, _key, name, kind, default, tip)


def _addProperty(obj, key, name, kind, default, tip):
    obj.addProperty(kind, name, GROUP, tip)
    if kind == "App::PropertyEnumeration":
        setattr(obj, name, list(ENUMS[key]))
    setattr(obj, name, default)


def _write(obj, fields, values):
    for key, name, _kind_, _default, _tip in fields:
        if key in values and getattr(obj, name) != values[key]:
            setattr(obj, name, values[key])


def _touchOthers(obj, others):
    """A property changed by hand: what is computed from it must be computed again."""
    if "Restore" in obj.State or getattr(obj, "Fuselage", None) is None:
        return
    for other in others(obj.Fuselage):
        if other is not obj:
            other.touch()


class _Part:
    def dumps(self):
        return None

    def loads(self, state):
        return None


class FuselageFormer(_Part):
    def __init__(self, obj, body):
        obj.Proxy = self
        _addProperties(obj, body, FORMER_FIELDS)

    def onDocumentRestored(self, obj):
        """A former saved by an older release gets the settings added since."""
        for key, name, kind, default, tip in FORMER_FIELDS:
            if name not in obj.PropertiesList:
                _addProperty(obj, key, name, kind, default, tip)

    def onChanged(self, obj, prop):
        if prop in ("X", "Thickness") and hasattr(obj, "Own"):
            _touchOthers(obj, lambda body: stringersOf(body) + formersOf(body))

    def execute(self, obj):
        body = obj.Fuselage
        if body is None:
            raise ValueError(translate("Fuselage", "the fuselage of this structure is gone"))
        obj.Shape = _built(_formerShapes, body, formerValues(obj))[0]
        obj.Placement = body.Placement


class FuselageStringer(_Part):
    def __init__(self, obj, body):
        obj.Proxy = self
        _addProperties(obj, body, STRINGER_FIELDS)

    def onChanged(self, obj, prop):
        if prop in ("Section", "Width", "Thickness", "Diameter", "Rigid", "AngleStart", "AngleEnd", "Symmetric") and hasattr(obj, "Symmetric"):
            _touchOthers(obj, formersOf)

    def execute(self, obj):
        body = obj.Fuselage
        if body is None:
            raise ValueError(translate("Fuselage", "the fuselage of this structure is gone"))
        obj.Shape = _built(_stringerShapes, body, stringerValues(obj))[0]
        obj.Placement = body.Placement


class FuselageHatch(_Part):
    """The hatch: what is above its floor is taken off the formers and stringers, and makes this part."""

    def __init__(self, obj, body):
        obj.Proxy = self
        _addProperties(obj, body, HATCH_FIELDS)

    def execute(self, obj):
        body = obj.Fuselage
        parts = [_built(_formerShapes, body, formerValues(o))[1] for o in formersOf(body)]
        parts += [_built(_stringerShapes, body, stringerValues(o))[1] for o in stringersOf(body)]
        obj.Shape = Part.makeCompound([s for part in parts for s in part.Solids])
        obj.Placement = body.Placement


class FuselageStructure(_Part):
    """The single object of 8.7.6, before the formers and stringers were objects: it keeps its shape until they are created, which replaces it."""

    def execute(self, obj):
        pass


# ---------------------------------------------------------------------- where the formers go by default
def defaultMotorX(body):
    """The first place where the section has 65 % of the largest one: about where a spinner ends."""
    stations = FO.stationsOf(body)
    sizes = [(s["x"], math.sqrt(s["width"] * s["height"])) for s in stations]
    wanted = 0.65 * max(v for _x, v in sizes)
    for (xa, a), (xb, b) in zip(sizes, sizes[1:]):
        if b >= wanted > a:
            return _behindSpinner(body, round(xa + (xb - xa) * (wanted - a) / (b - a), 1))
    return _behindSpinner(body, round(stations[0]["x"] + 1.0, 1))


def _behindSpinner(body, x):
    """With a spinner, the motor former leaves room for the cowl behind it: at least 8 % of the length."""
    start, end = _length(body)
    return max(x, round(start + 0.08 * (end - start), 1)) if FO.spinnerOf(body) else x


def lastRoomyX(body, size=STRINGER_SIZE):
    """The rearmost place where the section is still six stringers wide and high."""
    stations, wanted = FO.stationsOf(body), 6.0 * size
    sizes = [(s["x"], min(s["width"], s["height"])) for s in stations]
    for (xa, a), (xb, b) in reversed(list(zip(sizes, sizes[1:]))):
        if b >= wanted:
            return xb
        if a >= wanted:
            return xa + (xb - xa) * (a - wanted) / (a - b)
    return stations[-1]["x"]


def defaultFormers(body, motor, thickness=FORMER_THICKNESS):
    """Positions of the formers behind the motor former: the leading and trailing edge of the wing, the stations where the shape changes, one at the
    end; at least ``LEAST_FORMERS``, none closer to another than a twentieth of the length."""
    from freecad.AirPlaneDesign.modules.airPlanePlans import planImages as PI

    from . import assembly

    start, end = _length(body)
    last = lastRoomyX(body) - thickness  # no former in the pointed end of the tail, where nothing fits
    apart = (end - start) / 20.0
    chosen = [motor, last]

    def take(x):
        if motor < x < last and all(abs(x - c) >= apart for c in chosen):
            chosen.append(x)

    plane = PI.planeOf(body)
    for wing in (plane.Wings if plane is not None else []):
        if str(getattr(wing, "Role", "wing")) == "wing":
            box = assembly.rootSection(wing).BoundBox
            take(box.XMin - body.Placement.Base.x)
            take(box.XMax - body.Placement.Base.x - thickness)
    stations = FO.stationsOf(body)

    def bend(i):  # how far the station is from the straight line between its neighbours
        a, s, b = stations[i - 1], stations[i], stations[i + 1]
        t = (s["x"] - a["x"]) / (b["x"] - a["x"])
        return max(abs(s[k] + z - ((a[k] + za) + ((b[k] + zb) - (a[k] + za)) * t))
                   for k, z, za, zb in (("width", 0, 0, 0), ("height", s["z"], a["z"], b["z"])))

    for i in sorted(range(1, len(stations) - 1), key=bend, reverse=True):
        take(stations[i]["x"])
    while len(chosen) < LEAST_FORMERS + 1:
        ordered = sorted(chosen)
        a, b = max(zip(ordered, ordered[1:]), key=lambda pair: pair[1] - pair[0])
        chosen.append((a + b) / 2.0)
    return [round(x, 1) for x in sorted(chosen) if x != motor]


# ---------------------------------------------------------------------- changes, each ONE undo step
def _check(body):
    """The formers do not overlap, lie in the fuselage behind the motor former, and the values make sense; else ``ValueError``."""
    start, end = _length(body)
    formers = [formerValues(o) for o in formersOf(body)]
    previous = start
    for f in formers:
        if f["thickness"] <= 0:
            raise ValueError(translate("Fuselage", "a former needs a thickness"))
        if f["motor"] and not start < f["x"] < end - f["thickness"]:
            raise ValueError(translate("Fuselage", "the motor former must be inside the fuselage, behind the nose"))
        if f["x"] < previous - 1e-6 or f["x"] + f["thickness"] > end + 1e-6:
            raise ValueError(translate("Fuselage", "the former at %.1f mm overlaps another one or is not between the nose and the tail") % f["x"])
        previous = f["x"] + f["thickness"]
        if min(f["border"], f["bar_width"], f["hole_diameter"], f["passage_width"], f["passage_height"]) <= 0:
            raise ValueError(translate("Fuselage", "the sizes of the lightening must be positive"))
        if min(f["reinforcement_thickness"], f["reinforcement_width"], f["holes_width"], f["holes_height"], f["screw_diameter"], f["tab_width"]) <= 0 or f["centre_hole"] < 0:
            raise ValueError(translate("Fuselage", "the sizes of the reinforcement, of the drilling and of the tab must be positive"))
    hatch = hatchOf(body)
    if hatch is not None:
        h = hatchValues(hatch)
        if not (start <= h["start"] < h["end"] <= end and h["depth"] > 0):
            raise ValueError(translate("Fuselage", "the hatch needs a start before its end, inside the fuselage, and a depth"))
        if not any(h["start"] - 1e-6 <= f["x"] and f["x"] + f["thickness"] <= h["end"] + 1e-6 for f in formers):
            raise ValueError(translate("Fuselage", "the hatch needs a former between its start and its end"))
    for o in stringersOf(body):
        values = stringerValues(o)
        if min(values["width"], values["thickness"], values["diameter"]) <= 0:
            raise ValueError(translate("Fuselage", "a stringer needs a positive size"))


def _label(body):
    """C0 is the motor former, then C1, C2... towards the tail; the formers of the cowl, ahead of it, are Cowl1, Cowl2...; L1, L2... the
    stringers. A name given by the user is kept."""
    number = cowl = 0
    motor = next((o.X for o in formersOf(body) if o.Motor), None)
    word = translate("Fuselage", "Cowl")
    for obj in formersOf(body):
        ahead = not obj.Motor and motor is not None and obj.X < motor
        cowl += 1 if ahead else 0
        number += 0 if obj.Motor or ahead else 1
        if re.match(r"(C\d+|Former\d*|%s\d+)\d*$" % re.escape(word), obj.Label):
            obj.Label = "C0" if obj.Motor else "%s%d" % (word, cowl) if ahead else "C%d" % number
    for n, obj in enumerate(stringersOf(body), 1):
        if re.match(r"(L\d+|Stringer\d*)\d*$", obj.Label):
            obj.Label = "L%d" % n


def _change(body, title, action):
    """``action()`` as ONE undo step, then everything computed again; refused (``ValueError``) with nothing changed."""
    try:
        with undoStep(body.Document, title):
            result = action()
            _check(body)
            _label(body)
            from . import canopy as C

            for obj in formersOf(body) + stringersOf(body) + [o for o in (hatchOf(body), C.canopyOf(body)) if o is not None]:
                obj.touch()
            body.touch()  # the tree shows its children again
            FO.checkBuilt(body)
    except ValueError:
        FO.restore(body)
        raise
    return result


def _known(changes, fields):
    unknown = sorted(set(changes) - {key for key, *_rest in fields})
    if unknown:
        raise ValueError("unknown value(s) %s; known: %s" % (", ".join(unknown), ", ".join(key for key, *_rest in fields)))
    out = {}
    for key, _name, kind, _default, _tip in fields:
        if key not in changes:
            continue
        value = changes[key]
        if kind == "App::PropertyEnumeration":
            choices = ENUMS[key]
            if value not in choices:
                raise ValueError(translate("Fuselage", "%s is one of %s") % (key, ", ".join(choices)))
        else:
            value = bool(value) if kind == "App::PropertyBool" else float(value)
        out[key] = value
    return out


def _new(body, proxy, name, fields, values):
    obj = body.Document.addObject("Part::FeaturePython", name)
    proxy(obj, body)
    _write(obj, fields, values)
    if obj.ViewObject is not None:
        from .fuselageViewProvider import ViewProviderPart

        ViewProviderPart(obj.ViewObject)
    return obj


def _newFormer(body, **values):
    return _new(body, FuselageFormer, "Former", FORMER_FIELDS, _defaults(FORMER_FIELDS, **values))


def _newStringer(body, **values):
    return _new(body, FuselageStringer, "Stringer", STRINGER_FIELDS, _defaults(STRINGER_FIELDS, **values))


class OutsideError(ValueError):
    """The first or the last former is not between the nose and the tail; ``moves`` = ``[(x, the x it would take), ...]``."""

    def __init__(self, moves):
        places = ", ".join(translate("Fuselage", "%.1f mm to %.1f mm") % move for move in moves)
        super().__init__(translate("Fuselage", "a former is not between the nose and the tail; it can be moved: %s") % places)
        self.moves = moves


def _fitted(body, motor, motor_thickness, formers, fit_ends):
    """``(motor, formers)`` with the first and last formers inside the fuselage (``fit_ends``), else ``OutsideError`` when they are not."""
    start, end = _length(body)
    everything = [(motor, motor_thickness)] + formers
    ends = {min(range(len(everything)), key=lambda i: everything[i][0]), max(range(len(everything)), key=lambda i: sum(everything[i]))}
    moves = []
    for i in sorted(ends):
        x, t = everything[i]
        low = math.ceil(start * 10.0) / 10.0 + (0.1 if i == 0 else 0.0)  # the motor former (the first here) stays behind the nose
        high = math.floor((end - t) * 10.0) / 10.0 - (0.1 if i == 0 else 0.0)
        new = low if x < start - 1e-6 or (i == 0 and x <= start) else high if x + t > end + 1e-6 else x
        if new != x:
            moves.append((x, new))
            everything[i] = (new, t)
    if moves and not fit_ends:
        raise OutsideError(moves)
    return everything[0][0], everything[1:]


def _planned(body, motor, motor_thickness, formers, fit_ends):
    """Where the motor former and the others go: ``(motor, [(x, thickness)])``; ``formers`` None: the default places."""
    motor = float(defaultMotorX(body) if motor is None else motor)
    given = defaultFormers(body, motor) if formers is None else formers
    formers = [(float(f), FORMER_THICKNESS) if isinstance(f, (int, float)) else (float(f[0]), float(f[1])) for f in given]
    if not formers:
        raise ValueError(translate("Fuselage", "the structure needs a former behind the motor former"))
    motor, formers = _fitted(body, motor, float(motor_thickness), formers, fit_ends)
    front = _length(body)[0]
    if FO.spinnerOf(body) and all(abs(x - front) > t for x, t in formers) and motor - front >= FORMER_THICKNESS:
        formers = [(front, FORMER_THICKNESS)] + formers  # the front former of the cowl, apart from the motor former
    return motor, formers


def regenerateFormers(body, lightening="opening"):
    """Delete every former and put them again at the default places, as ONE undo step: the settings of the formers are lost, except the
    building tabs; the stringers, the hatch and the canopy stay."""
    old = formersOf(body)
    if not old:
        raise ValueError(translate("Fuselage", "create the formers first"))
    motor, formers = _planned(body, None, MOTOR_THICKNESS, None, True)
    lightening = _known({"lightening": lightening}, FORMER_FIELDS)["lightening"]
    tabbed = [o for o in old if o.Tab]
    tab = {"tab": True, "tab_width": float(tabbed[0].TabWidth)} if tabbed else {}

    def make():
        for name in [o.Name for o in formersOf(body)]:
            body.Document.removeObject(name)
        _newFormer(body, x=motor, thickness=MOTOR_THICKNESS, motor=True, lightening="none", **tab)
        for x, t in formers:
            _newFormer(body, x=x, thickness=t, lightening=lightening, **(tab if x >= motor else {}))

    _change(body, translate("UndoStep", "Make the formers again"), make)


def moveFormerToWing(obj, edge):
    """Put a former on the ``edge`` ("leading" or "trailing") of the root of the wing: its front face on the leading edge, its back face on the
    trailing edge."""
    from freecad.AirPlaneDesign.modules.airPlanePlans import planImages as PI

    from . import assembly

    if edge not in ("leading", "trailing"):
        raise ValueError(translate("Fuselage", "the edge of the wing is leading or trailing"))
    body = obj.Fuselage
    plane = PI.planeOf(body)
    wing = next((w for w in (plane.Wings if plane is not None else []) if str(getattr(w, "Role", "wing")) == "wing"), None)
    if wing is None:
        raise ValueError(translate("Fuselage", "there is no wing on this fuselage"))
    box = assembly.rootSection(wing).BoundBox
    x = box.XMin if edge == "leading" else box.XMax - float(obj.Thickness)
    setFormer(obj, x=round(x - body.Placement.Base.x, 1))


def manufacturingOf(body):
    """``(method, export folder or "")`` of a fuselage."""
    return str(getattr(body, "ManufacturingMethod", "traditional")), str(getattr(body, "ExportFolder", ""))


def setManufacturing(body, method=None, folder=None):
    """The way the fuselage is built and the folder of its files (None: as it is), as ONE undo step."""
    if method is not None and method not in METHODS:
        raise ValueError(translate("Fuselage", "%s is one of %s") % ("method", ", ".join(METHODS)))
    with undoStep(body.Document, translate("UndoStep", "Change the manufacturing")):
        if "ManufacturingMethod" not in body.PropertiesList:
            body.addProperty("App::PropertyEnumeration", "ManufacturingMethod", "Manufacturing", "How the fuselage is built")
            body.ManufacturingMethod = list(METHODS)
            body.addProperty("App::PropertyString", "ExportFolder", "Manufacturing", "Where the files are written (empty: beside the document)")
        if method is not None:
            body.ManufacturingMethod = method
        if folder is not None:
            body.ExportFolder = folder


def createStructure(body, motor=None, motor_thickness=MOTOR_THICKNESS, formers=None, stringers=None, lightening="opening", fit_ends=False):
    """The formers and stringers of ``body`` as ONE undo step. ``formers``: positions or (position, thickness) behind the motor former
    (default: at the wing and where the shape changes); ``stringers``: values of each (default: two flexible 5 x 5 at 45 and -45 degrees, both
    sides). The single structure object of an older document is replaced, its formers kept. ``fit_ends``: a first or last former that is not
    between the nose and the tail is moved inside; else ``OutsideError``."""
    if hasStructure(body):
        raise ValueError(translate("Fuselage", "%s already has a structure") % body.Label)
    old = next((o for o in body.Document.Objects if _kind(o) == "FuselageStructure" and o.Fuselage is body), None)
    if old is not None and motor is None and formers is None:
        motor, motor_thickness, formers = old.MotorX, old.MotorThickness, list(zip(old.FormerX, old.FormerThickness))
    if stringers is None:
        stringers = [{"angle_start": a, "angle_end": a} for a in (45.0, -45.0)]
    stringers = [_known(s, STRINGER_FIELDS) for s in stringers]
    lightening = _known({"lightening": lightening}, FORMER_FIELDS)["lightening"]
    motor, formers = _planned(body, motor, motor_thickness, formers, fit_ends)

    def make():
        if old is not None:
            body.Document.removeObject(old.Name)
        _newFormer(body, x=motor, thickness=float(motor_thickness), motor=True, lightening="none")
        for x, t in formers:
            _newFormer(body, x=x, thickness=t, lightening=lightening)
        for values in stringers:
            _newStringer(body, **values)
        if body.ViewObject is not None:
            body.ViewObject.Transparency = 80  # the structure is inside

    _change(body, translate("UndoStep", "Create the fuselage structure"), make)


def addFormer(body, x, **values):
    values = _known(dict(values, x=x), FORMER_FIELDS)
    values.pop("motor", None)
    return _change(body, translate("UndoStep", "Add a former"), lambda: _newFormer(body, **values))


def _thicker(obj, changes):
    """A "thick" former that is given no thickness of its own, and would not be thicker than it was, gets twice its thickness."""
    if changes.get("reinforcement") != "thick" or "reinforcement_thickness" in changes:
        return changes
    thickness = changes.get("thickness", float(obj.Thickness))
    if float(obj.ReinforcementThickness) > thickness:
        return changes
    return dict(changes, reinforcement_thickness=2.0 * thickness)


def setFormer(obj, **changes):
    """Change a former; a change of its lightening makes it its own (``own``), which the settings of its segment then leave alone."""
    changes = _known(changes, FORMER_FIELDS)
    changes.pop("motor", None)
    if "own" not in changes and set(changes) & set(LIGHTENING_KEYS):
        changes["own"] = True
    changes = _thicker(obj, changes)
    _change(obj.Fuselage, translate("UndoStep", "Change a former"), lambda: _write(obj, FORMER_FIELDS, changes))


def removeFormer(obj):
    body, name = obj.Fuselage, obj.Name
    _change(body, translate("UndoStep", "Delete a former"), lambda: body.Document.removeObject(name))


def _segmentRange(body, segment):
    stations = FO.stationsOf(body)
    if not 0 <= segment < len(stations) - 1:
        raise ValueError(translate("Fuselage", "there is no segment %d") % (segment + 1))
    return stations[segment]["x"], stations[segment + 1]["x"]


def segmentFormers(body, segment):
    """The formers that start in the segment ``segment``, without the motor former."""
    low, high = _segmentRange(body, segment)
    return [o for o in formersOf(body) if low - 0.05 <= o.X < high - 0.05 and not o.Motor]


def insideSegment(body, segment):
    """Those between the two ends of the segment (not on its first section)."""
    low, _high = _segmentRange(body, segment)
    return [o for o in segmentFormers(body, segment) if o.X > low + 1.0]


def setSegmentFormers(body, segment, count=None, **changes):
    """``count``: so many formers spread between the two ends of the segment (those there are replaced; the ones on its ends stay). The other
    values (thickness and the lightening) go to the formers of the segment that are not lightened on their own."""
    changes = _known(changes, FORMER_FIELDS)
    extra = sorted(set(changes) - set(LIGHTENING_KEYS) - {"thickness"})
    if extra:
        raise ValueError(translate("Fuselage", "a segment sets the thickness and the lightening of its formers, not %s") % ", ".join(extra))
    low, high = _segmentRange(body, segment)
    if count is not None and not 0 <= int(count) <= 30:
        raise ValueError(translate("Fuselage", "0 to 30 formers in a segment"))

    def make():
        usual = next((formerValues(o) for o in segmentFormers(body, segment) if not o.Own), None) or next(
            (formerValues(o) for o in formersOf(body) if not o.Motor and not o.Own), _defaults(FORMER_FIELDS))
        if count is not None:
            for name in [o.Name for o in insideSegment(body, segment)]:
                body.Document.removeObject(name)
            values = {k: usual[k] for k in LIGHTENING_KEYS + ("thickness",)}
            values.update(changes)
            for k in range(1, int(count) + 1):
                _newFormer(body, x=round(low + (high - low) * k / (int(count) + 1.0) - values["thickness"] / 2.0, 1), **values)
        for obj in segmentFormers(body, segment):
            if not obj.Own:
                _write(obj, FORMER_FIELDS, changes)

    _change(body, translate("UndoStep", "Change the formers of a segment"), make)


class FormerExistsError(ValueError):
    """The segment has a former already: it is made again only when asked."""


def makeSegmentFormer(body, segment, replace=False):
    """A former in the middle of the segment ``segment``, as ONE undo step. When the segment has one between its ends already,
    ``FormerExistsError`` unless ``replace``, which makes it again in its place (those on the two ends stay)."""
    if not formersOf(body):
        raise ValueError(translate("Fuselage", "create the formers first"))
    if insideSegment(body, segment) and not replace:
        raise FormerExistsError(translate("Fuselage", "segment %d has a former already") % (segment + 1))
    setSegmentFormers(body, segment, count=1)


def addStringer(body, **values):
    values = _known(values, STRINGER_FIELDS)
    if "angle_start" in values:
        values.setdefault("angle_end", values["angle_start"])
    if not formersOf(body):
        raise ValueError(translate("Fuselage", "create the formers first"))
    return _change(body, translate("UndoStep", "Add a stringer"), lambda: _newStringer(body, **values))


def setStringer(obj, **changes):
    changes = _known(changes, STRINGER_FIELDS)
    _change(obj.Fuselage, translate("UndoStep", "Change a stringer"), lambda: _write(obj, STRINGER_FIELDS, changes))


def removeStringer(obj):
    body, name = obj.Fuselage, obj.Name
    _change(body, translate("UndoStep", "Delete a stringer"), lambda: body.Document.removeObject(name))


def duplicateFormer(obj):
    """A former with the settings of ``obj``, half way to the next one (or to the one before, for the last)."""
    body = obj.Fuselage
    values = formerValues(obj)
    values.pop("motor")
    values["x"] = _between(obj, 1 if formersOf(body)[-1].Name != obj.Name else -1)
    return _change(body, translate("UndoStep", "Duplicate a former"), lambda: _newFormer(body, **values))


def _between(obj, way):
    """Half way from the former ``obj`` to its neighbour: ``way`` 1 towards the tail, -1 towards the nose."""
    formers = formersOf(obj.Fuselage)
    i = [o.Name for o in formers].index(obj.Name)
    if not 0 <= i + way < len(formers):
        raise ValueError(translate("Fuselage", "there is no former on that side"))
    other = formers[i + way]
    gap = other.X - (obj.X + obj.Thickness) if way > 0 else obj.X - (other.X + other.Thickness)
    if gap < 1.0:
        raise ValueError(translate("Fuselage", "the formers already touch"))
    return round(obj.X + way * gap / 2.0, 1)


def moveFormer(obj, direction):
    """``direction``: "forward" (towards the nose) or "back": half way to the neighbour."""
    if direction not in ("forward", "back"):
        raise ValueError(translate("Fuselage", "a former moves forward or back"))
    setFormer(obj, x=_between(obj, -1 if direction == "forward" else 1))


def reinforceAtSurfaces(body, kind="doubler", **values):
    """Reinforce the formers where the wing and the tail are (from a former's thickness before their leading edge to their trailing edge);
    ``kind`` "none" takes the reinforcement off all formers. Returns their names."""
    from . import assembly

    changes = _known(dict(values, reinforcement=kind), FORMER_FIELDS)
    if set(changes) - {"reinforcement", "reinforcement_thickness", "reinforcement_width"}:
        raise ValueError(translate("Fuselage", "a reinforcement has a thickness and a width"))
    spans = [assembly.rootSection(w).BoundBox for w in FO.seatedSurfaces(body)]
    spans = [(b.XMin - body.Placement.Base.x, b.XMax - body.Placement.Base.x) for b in spans]
    chosen = formersOf(body) if kind == "none" else [o for o in formersOf(body) if any(a - o.Thickness <= o.X <= b for a, b in spans)]
    if not chosen:
        raise ValueError(translate("Fuselage", "no former is at the wing or the tail: cut the seats and add formers there"))
    _change(body, translate("UndoStep", "Reinforce the formers"), lambda: [_write(o, FORMER_FIELDS, _thicker(o, changes)) for o in chosen])
    return [o.Name for o in chosen]


def setBuildingTabs(body, on=True, width=15.0):
    """A building tab under every former (not those of the cowl), down to a common line; or none."""
    if not formersOf(body):
        raise ValueError(translate("Fuselage", "create the formers first"))
    if on and manufacturingOf(body)[0] != "traditional":
        raise ValueError(translate("Fuselage", "building tabs are for a traditional build"))
    motor = next((o.X for o in formersOf(body) if o.Motor), None)
    changes = _known({"tab": on, "tab_width": width}, FORMER_FIELDS)
    _change(body, translate("UndoStep", "Building tabs"), lambda: [_write(o, FORMER_FIELDS, changes) for o in formersOf(body) if motor is None or o.X >= motor])


def setHatch(body, start, end, depth=30.0):
    """Make or change the hatch of ``body``."""
    if not formersOf(body):
        raise ValueError(translate("Fuselage", "create the formers first"))
    changes = _known({"start": start, "end": end, "depth": depth}, HATCH_FIELDS)

    def make():
        obj = hatchOf(body) or _new(body, FuselageHatch, "Hatch", HATCH_FIELDS, _defaults(HATCH_FIELDS))
        obj.Label = translate("Fuselage", "Hatch")
        _write(obj, HATCH_FIELDS, changes)

    _change(body, translate("UndoStep", "Change the hatch"), make)


def removeHatch(body):
    obj = hatchOf(body)
    if obj is None:
        raise ValueError(translate("Fuselage", "there is no hatch"))
    name = obj.Name
    _change(body, translate("UndoStep", "Delete the hatch"), lambda: body.Document.removeObject(name))


def setCanopy(body, points, width, frames=True):
    """Make or change the canopy: the line of its top on the profile ``[[x, z], ...]`` (mm, in the frame of the fuselage) and its width."""
    from . import canopy as C

    points, width = C.check(body, points, width)

    def make():
        obj = C.canopyOf(body)
        if obj is None:
            obj = body.Document.addObject("Part::FeaturePython", "Canopy")
            C.Canopy(obj, body)
            obj.Label = translate("Fuselage", "Canopy")
            if obj.ViewObject is not None:
                obj.ViewObject.Proxy = 0
                obj.ViewObject.ShapeColor = (0.45, 0.70, 0.90)
                obj.ViewObject.Transparency = 60
        obj.Points = [FreeCAD.Vector(x, 0, z) for x, z in points]
        obj.Width = width
        obj.Frames = bool(frames)

    _change(body, translate("UndoStep", "Change the canopy"), make)


def removeCanopy(body):
    from . import canopy as C

    obj = C.canopyOf(body)
    if obj is None:
        raise ValueError(translate("Fuselage", "there is no canopy"))
    name = obj.Name
    _change(body, translate("UndoStep", "Delete the canopy"), lambda: body.Document.removeObject(name))


# ---------------------------------------------------------------------- the files
def exportStructure(body, folder=None, cut_width=0.0):
    """The DXF of the formers (1:1, labelled) and the list of the parts, in ``folder``; returns the paths."""
    from freecad.AirPlaneDesign.modules.airPlaneManufacturing import dxf
    from freecad.AirPlaneDesign.modules.airPlaneManufacturing import exportParts as EP

    doc = body.Document
    method, kept = manufacturingOf(body)
    if method != "traditional":
        raise ValueError(translate("Fuselage", "the files are only made for a traditional build so far"))
    folder = folder or kept or (os.path.splitext(doc.FileName)[0] + "_parts" if doc.FileName else "")
    if not folder:
        raise ValueError(translate("Manufacturing", "save the document first, or choose an export folder"))
    if not formersOf(body):
        raise ValueError(translate("Fuselage", "create the formers first"))
    if float(cut_width) < 0:
        raise ValueError(translate("Fuselage", "the width of the cut cannot be negative"))
    made = []
    hatch = hatchOf(body)
    lower = [(obj.Label, obj.Shape.Solids, obj.X) for obj in formersOf(body)]
    if hatch is not None:
        lower += [("%s %s" % (hatch.Label, obj.Label), _built(_formerShapes, body, formerValues(obj))[1].Solids, obj.X) for obj in formersOf(body)]
    for label, found, at in lower:
        solids = sorted(found, key=lambda p: -p.BoundBox.ZMax)
        made += [(label + ("abcdefgh"[k] if len(solids) > 1 else ""), solid, round(solid.BoundBox.XLength, 1), at) for k, solid in enumerate(solids)]
    drawn = []
    for name, shape, thickness, _x in made:
        faces = [EP._flatten(f, lambda p: (p.y, p.z)) for f in EP._sides(shape, X)]
        drawn.append(("%s %g mm" % (name, thickness), [f for f in faces if f is not None], []))
    try:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "Fuselage_formers.dxf")
        with open(path, "w", encoding="ascii") as stream:
            stream.write(dxf.document(*EP.layout(drawn, float(cut_width) / 2.0)))
        listing = ["formers (%s)" % os.path.basename(path)]
        listing += ["  %s: %g mm, at %.1f mm from the nose" % (name, thickness, x) for name, _s, thickness, x in made]
        listing += ["", "stringers, to cut to length"]
        for obj in stringersOf(body):
            v = stringerValues(obj)
            size = "round %g mm" % v["diameter"] if v["section"] == "round" else "flat %g x %g mm" % (v["width"], v["thickness"])
            listing += ["  %s: %s, %s, %.0f mm" % (obj.Label, size, "rigid" if v["rigid"] else "flexible", length) for length in lengthsOf(obj)]
        text = os.path.join(folder, "Fuselage_parts.txt")
        with open(text, "w", encoding="utf-8") as stream:
            stream.write("\n".join(listing) + "\n")
    except OSError as error:
        raise ValueError(translate("Manufacturing", "the files could not be written: %s") % error)
    return [path, text]
