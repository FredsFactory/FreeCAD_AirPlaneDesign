"""The fuselage of an aircraft (roadmap 8.7.1): a loft through the sections of its stations, along X (aft), the frame of the wings (Y span, Z up). Its
placement is the nose. The stations are kept in parallel lists on the object; ``stationsOf`` / ``setStations`` read and write them as
``core.fuselage`` stations."""

__title__ = "AirPlaneDesign - fuselage"

import math

import numpy as np

import FreeCAD
import Part

from freecad.AirPlaneDesign.core import fuselage as F
from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.modules.airPlaneStructure.reuse import reuse
from freecad.AirPlaneDesign.undo import undoStep

GROUP = "Fuselage"
LISTS = (("StationX", "App::PropertyFloatList", "x"), ("StationWidth", "App::PropertyFloatList", "width"), ("StationHeight", "App::PropertyFloatList", "height"),
         ("StationZ", "App::PropertyFloatList", "z"), ("StationShape", "App::PropertyStringList", "shape"), ("StationCorner", "App::PropertyFloatList", "corner_radius"),
         ("StationOutline", "App::PropertyStringList", "outline"))
RESULTS = (("FuselageLength", "App::PropertyLength"), ("FuselageVolume", "App::PropertyVolume"), ("WettedArea", "App::PropertyArea"))
TOOLTIPS = {"StationX": "Position of each station from the nose (mm)", "StationWidth": "Width of each section (mm)", "StationHeight": "Height of each section (mm)",
            "StationZ": "Height of the centre of each section (mm)", "StationShape": "round, ellipse, rectangle or outline", "StationCorner": "Corner radius of a rectangle (mm)",
            "StationOutline": "Points of a free section", "FuselageLength": "From the first to the last station", "FuselageVolume": "Volume inside the fuselage",
            "WettedArea": "Area of the skin, without the flat ends", "Ruled": "Straight lines between the stations instead of a smooth surface"}


def _encode(outline):
    return ";".join("%r %r" % (y, z) for y, z in outline)


def _decode(text):
    return [[float(v) for v in p.split()] for p in text.split(";") if p.strip()]


def stationsOf(obj):
    """The stations of ``obj``, as ``core.fuselage`` stations."""
    columns = [list(getattr(obj, name)) for name, _kind, _key in LISTS]
    out = []
    for x, width, height, z, shape, corner, outline in zip(*columns):
        out.append(F.station(x, width, height, z, shape, corner, _decode(outline)))
    return out


def _write(obj, stations):
    for name, _kind, key in LISTS:
        setattr(obj, name, [_encode(s[key]) if key == "outline" else s[key] for s in stations])


# ---------------------------------------------------------------------- the shape
def _periodic(points):
    """A closed smooth wire through ``points``, its parameters evenly spread: with the default ones (the chord lengths), or with a rational spline,
    OpenCascade integrates the volume of the loft up to 1 % wrong."""
    curve = Part.BSplineCurve()
    curve.interpolate(Points=points, PeriodicFlag=True, Parameters=[i / len(points) for i in range(len(points) + 1)])
    return Part.Wire([curve.toShape()])


def _ellipse(width, height):
    """An ellipse through 64 points: same start (the right side) and same parameters whatever its proportions, so a loft does not twist."""
    return _periodic([FreeCAD.Vector(0, width / 2.0 * math.cos(2.0 * math.pi * i / 64), height / 2.0 * math.sin(2.0 * math.pi * i / 64)) for i in range(64)])


def _rectangle(width, height, radius):
    w, h = width / 2.0, height / 2.0
    r = min(radius, 0.99 * min(w, h))

    def v(y, z):
        return FreeCAD.Vector(0, y, z)

    if r <= 1e-6:
        return Part.makePolygon([v(w, 0), v(w, h), v(-w, h), v(-w, -h), v(w, -h), v(w, 0)])
    k = r * (1.0 - math.sqrt(2.0) / 2.0)
    edges, here = [], v(w, 0)
    for end, middle, turn in ((v(w, h - r), v(w - k, h - k), v(w - r, h)), (v(-w + r, h), v(-w + k, h - k), v(-w, h - r)),
                              (v(-w, -h + r), v(-w + k, -h + k), v(-w + r, -h)), (v(w - r, -h), v(w - k, -h + k), v(w, -h + r))):
        if here.distanceToPoint(end) > 1e-6:
            edges.append(Part.makeLine(here, end))
        edges.append(Part.Arc(end, middle, turn).toShape())
        here = turn
    edges.append(Part.makeLine(here, v(w, 0)))
    return Part.Wire(edges)


