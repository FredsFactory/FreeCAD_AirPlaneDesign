"""The traditional structure of a fuselage (roadmap 8.7.6): formers across it, square stringers along it notched in the formers.

The first former is the **motor former** (the firewall): what is ahead of it, the spinner of the drawing, carries no structure. The other formers
are placed where the shape of the fuselage changes and at the wing, and can be moved, added and removed. Each stringer lies flush under the skin;
its notch is open to the edge of the former. The seats cut in the fuselage (``assembly``) are cut in the formers and stringers too.

Positions are from the nose of the fuselage, mm; a former goes from its position towards the tail by its thickness."""

__title__ = "AirPlaneDesign - structure of the fuselage"

import math
import os

import FreeCAD
import Part

from airplanedesign.i18n import translate
from airplanedesign.undo import undoStep

from . import fuselageObject as FO

GROUP = "Structure"
MOTOR_THICKNESS, FORMER_THICKNESS, STRINGER_SIZE, STRINGER_COUNT = 4.0, 3.0, 5.0, 4
LEAST_FORMERS = 3  # besides the motor former
PROPERTIES = (("MotorX", "App::PropertyFloat", "Position of the motor former from the nose (mm): behind the spinner"),
              ("MotorThickness", "App::PropertyFloat", "Thickness of the motor former (mm)"),
              ("FormerX", "App::PropertyFloatList", "Positions of the other formers from the nose (mm)"),
              ("FormerThickness", "App::PropertyFloatList", "Their thickness (mm)"),
              ("StringerCount", "App::PropertyInteger", "Number of stringers around the fuselage (0 to 12)"),
              ("StringerSize", "App::PropertyFloat", "Side of the square stringers (mm)"),
              ("CutWidth", "App::PropertyFloat", "Width of the cut of the tool, added around the parts in the DXF files (mm)"),
              ("ExportFolder", "App::PropertyString", "Folder of the DXF files; empty: <document>_parts beside the document"))


def isStructure(obj):
    return type(getattr(obj, "Proxy", None)).__name__ == "FuselageStructure"


def structureOf(body):
    return next((o for o in body.Document.Objects if isStructure(o) and o.Fuselage is body), None)


def _body(body):
    """The whole loft of the fuselage (no seat), in its own frame."""
    return FO.buildShape(FO.stationsOf(body), body.Ruled)[0]


def _length(body):
    stations = FO.stationsOf(body)
    return stations[0]["x"], stations[-1]["x"]


# ---------------------------------------------------------------------- where the formers go by default
def defaultMotorX(body):
    """The first place where the section has 65 % of the largest one: about where a spinner ends."""
    stations = FO.stationsOf(body)
    sizes = [(s["x"], math.sqrt(s["width"] * s["height"])) for s in stations]
    wanted = 0.65 * max(v for _x, v in sizes)
    for (xa, a), (xb, b) in zip(sizes, sizes[1:]):
        if b >= wanted > a:
            return round(xa + (xb - xa) * (wanted - a) / (b - a), 1)
    return round(stations[0]["x"] + 1.0, 1)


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
    from airplanedesign.modules.airPlanePlans import planImages as PI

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


def check(body, motor, motor_thickness, formers, count, size):
    """``formers`` = [(x, thickness), ...] sorted by x, or ``ValueError``."""
    start, end = _length(body)
    formers = sorted((float(x), float(t)) for x, t in formers)
    if motor_thickness <= 0 or any(t <= 0 for _x, t in formers):
        raise ValueError(translate("Fuselage", "a former needs a thickness"))
    if not start < motor < end - motor_thickness:
        raise ValueError(translate("Fuselage", "the motor former must be inside the fuselage, behind the nose"))
    previous = motor + motor_thickness
    for x, t in formers:
        if x < previous - 1e-6 or x + t > end + 1e-6:
            raise ValueError(translate("Fuselage", "the former at %.1f mm overlaps another one or is not between the motor former and the tail") % x)
        previous = x + t
    if len(formers) < 1:
        raise ValueError(translate("Fuselage", "the structure needs a former behind the motor former"))
    if not 0 <= count <= 12 or (count and size <= 0):
        raise ValueError(translate("Fuselage", "0 to 12 stringers, of a positive size"))
    return formers


