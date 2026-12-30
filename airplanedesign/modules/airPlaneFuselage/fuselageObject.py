"""The fuselage of an aircraft (roadmap 8.7.1): a loft through the sections of its stations, along X (aft), the frame of the wings (Y span, Z up). Its
placement is the nose. The stations are kept in parallel lists on the object; ``stationsOf`` / ``setStations`` read and write them as
``core.fuselage`` stations."""

__title__ = "AirPlaneDesign - fuselage"

import math

import FreeCAD
import Part

from airplanedesign.core import fuselage as F
from airplanedesign.i18n import translate
from airplanedesign.modules.airPlaneStructure.reuse import reuse
from airplanedesign.undo import undoStep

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


def buildShape(stations, ruled=False, spinner=0.0):
    """``(solid, wetted area)`` of the checked ``stations``, without the ``spinner`` mm of the nose; ``ValueError`` when no sound solid comes out."""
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


def spinnerShape(stations, ruled, spinner):
    """The solid of the propeller spinner: a rounded nose of ``spinner`` mm that ends on the section of the fuselage there."""
    solid, _wetted = buildShape(stations, ruled)
    start, tip = stations[0]["x"], stations[0]["z"]
    wires = solid.slice(FreeCAD.Vector(1, 0, 0), start + spinner)
    if not wires:
        raise ValueError(translate("Fuselage", "the fuselage has no section at the back of the propeller spinner"))
    back = max(wires, key=lambda w: w.BoundBox.YLength * w.BoundBox.ZLength).BoundBox
    rounded = [F.station(start, 0.0, 0.0, tip)]
    for t in (0.05, 0.15, 0.3, 0.5, 0.75, 1.0):
        f = math.sqrt(1.0 - (1.0 - t) ** 2)  # a quarter of an ellipse
        rounded.append(F.station(start + t * spinner, back.YLength * f, back.ZLength * f, tip + (back.Center.z - tip) * t))
    return _sound(Part.makeLoft(_alike([section(s) for s in rounded]), True, False, False, 3))


def _addSeats(obj):
    if "Seats" not in obj.PropertiesList:
        # global: the surfaces live in frames of their own; the frames are linked too so that moving one recomputes the fuselage
        obj.addProperty("App::PropertyLinkListGlobal", "Seats", GROUP, "The surfaces whose seats are cut in the fuselage, and their frames")


def seatedSurfaces(obj):
    return [o for o in getattr(obj, "Seats", []) if "WingPanels" in o.PropertiesList]


def setSeats(obj, surfaces):
    """Cut the seats of ``surfaces`` in the fuselage (none: a whole body); part of the caller's undo step."""
    from airplanedesign.modules.airPlaneWing import wingFrame as WF

    obj.Seats = list(surfaces) + [f for f in (WF.frameOf(w) for w in surfaces) if f is not None]
    obj.touch()


def _addSpinner(obj):
    if "SpinnerLength" not in obj.PropertiesList:
        obj.addProperty("App::PropertyFloat", "SpinnerLength", GROUP, "Length of the propeller spinner at the nose, not part of the fuselage (mm, 0: none)")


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
        obj.Shape = spinnerShape(F.checkStations(stationsOf(body)), body.Ruled, spinnerOf(body))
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
    return [o for o in obj.InList if type(getattr(o, "Proxy", None)).__name__ in ("FuselageFormer", "FuselageStringer", "Spinner")]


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
    cut = reuse(key, lambda: solid.cut(prisms))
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
        obj.FuselageVolume = solid.Volume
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
        from airplanedesign.modules.airPlaneStructure.spar import distinctRibs, ribsOfWing

        ribs = distinctRibs(ribsOfWing(wing))
        if ribs:
            span = 2.0 * max(abs(r.Placement.Base.y) for r in ribs)
            root = ribs[0].getGlobalPlacement().Base
    length, width, height = 0.7 * span, 0.08 * span, 0.1 * span
    if plane is not None:
        length, width, height = (float(getattr(plane, name)) or default for name, default in
                                 (("fuselageLength", length), ("fuselageWidth", width), ("fuselageHeight", height)))
    nose = FreeCAD.Vector(root.x - 0.25 * length, 0, root.z)
    spec = None
    if plane is not None and wing is not None:
        from airplanedesign.modules.airPlaneAircraft import aircraftSpec as AS

        try:
            spec = AS.loadSpec(plane)
        except AS.SpecError:
            spec = None
    if spec is not None:
        points = AS.pointsOf(spec)
        nose = FreeCAD.Vector(root.x + points["nose"][0] - points["wing"][0], 0, root.z + points["nose"][1] - points["wing"][1])
    return length, width, height, nose


def createFuselage(doc, plane=None, stations=None, ruled=False, length=None, width=None, height=None, position=None, spinner=0.0):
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
        obj.Placement = FreeCAD.Placement(at, FreeCAD.Rotation())
        if obj.ViewObject is not None:
            from .fuselageViewProvider import ViewProviderFuselage

            ViewProviderFuselage(obj.ViewObject)
        if plane is not None:
            plane.addObject(obj)
        _syncSpinner(obj)
    return obj


def setStations(obj, stations=None, ruled=None, position=None, spinner=None):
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
            _syncSpinner(obj)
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