def _outline(width, height, outline):
    points = [FreeCAD.Vector(0, y * width, z * height) for y, z in outline]
    start = min(range(len(points)), key=lambda i: abs(math.atan2(points[i].z, points[i].y)))  # begin on the right side, as the other sections
    points = points[start:] + points[:start]
    if len(points) < 8:
        return Part.makePolygon(points + points[:1])
    return _periodic(points)


def section(s):
    """The section of a station: a wire in its plane, or a vertex for a point."""
    at = FreeCAD.Vector(s["x"], 0, s["z"])
    if F.isPoint(s):
        return Part.Vertex(at)
    if s["shape"] == "rectangle":
        wire = _rectangle(s["width"], s["height"], s["corner_radius"])
    elif s["shape"] == "outline":
        wire = _outline(s["width"], s["height"], s["outline"])
    else:
        wire = _ellipse(s["width"], s["height"])
    wire.translate(at)
    return wire


def _alike(sections):
    """When the sections are not made of as many edges (a rounded rectangle next to an ellipse), each one of several edges becomes one smooth
    curve: the loft through unlike sections can cross itself where they change much, and nothing can then be cut in it."""
    if len({len(s.Edges) for s in sections if s.ShapeType == "Wire"}) < 2:
        return sections
    return [_periodic(s.discretize(65)[:-1]) if s.ShapeType == "Wire" and len(s.Edges) > 1 else s for s in sections]


def spinnerOf(obj):
    """The length of the propeller spinner at the nose of the fuselage ``obj``, mm (0: none)."""
    return float(getattr(obj, "SpinnerLength", 0.0))


def _ahead(solid, x):
    """A box holding what of ``solid`` is ahead of ``x``."""
    box = solid.BoundBox
    size = 2.0 * max(box.XLength, box.YLength, box.ZLength) + 10.0
    return Part.makeBox(size, 2 * size, 2 * size, FreeCAD.Vector(x - size, -size, box.Center.z - size))


def _sound(shape):
    if not shape.isValid() or len(shape.Solids) != 1:
        raise ValueError(translate("Fuselage", "the propeller spinner cannot be taken off the nose: change its length"))
    return shape.Solids[0]


# A smooth fuselage is straight bands between many sections computed on smooth curves, not one spline surface: the booleans of OpenCascade
# fail on the latter without saying so (docs/FUSELAGE_MODELING.md). False gives the spline surface back, sound only without seats.
SMOOTH_BY_SECTIONS = True
SECTIONS_PER_BAY = 4


def _between(a, b, t, values):
    """The section at ``values``, the fraction ``t`` of the way from the station ``a`` to the station ``b``."""
    values = dict(values, width=max(values["width"], 0.0), height=max(values["height"], 0.0), corner_radius=max(values["corner_radius"], 0.0))
    if F.isPoint(a) or F.isPoint(b):
        kind = b if F.isPoint(a) else a
        return section(dict(kind, **values))
    if a["shape"] == b["shape"] and a["outline"] == b["outline"] or {a["shape"], b["shape"]} <= {"round", "ellipse"}:
        return section(dict(a, **values))
    # two kinds of section: each drawn at this size, then one point taken between the two, all around
    ends = [section(dict(s, **values)).discretize(65)[:-1] for s in (a, b)]
    return _periodic([p + (q - p) * t for p, q in zip(*ends)])


def smoothSections(stations):
    """The wires of a smooth fuselage through ``stations``."""
    out = []
    for i, t, values in F.betweenStations(stations, SECTIONS_PER_BAY):
        if t == 0.0 or t == 1.0:
            out.append(section(stations[i if t == 0.0 else i + 1]))
        else:
            out.append(_between(stations[i], stations[i + 1], t, values))
    return out