# ---------------------------------------------------------------------- the parts
def _sectionAt(solid, x, start, end):
    wires = solid.slice(FreeCAD.Vector(1, 0, 0), min(max(x, start + 1e-3), end - 1e-3))
    if not wires:
        raise ValueError(translate("Fuselage", "there is no section at %.1f mm") % x)
    wire = max(wires, key=lambda w: w.BoundBox.YLength * w.BoundBox.ZLength)
    wire.translate(FreeCAD.Vector(x - wire.BoundBox.XMin, 0, 0))
    return wire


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


def _square(x, point, normal, size, outside=0.0):
    """The section of a stringer at ``x``: flush under ``point``; ``outside``: how far the shape goes on outwards (the slot of a former)."""
    (py, pz), (ny, nz) = point, normal
    half = size / 2.0
    corners = [(py + ny * d - nz * s, pz + nz * d + ny * s) for d, s in ((-size, -half), (outside, -half), (outside, half), (-size, half))]
    vectors = [FreeCAD.Vector(x, y, z) for y, z in corners]
    return Part.makePolygon(vectors + vectors[:1])


class _Sections:
    """The edge of the fuselage at any position, as points (y, z)."""

    def __init__(self, solid, start, end):
        self.solid, self.start, self.end, self.known = solid, start, end, {}

    def __call__(self, x):
        if x not in self.known:
            self.known[x] = [(p.y, p.z) for p in _sectionAt(self.solid, x, self.start, self.end).discretize(361)[:-1]]
        return self.known[x]


_last = {"key": None, "parts": None}  # one build is asked several times in a row (check, recompute, description) and takes seconds


def buildParts(body, motor, motor_thickness, formers, count, size):
    """As ``_buildParts``, the last result kept."""
    from . import assembly

    seats = assembly.seatPrisms(body, FO.seatedSurfaces(body)) if FO.seatedSurfaces(body) else []
    key = repr((FO.stationsOf(body), bool(body.Ruled), tuple(body.Placement.toMatrix().A), [(p.Volume, tuple(p.BoundBox.Center)) for p in seats],
                motor, motor_thickness, list(formers), count, size))
    if _last["key"] != key:
        _last["parts"] = _buildParts(body, motor, motor_thickness, formers, count, size, seats)
        _last["key"] = key
    made, stringers = _last["parts"]
    return [(n, s.copy(), v) for n, s, v in made], [(n, s.copy(), v) for n, s, v in stringers]


def _buildParts(body, motor, motor_thickness, formers, count, size, seats):
    """``(formers, stringers)``: each a list of ``(name, shape, former thickness or stringer length)``, in the frame of the fuselage."""
    solid = _body(body)
    start, end = _length(body)
    sections = _Sections(solid, start, end)
    all_formers = [(motor, motor_thickness)] + formers
    angles = [math.pi / 4.0 + 2.0 * math.pi * k / count for k in range(count)] if count else []
    back = body.Placement.inverse().toMatrix()
    for prism in seats:
        prism.transformShape(back)

    def carve(shape, tools, least):
        out = shape.cut(tools) if tools else shape
        return [s for s in out.Solids if s.Volume > least]  # crumbs left by a seat are not parts

    stringers = []
    if angles:
        first, last = motor, formers[-1][0] + formers[-1][1]
        # the faces of the formers, then points between them: none close to another, a spline through crowded points wiggles
        xs = sorted({round(at, 3) for x, t in all_formers for at in (x, x + t) if first <= at <= last} | {round(first, 3), round(last, 3)})
        for i in range(1, 40):
            x = first + (last - first) * i / 40.0
            if all(abs(x - other) >= (last - first) / 80.0 for other in xs):
                xs.append(round(x, 3))
        xs.sort()

        def roomy(x):  # a section smaller than four stringers holds none
            ys, zs = zip(*sections(x))
            return min(max(ys) - min(ys), max(zs) - min(zs)) >= 3.0 * size

        xs = [x for x in xs if roomy(x)]
        for number, angle in enumerate(angles, 1):
            if len(xs) < 2:
                break
            wires = [_square(x, *_onEdge(sections(x), angle), size) for x in xs]
            # ruled: exactly through each section; a smooth surface through so many strays from them, out of the notches
            loft = Part.makeLoft(wires, True, True)
            if loft.Volume < 0:
                loft.reverse()
            pieces = carve(loft, seats, 5.0 * size * size)
            for k, piece in enumerate(pieces):
                stringers.append(("L%d%s" % (number, "abcdefgh"[k] if len(pieces) > 1 else ""), piece, piece.Volume / (size * size)))  # each piece its own length

    made = []
    for index, (x, t) in enumerate(all_formers):
        faces = [Part.Face(_sectionAt(solid, at, start, end)) for at in (x, x + t)]
        face = min(faces, key=lambda f: f.Area).copy()
        face.translate(FreeCAD.Vector(x - face.BoundBox.XMin, 0, 0))
        former = face.extrude(FreeCAD.Vector(t, 0, 0))
        slots = []
        for angle in angles:
            # a stringer slopes through the former: the notch, cut square, takes where it is on both faces and in the middle
            for at in (x, x + t / 2.0, x + t):
                slot = Part.Face(_square(x - 1.0, *_onEdge(sections(round(at, 3)), angle), size, outside=4.0 * size))
                slots.append(slot.extrude(FreeCAD.Vector(t + 2.0, 0, 0)))
        pieces = carve(former, slots + seats, 50.0 * t)
        if not pieces or not all(p.isValid() for p in pieces):
            raise ValueError(translate("Fuselage", "the former at %.1f mm cannot be made: move it") % x)
        name = "C0" if index == 0 else "C%d" % index
        pieces = sorted(pieces, key=lambda p: -p.BoundBox.ZMax)
        for k, piece in enumerate(pieces):
            made.append((name + ("abcdefgh"[k] if len(pieces) > 1 else ""), piece, t))
    return made, stringers