def buildShape(stations, ruled=False, spinner=0.0):
    """``(solid, wetted area)`` of the checked ``stations``, without the ``spinner`` mm of the nose; ``ValueError`` when no sound solid comes out."""
    if not ruled and SMOOTH_BY_SECTIONS:
        sections, ruled = _alike(smoothSections(stations)), True
    else:
        sections = _alike([section(s) for s in stations])
    try:
        solid = Part.makeLoft(sections, True, ruled, False, 3)
    except Part.OCCError as exc:
        raise ValueError(translate("Fuselage", "the sections cannot be joined: %s") % exc)
    if not solid.isValid() or not solid.Solids:
        raise ValueError(translate("Fuselage", "the sections do not make a solid: change the stations"))
    if solid.Volume < 0:
        solid.reverse()
    if not spinner:
        ends = sum(Part.Face(w).Area for s, w in ((stations[0], sections[0]), (stations[-1], sections[-1])) if not F.isPoint(s))
        return solid, solid.Area - ends
    start, end = stations[0]["x"], stations[-1]["x"]
    if not 0 < spinner <= (end - start) / 2.0:
        raise ValueError(translate("Fuselage", "the propeller spinner is from 0 (none) to half the length of the fuselage"))
    body = _sound(solid.cut(_ahead(solid, start + spinner)))
    flat = [f for f in body.Faces if f.BoundBox.XLength < 1e-4 and min(abs(f.BoundBox.XMin - start - spinner), abs(f.BoundBox.XMin - end)) < 1e-3]
    return body, body.Area - sum(f.Area for f in flat)


def spinnerShape(stations, ruled, spinner, diameter=0.0):
    """The solid of the propeller spinner: it turns with the propeller, so it is a body of revolution, a quarter of an ellipse ``spinner`` mm
    long turned about an axis along X through the middle of the section of the fuselage at its back. Its back has ``diameter``, or else the
    smaller of the width and height of that section."""
    solid, _wetted = buildShape(stations, ruled)
    start = stations[0]["x"]
    wires = solid.slice(FreeCAD.Vector(1, 0, 0), start + spinner)
    if not wires:
        raise ValueError(translate("Fuselage", "the fuselage has no section at the back of the propeller spinner"))
    back = max(wires, key=lambda w: w.BoundBox.YLength * w.BoundBox.ZLength).BoundBox
    radius = (diameter if diameter > 0 else min(back.YLength, back.ZLength)) / 2.0
    middle = back.Center.z
    tip, top, foot = (FreeCAD.Vector(x, 0.0, z) for x, z in ((start, middle), (start + spinner, middle + radius), (start + spinner, middle)))
    curve = Part.BezierCurve()  # rational, of degree 2: an exact quarter of an ellipse
    curve.setPoles([tip, FreeCAD.Vector(start, 0.0, middle + radius), top])
    curve.setWeight(2, math.sqrt(0.5))
    profile = Part.Face(Part.Wire([curve.toShape(), Part.makeLine(top, foot), Part.makeLine(foot, tip)]))
    return _sound(profile.revolve(tip, FreeCAD.Vector(1, 0, 0), 360))


def _addSeats(obj):
    if "Seats" not in obj.PropertiesList:
        # global: the surfaces live in frames of their own; the frames are linked too so that moving one recomputes the fuselage
        obj.addProperty("App::PropertyLinkListGlobal", "Seats", GROUP, "The surfaces whose seats are cut in the fuselage, and their frames")


def seatedSurfaces(obj):
    return [o for o in getattr(obj, "Seats", []) if "WingPanels" in o.PropertiesList]


def setSeats(obj, surfaces):
    """Cut the seats of ``surfaces`` in the fuselage (none: a whole body); part of the caller's undo step."""
    from freecad.AirPlaneDesign.modules.airPlaneWing import wingFrame as WF

    obj.Seats = list(surfaces) + [f for f in (WF.frameOf(w) for w in surfaces) if f is not None]
    obj.touch()


def _addSpinner(obj):
    if "SpinnerLength" not in obj.PropertiesList:
        obj.addProperty("App::PropertyFloat", "SpinnerLength", GROUP, "Length of the propeller spinner at the nose, not part of the fuselage (mm, 0: none)")


def spinnerDiameterOf(obj):
    return float(getattr(obj, "SpinnerDiameter", 0.0))


def _setSpinnerDiameter(obj, diameter):
    if diameter < 0:
        raise ValueError(translate("Fuselage", "the diameter of the spinner cannot be negative"))
    if "SpinnerDiameter" not in obj.PropertiesList:
        if not diameter:
            return
        obj.addProperty("App::PropertyFloat", "SpinnerDiameter", GROUP, "Diameter of the back of the propeller spinner (mm, 0: that of the fuselage there)")
    obj.SpinnerDiameter = diameter


def spinnerObjects(obj):
    return [o for o in obj.InList if type(getattr(o, "Proxy", None)).__name__ == "Spinner"]


def _syncSpinner(obj):
    """Make or remove the object of the spinner, as ``obj.SpinnerLength`` says; part of the caller's undo step."""
    found = spinnerObjects(obj)
    if not spinnerOf(obj):
        for part in found:
            obj.Document.removeObject(part.Name)
        return
    if found:
        return
    part = obj.Document.addObject("Part::FeaturePython", "Spinner")
    Spinner(part, obj)
    part.Label = translate("Fuselage", "Propeller spinner")
    if part.ViewObject is not None:
        part.ViewObject.Proxy = 0
        part.ViewObject.ShapeColor = (0.75, 0.12, 0.12)


class Spinner:
    """The propeller spinner: the nose of the loft of its fuselage, apart from it."""

    def __init__(self, obj, body):
        obj.Proxy = self
        obj.addProperty("App::PropertyLink", "Fuselage", GROUP, "The fuselage it is in front of").Fuselage = body

    def execute(self, obj):
        body = obj.Fuselage
        obj.Shape = spinnerShape(F.checkStations(stationsOf(body)), body.Ruled, spinnerOf(body), spinnerDiameterOf(body))
        obj.Placement = body.Placement

    def dumps(self):
        return None

    def loads(self, state):
        return None


def _cuts(solid, prism):
    result = solid.cut(prism)
    return result.isValid() and bool(result.Solids)


def _structure(obj):
    """The formers, stringers and spinner of the fuselage ``obj``."""
    return [o for o in obj.InList if type(getattr(o, "Proxy", None)).__name__ in ("FuselageFormer", "FuselageStringer", "Spinner", "FuselageHatch", "Canopy")]


def checkBuilt(obj):
    """Recompute inside the running undo step; ``ValueError`` with the reason when the fuselage, or its structure, cannot be built. The step
    is then to be aborted."""
    obj.Document.recompute()
    for part in [obj] + _structure(obj):
        if "Invalid" in part.State:
            raise ValueError(part.getStatusString())


def restore(obj):
    """After a refused change: the shapes of before, and no error flag left by the attempt."""
    for part in [obj] + _structure(obj):
        part.touch()
    obj.Document.recompute()


def fingerprint(shape):
    """What tells a shape from another by its geometry: the same seat made again can be written differently. The moments of inertia
    tell a seat that only turned."""
    values = [shape.Volume, shape.Area]
    for solid in shape.Solids:
        centre, inertia = solid.CenterOfMass, solid.MatrixOfInertia
        values += [centre.x, centre.y, centre.z, inertia.A11, inertia.A22, inertia.A33, inertia.A12, inertia.A13, inertia.A23]
    return tuple(float("%.7g" % v) if abs(v) > 1e-3 else 0.0 for v in values)


def _probes(stations, solid, prism, wanted=12):
    """Points both in the fuselage and in the room of a surface, where nothing may be left once its seat is cut. The fuselage is told from its
    stations (asking OpenCascade whether a point is in the loft takes a tenth of a second)."""
    a, b = solid.BoundBox, prism.BoundBox
    low = [max(a.XMin, b.XMin), max(a.YMin, b.YMin), max(a.ZMin, b.ZMin)]
    high = [min(a.XMax, b.XMax), min(a.YMax, b.YMax), min(a.ZMax, b.ZMax)]
    if any(h <= l for l, h in zip(low, high)):
        return []
    found = []
    # the fine steps are for a thin seat (a fin) or a surface that only grazes the fuselage
    for fx in (0.5, 0.3, 0.7, 0.15, 0.85):
        for fy in (0.5, 0.45, 0.55, 0.3, 0.7):
            for fz in (0.5, 0.35, 0.65, 0.2, 0.8, 0.08, 0.92):
                p = FreeCAD.Vector(*(l + (h - l) * f for l, h, f in zip(low, high, (fx, fy, fz))))
                if F.wellInside(stations, p.x, p.y, p.z) and all(prism.isInside(p + FreeCAD.Vector(0, 0, dz), 1e-6, False) for dz in (0.0, -0.5, 0.5)):
                    found.append(p)
                    if len(found) >= wanted:
                        return found
    return found