# ---------------------------------------------------------------------- the object
class FuselageStructure:
    def __init__(self, obj, body):
        obj.Proxy = self
        obj.addProperty("App::PropertyLinkGlobal", "Fuselage", GROUP, "The fuselage this is the structure of").Fuselage = body
        for name, kind, tip in PROPERTIES:
            obj.addProperty(kind, name, GROUP, tip)

    def execute(self, obj):
        body = obj.Fuselage
        if body is None:
            raise ValueError(translate("Fuselage", "the fuselage of this structure is gone"))
        formers = check(body, obj.MotorX, obj.MotorThickness, zip(obj.FormerX, obj.FormerThickness), obj.StringerCount, obj.StringerSize)
        made, stringers = buildParts(body, obj.MotorX, obj.MotorThickness, formers, obj.StringerCount, obj.StringerSize)
        obj.Shape = Part.makeCompound([shape for _n, shape, _v in made + stringers])
        obj.Placement = body.Placement

    def dumps(self):
        return None

    def loads(self, state):
        return None


def parts(obj):
    """``(formers, stringers)`` of the structure ``obj`` as ``buildParts``."""
    formers = check(obj.Fuselage, obj.MotorX, obj.MotorThickness, zip(obj.FormerX, obj.FormerThickness), obj.StringerCount, obj.StringerSize)
    return buildParts(obj.Fuselage, obj.MotorX, obj.MotorThickness, formers, obj.StringerCount, obj.StringerSize)


def settingsOf(obj):
    return {"motor": float(obj.MotorX), "motor_thickness": float(obj.MotorThickness), "formers": [[x, t] for x, t in zip(obj.FormerX, obj.FormerThickness)],
            "stringers": int(obj.StringerCount), "stringer_size": float(obj.StringerSize), "cut_width": float(obj.CutWidth)}


def _settings(body, current, changes):
    """``current`` changed by ``changes`` and checked. A former given as a position alone takes the usual thickness."""
    values = dict(current)
    unknown = sorted(set(changes) - set(values))
    if unknown:
        raise ValueError("unknown setting(s) %s; known: %s" % (", ".join(unknown), ", ".join(values)))
    values.update(changes)
    formers = [[float(f), FORMER_THICKNESS] if isinstance(f, (int, float)) else [float(f[0]), float(f[1])] for f in values["formers"]]
    values["formers"] = [list(f) for f in check(body, float(values["motor"]), float(values["motor_thickness"]), formers, int(values["stringers"]), float(values["stringer_size"]))]
    if float(values["cut_width"]) < 0:
        raise ValueError(translate("Fuselage", "the width of the cut cannot be negative"))
    return values