def _within(point, triangles):
    """True when ``point`` is inside the closed mesh ``triangles`` (an array of n x 3 x 3): a ray from it crosses the skin an odd number of times;
    two of three rays decide, so that one going through an edge does not."""
    first, one, two = triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    votes = 0
    for ray in ((0.0137, 0.3119, 0.9500), (0.0211, -0.9431, 0.3318), (-0.0173, 0.7071, -0.7069)):
        ray = np.array(ray)
        h = np.cross(ray, two)
        det = (one * h).sum(axis=1)
        keep = np.abs(det) > 1e-9
        offset = np.array((point.x, point.y, point.z)) - first[keep]
        u = (offset * h[keep]).sum(axis=1) / det[keep]
        q = np.cross(offset, one[keep])
        v = (q @ ray) / det[keep]
        distance = (q * two[keep]).sum(axis=1) / det[keep]
        votes += int(np.count_nonzero((u >= 0) & (v >= 0) & (u + v <= 1) & (distance > 0)) % 2)
    return votes >= 2


def seatFault(stations, solid, prisms, cut):
    """Why ``cut`` is not ``solid`` less ``prisms``, or None. OpenCascade can fail a cut and call the result valid: the index of a prism whose
    room still holds matter, or -1 when a face cannot be drawn in full."""
    triangles = []
    for face in cut.Faces:
        points, found = face.copy().tessellate(0.5)
        corners = np.array([(p.x, p.y, p.z) for p in points], dtype=float)
        mesh = corners[np.array(found, dtype=int)] if found else np.zeros((0, 3, 3))
        drawn = np.linalg.norm(np.cross(mesh[:, 1] - mesh[:, 0], mesh[:, 2] - mesh[:, 0]), axis=1).sum() / 2.0
        if face.Area > 100.0 and drawn < 0.9 * face.Area:
            return -1
        triangles.append(mesh)
    skin = np.concatenate(triangles)
    for i, prism in enumerate(prisms):
        if any(_within(p, skin) for p in _probes(stations, solid, prism)):
            return i
    return None


def computedEdges(obj):
    """For each edge of the shape of the fuselage ``obj``, True when it comes from the sections computed between the stations, not from
    a station or a cut: what the view draws lighter."""
    if obj.Ruled or not SMOOTH_BY_SECTIONS:
        return [False] * len(obj.Shape.Edges)
    sections = F.betweenStations(stationsOf(obj), SECTIONS_PER_BAY)
    xs = [values["x"] for _i, _t, values in sections]
    between = [values["x"] for _i, t, values in sections if 0.0 < t < 1.0]
    back = obj.Placement.inverse()

    def place(x):
        return next((n for n, at in enumerate(xs) if abs(x - at) < 1e-3), None)

    out = []
    for edge in obj.Shape.Edges:
        ends = [back.multVec(v.Point).x for v in edge.Vertexes]
        if edge.BoundBox.XLength < 1e-3:  # around the fuselage
            out.append(any(abs(ends[0] - x) < 1e-3 for x in between))
        else:  # along it: the joint of one band, from a section to the next
            places = [place(x) for x in ends]
            out.append(len(places) == 2 and None not in places and abs(places[0] - places[1]) == 1 and edge.Curve.TypeId == "Part::GeomLine")
    return out


def meshVolume(shape):
    """The volume of ``shape``, from its mesh. OpenCascade integrates a loft between sections of unlike kinds several percent wrong."""
    total = 0.0
    for face in shape.Faces:
        points, triangles = face.copy().tessellate(0.05)
        total += sum(points[a].dot(points[b].cross(points[c])) for a, b, c in triangles) / 6.0
    return abs(total)


def volumeOf(solid):
    """The volume of ``solid``: that of OpenCascade, or of the mesh when the two disagree."""
    exact, meshed = solid.Volume, meshVolume(solid)
    return exact if abs(exact - meshed) < 0.003 * meshed else meshed


def _seated(obj, solid):
    """``solid`` (at the origin of the fuselage) less the seats."""
    surfaces = seatedSurfaces(obj)
    if not surfaces:
        return solid
    from .assembly import seatPrisms

    back = obj.Placement.inverse().toMatrix()
    prisms = seatPrisms(obj, surfaces)
    for prism in prisms:
        prism.transformShape(back)
    key = ("seated", repr((stationsOf(obj), bool(obj.Ruled), spinnerOf(obj))), tuple(fingerprint(p) for p in prisms))
    def make():
        cut = solid.cut(prisms)
        fault = seatFault(stationsOf(obj), solid, prisms, cut) if cut.isValid() and cut.Solids else None
        if fault is not None:
            where = surfaces[fault].Label if fault >= 0 else ", ".join(w.Label for w in surfaces)
            raise ValueError(translate("Fuselage", "the seats were not cut properly (%s): move a station, or tick the straight lines between the stations") % where)
        return cut

    cut = reuse(key, make)
    if not cut.isValid() or not cut.Solids:
        blocking = [w.Label for w, prism in zip(surfaces, prisms) if not _cuts(solid, prism)]
        raise ValueError(translate("Fuselage", "the seats cannot be cut in the fuselage (%s): move the surfaces or turn the seats off")
                         % (", ".join(blocking) or ", ".join(w.Label for w in surfaces)))
    return cut.Solids[0] if len(cut.Solids) == 1 else cut


class Fuselage:
    def __init__(self, obj, stations, ruled=False):
        obj.Proxy = self
        for name, kind, _key in LISTS:
            obj.addProperty(kind, name, GROUP, TOOLTIPS[name])
        for name, kind in RESULTS:
            obj.addProperty(kind, name, GROUP, TOOLTIPS[name])
            obj.setEditorMode(name, 1)  # read only
        obj.addProperty("App::PropertyBool", "Ruled", GROUP, TOOLTIPS["Ruled"]).Ruled = ruled
        _addSeats(obj)
        _addSpinner(obj)
        _write(obj, stations)

    def onDocumentRestored(self, obj):
        _addSeats(obj)
        _addSpinner(obj)

    def execute(self, obj):
        stations = F.checkStations(stationsOf(obj))
        placement = obj.Placement
        solid, wetted = buildShape(stations, obj.Ruled, spinnerOf(obj))
        obj.Shape = _seated(obj, solid)  # length, volume and wetted area are those of the whole body
        obj.Placement = placement
        obj.FuselageLength = stations[-1]["x"] - stations[0]["x"]
        obj.FuselageVolume = volumeOf(solid)
        obj.WettedArea = wetted

    def dumps(self):
        return None

    def loads(self, state):
        return None


def isFuselage(obj):
    return type(getattr(obj, "Proxy", None)).__name__ == "Fuselage"


def fuselagesOf(plane):
    return [o for o in plane.Group if isFuselage(o)]


# ---------------------------------------------------------------------- what the aircraft gives to start from
def _mainWing(plane):
    wings = [w for w in (plane.Wings or []) if str(getattr(w, "Role", "wing")) == "wing"]
    return wings[0] if wings else None


def startingPoint(plane):
    """``(length, width, height, nose)`` of a new fuselage: the reference dimensions of the plane (decision 8.0.5) when given, else in proportion
    to the span. The nose is where the aircraft wizard had it clicked, else a quarter of the length ahead of the root of the wing."""
    span, root = 1000.0, FreeCAD.Vector(0, 0, 0)
    wing = _mainWing(plane) if plane is not None else None
    if wing is not None:
        from freecad.AirPlaneDesign.modules.airPlaneStructure.spar import distinctRibs, ribsOfWing
        from freecad.AirPlaneDesign.placement import global_placement

        ribs = distinctRibs(ribsOfWing(wing))
        if ribs:
            span = 2.0 * max(abs(r.Placement.Base.y) for r in ribs)
            root = global_placement(ribs[0]).Base
    length, width, height = 0.7 * span, 0.08 * span, 0.1 * span
    if plane is not None:
        length, width, height = (float(getattr(plane, name)) or default for name, default in
                                 (("fuselageLength", length), ("fuselageWidth", width), ("fuselageHeight", height)))
    nose = FreeCAD.Vector(root.x - 0.25 * length, 0, root.z)
    spec = None
    if plane is not None and wing is not None:
        from freecad.AirPlaneDesign.modules.airPlaneAircraft import aircraftSpec as AS

        try:
            spec = AS.loadSpec(plane)
        except AS.SpecError:
            spec = None
    if spec is not None:
        points = AS.pointsOf(spec)
        nose = FreeCAD.Vector(root.x + points["nose"][0] - points["wing"][0], 0, root.z + points["nose"][1] - points["wing"][1])
    return length, width, height, nose