def _write(obj, values):
    obj.MotorX, obj.MotorThickness = float(values["motor"]), float(values["motor_thickness"])
    obj.FormerX = [x for x, _t in values["formers"]]
    obj.FormerThickness = [t for _x, t in values["formers"]]
    obj.StringerCount, obj.StringerSize, obj.CutWidth = int(values["stringers"]), float(values["stringer_size"]), float(values["cut_width"])


def createStructure(body, **settings):
    """Make the structure of the fuselage ``body`` as ONE undo step (``ValueError``: nothing made). See ``settingsOf`` for the settings."""
    from airplanedesign.modules.airPlanePlans import planImages as PI

    if structureOf(body) is not None:
        raise ValueError(translate("Fuselage", "%s already has a structure") % body.Label)
    motor = float(settings.get("motor", defaultMotorX(body)))
    current = {"motor": motor, "motor_thickness": MOTOR_THICKNESS, "formers": None, "stringers": STRINGER_COUNT, "stringer_size": STRINGER_SIZE, "cut_width": 0.0}
    if "formers" not in settings:
        current["formers"] = defaultFormers(body, motor)
    values = _settings(body, current, settings)
    buildParts(body, values["motor"], values["motor_thickness"], [tuple(f) for f in values["formers"]], values["stringers"], values["stringer_size"])
    plane = PI.planeOf(body)
    with undoStep(body.Document, translate("UndoStep", "Create the fuselage structure")):
        obj = body.Document.addObject("Part::FeaturePython", "FuselageStructure")
        FuselageStructure(obj, body)
        _write(obj, values)
        if obj.ViewObject is not None:
            from .fuselageViewProvider import ViewProviderStructure

            ViewProviderStructure(obj.ViewObject)
            body.ViewObject.Transparency = 80  # the structure is inside
        if plane is not None:
            plane.addObject(obj)
    return obj


def setStructure(obj, **changes):
    """Change settings of the structure ``obj`` as ONE undo step; refused (``ValueError``) with nothing changed."""
    values = _settings(obj.Fuselage, settingsOf(obj), changes)
    buildParts(obj.Fuselage, values["motor"], values["motor_thickness"], [tuple(f) for f in values["formers"]], values["stringers"], values["stringer_size"])
    with undoStep(obj.Document, translate("UndoStep", "Change the fuselage structure")):
        _write(obj, values)


def exportStructure(obj, folder=None):
    """The DXF of the formers (1:1, labelled) and the list of the parts, in ``folder``; returns the paths."""
    from airplanedesign.modules.airPlaneManufacturing import dxf
    from airplanedesign.modules.airPlaneManufacturing import exportParts as EP

    folder = folder or obj.ExportFolder or (os.path.splitext(obj.Document.FileName)[0] + "_parts" if obj.Document.FileName else "")
    if not folder:
        raise ValueError(translate("Manufacturing", "save the document first, or choose an export folder"))
    made, stringers = parts(obj)
    X = FreeCAD.Vector(1, 0, 0)
    drawn = []
    for name, shape, thickness in made:
        faces = [EP._flatten(f, lambda p: (p.y, p.z)) for f in EP._sides(shape, X)]
        drawn.append(("%s %g mm" % (name, thickness), [f for f in faces if f is not None], []))
    try:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "Fuselage_formers.dxf")
        with open(path, "w", encoding="ascii") as stream:
            stream.write(dxf.document(*EP.layout(drawn, float(obj.CutWidth) / 2.0)))
        listing = ["formers (%s)" % os.path.basename(path)]
        listing += ["  %s: %g mm, at %.1f mm from the nose" % (n, t, s.BoundBox.XMin) for n, s, t in made]
        listing += ["", "stringers %g x %g mm, to cut to length" % (obj.StringerSize, obj.StringerSize)]
        listing += ["  %s: %.0f mm" % (n, length) for n, _s, length in stringers]
        text = os.path.join(folder, "Fuselage_parts.txt")
        with open(text, "w", encoding="utf-8") as stream:
            stream.write("\n".join(listing) + "\n")
    except OSError as error:
        raise ValueError(translate("Manufacturing", "the files could not be written: %s") % error)
    return [path, text]