def createFuselage(doc, plane=None, stations=None, ruled=False, length=None, width=None, height=None, position=None, spinner=0.0, spinner_diameter=0.0):
    """Make the fuselage of ``plane`` (or of no plane), as ONE undo step. Without ``stations``, a plain one of ``length`` x ``width`` x ``height``
    (default: ``startingPoint``). Everything is checked before anything is made (``ValueError``)."""
    if plane is not None and fuselagesOf(plane):
        raise ValueError(translate("Fuselage", "%s already has a fuselage") % plane.Label)
    default_length, default_width, default_height, nose = startingPoint(plane)
    if stations is None:
        sizes = [float(given if given is not None else default) for given, default in ((length, default_length), (width, default_width), (height, default_height))]
        if min(sizes) <= 0:
            raise ValueError(translate("Fuselage", "the length, width and height must be positive"))
        stations = F.defaultStations(*sizes)
    elif (length, width, height) != (None, None, None):
        raise ValueError(translate("Fuselage", "give the stations, or the dimensions, not both"))
    stations = F.checkStations(stations)
    buildShape(stations, ruled, float(spinner))  # refused here, nothing is made
    at = nose if position is None else FreeCAD.Vector(*[float(v) for v in position])
    with undoStep(doc, translate("UndoStep", "Create a fuselage")):
        obj = doc.addObject("Part::FeaturePython", "Fuselage")
        Fuselage(obj, stations, bool(ruled))
        obj.SpinnerLength = float(spinner)
        _setSpinnerDiameter(obj, float(spinner_diameter))
        obj.Placement = FreeCAD.Placement(at, FreeCAD.Rotation())
        if obj.ViewObject is not None:
            from .fuselageViewProvider import ViewProviderFuselage

            ViewProviderFuselage(obj.ViewObject)
        if plane is not None:
            plane.addObject(obj)
        _syncSpinner(obj)
    return obj


def setStations(obj, stations=None, ruled=None, position=None, spinner=None, spinner_diameter=None):
    """Change the stations, the kind of surface, the place of the nose or the length of the spinner, as ONE undo step; refused (``ValueError``)
    with nothing changed."""
    stations = stationsOf(obj) if stations is None else stations
    stations = F.checkStations(stations)
    ruled = bool(obj.Ruled if ruled is None else ruled)
    spinner = spinnerOf(obj) if spinner is None else float(spinner)
    buildShape(stations, ruled, spinner)
    at = None if position is None else FreeCAD.Vector(*[float(v) for v in position])
    try:
        with undoStep(obj.Document, translate("UndoStep", "Change the fuselage")):
            _write(obj, stations)
            obj.Ruled = ruled
            _addSpinner(obj)
            obj.SpinnerLength = spinner
            if spinner_diameter is not None:
                _setSpinnerDiameter(obj, float(spinner_diameter))
            _syncSpinner(obj)
            for part in spinnerObjects(obj):
                part.touch()
            if at is not None:
                obj.Placement = FreeCAD.Placement(at, obj.Placement.Rotation)
            _checkFormers(obj)
            checkBuilt(obj)  # the seats and the structure too: nothing is kept that cannot be built
    except ValueError:
        restore(obj)
        raise


def _checkFormers(obj):
    """No former left ahead of the fuselage (in the spinner)."""
    from .fuselageStructure import formersOf

    start = stationsOf(obj)[0]["x"] + spinnerOf(obj)
    ahead = [f.Label for f in formersOf(obj) if f.X < start - 1e-6]
    if ahead:
        raise ValueError(translate("Fuselage", "the propeller spinner would cover the former(s) %s: move them first") % ", ".join(ahead))


def fuselageFromOutlines(doc, plane, top, bottom, side, count=10, obj=None, spinner=None):
    """Give ``obj`` (else the fuselage of ``plane``, made when missing) the stations of the outlines of ``core.fuselage.stationsFromOutlines``,
    as ONE undo step. ``spinner``: the length of the propeller spinner read with them (None: as it is)."""
    stations, (x, z) = F.stationsFromOutlines(top, bottom, side, count, spinner or 0.0)
    if obj is None and plane is not None:
        obj = next(iter(fuselagesOf(plane)), None)
    if obj is None:
        return createFuselage(doc, plane, stations=stations, position=(x, 0.0, z), spinner=spinner or 0.0)
    setStations(obj, stations, position=(x, 0.0, z), spinner=spinner)
    return obj


def editSegments(obj, change, *arguments):
    """``change(stations, *arguments)`` (``setSegment``, ``splitSegment``, ...) applied to the fuselage, as ONE undo step."""
    setStations(obj, change(stationsOf(obj), *arguments))
