"""Control surfaces (roadmap 8.6.1, 8.6.2): an aileron, a flap, an elevator or a rudder cut out of a surface behind a hinge line.

The definition (``ControlSurface``) holds the span range, the hinge line (% of the chord at each end of the range) and the gap.
It acts on the wing through two existing chains:

* the **ribs** strictly inside the range list it in their ``Cutouts``: it takes away what is behind the hinge (``ribSection``,
  like a spar), so the lightening holes keep their margin to the cut;
* the **panels** the range runs along link it (``ControlSurfaces``): their skin is cut behind the hinge (``cutSkin``).

What is taken away is rebuilt as the moving part, three ``ControlSurfaceBody`` objects: its *skin*, its *ribs* (the rear part
of the ribs of the range and one rib at each end) and the *closing ribs* added to the wing where the range has no rib.

Half the gap is taken on each side of the hinge line; at each end the moving part stops ``Gap`` short of the wing.

**Beyond the wing** (roadmap 8.6.11): a surface that starts at the root may go on ``Below`` it, one that ends at the tip ``Above`` it
(the rudder of most aircraft reaches under the fin, or carries a balance horn over it). Each is a list of stations ``(distance, front,
rear)``: the distance beyond the end rib, then where the part starts and ends along the chord, in mm from the hinge line carried on
straight (``front`` negative = ahead of the hinge, a horn). The moving part then runs through that end: the end rib of the wing is cut
at the hinge and there is no gap nor closing rib there."""

__title__ = "FreeCAD airPlaneStructure - control surface"

import FreeCAD
import Part

from freecad.AirPlaneDesign import colors
from freecad.AirPlaneDesign.core.surface import SurfaceError
from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.modules.airPlaneRib.ribObject import thicknessOffset
from freecad.AirPlaneDesign.modules.airPlaneRib.ribProfile import requireRoot

from .reuse import reuse, state
from .spar import distinctRibs, ribsOfWing
from .view import attachView

KINDS = ("aileron", "flap", "elevator", "rudder")
PARTS = ("skin", "ribs", "closing")
TOLERANCE = 1e-6
DEFAULT_GAP = 1.0  # mm
DEFAULT_RIB = 3.0  # mm: the thickness of a closing rib when the wing has none to copy
# (start, end) in % of the span of the half-wing, hinge in % of the chord
DEFAULTS = {"aileron": (55.0, 95.0, 75.0), "flap": (5.0, 45.0, 70.0), "elevator": (8.0, 95.0, 65.0), "rudder": (8.0, 95.0, 60.0)}


class ControlSurface:
    """Proxy of the definition of an aileron or a flap."""

    def __init__(self, obj, kind, y_start, y_end, start_chord, end_chord, gap):
        obj.Proxy = self
        obj.addProperty("App::PropertyEnumeration", "Kind", "Control surface", "Aileron, flap, elevator or rudder")
        obj.Kind = list(KINDS)
        obj.Kind = kind
        obj.addProperty("App::PropertyLength", "YStart", "Control surface", "Span position where the opening starts (mm, along Y)").YStart = y_start
        obj.addProperty("App::PropertyLength", "YEnd", "Control surface", "Span position where the opening ends (mm, along Y)").YEnd = y_end
        obj.addProperty("App::PropertyFloat", "StartChord", "Control surface", "Hinge line at the start (% of the chord)").StartChord = start_chord
        obj.addProperty("App::PropertyFloat", "EndChord", "Control surface", "Hinge line at the end (% of the chord)").EndChord = end_chord
        obj.addProperty("App::PropertyLength", "Gap", "Control surface", "Gap at the hinge line and at each end (mm)").Gap = gap
        _addOutlines(obj)

    def onDocumentRestored(self, obj):
        _addOutlines(obj)

    def execute(self, obj):
        for name, _end in ENDS:
            if list(getattr(obj, name, None) or []) and not extension(obj, name):
                FreeCAD.Console.PrintWarning(translate("ControlSurface", "%s: the outline beyond the wing is ignored: the surface must reach that end of the wing and each station be (distance, front, rear)\n") % obj.Label)

    def checkValue(self, obj, prop, value):
        """What the form asks before it writes ``value`` (``ValueError``)."""
        if prop in ("Below", "Above"):
            checkExtension(value)

    def onChanged(self, obj, prop):
        doc = obj.Document
        if prop not in ("YStart", "YEnd", "Below", "Above") or doc is None or doc.Restoring or doc.Transacting:
            return
        wing = getattr(obj, "OwningWing", None)
        if wing is not None and "Gap" in obj.PropertiesList:
            from .structure import setRibCutout

            # an outline beyond an end takes the surface to that end
            if prop in ("Below", "Above") and list(getattr(obj, prop)):
                ribs = distinctRibs(ribsOfWing(wing))
                name, rib = ("YStart", ribs[0]) if prop == "Below" else ("YEnd", ribs[-1])
                if abs(float(getattr(obj, name)) - rib.Placement.Base.y) > END_TOLERANCE:
                    setattr(obj, name, rib.Placement.Base.y)

            for rib in ribsOfWing(wing):
                setRibCutout(rib, obj, self.covers(obj, rib.Placement.Base.y))
            syncPanels(wing)

    def covers(self, obj, y, tolerance=TOLERANCE):
        """True for a rib strictly inside the range: a rib at an end stays whole and closes the wing."""
        low = float(obj.YStart) + (-END_TOLERANCE if extension(obj, "Below") else tolerance)
        high = float(obj.YEnd) - (-END_TOLERANCE if extension(obj, "Above") else tolerance)
        return low < y < high

    def hingePercent(self, obj, y):
        span = float(obj.YEnd) - float(obj.YStart)
        t = 0.0 if span <= 0 else min(1.0, max(0.0, (y - float(obj.YStart)) / span))
        return obj.StartChord + (obj.EndChord - obj.StartChord) * t

    def ribSection(self, obj, rib):
        """What the rib loses, in its own frame: everything behind the hinge line (less half the gap)."""
        y = rib.Placement.Base.y
        if not self.covers(obj, y):
            return []
        chord = float(rib.Chord)
        x = self.hingePercent(obj, y) / 100.0 * chord - float(obj.Gap) / 2.0
        far = 1.02 * chord
        # as tall as the profile behind the hinge (a little more), so that the preview shows the part that goes
        heights = [v.z * chord for v in (getattr(rib, "Coordinates", None) or []) if v.x * chord >= x - 0.05 * chord]
        bottom, top = (min(heights) - 1.0, max(heights) + 1.0) if heights else (-0.3 * chord, 0.3 * chord)
        points = [FreeCAD.Vector(px, 0, pz) for px, pz in ((x, bottom), (far, bottom), (far, top), (x, top))]
        return [Part.Face(Part.makePolygon(points + points[:1]))]

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


# ---------------------------------------------------------------------- the outlines beyond the wing
ENDS = (("Below", 0), ("Above", -1))  # the property and the rib of the wing it goes beyond
END_TOLERANCE = 0.01  # mm
SAMPLES = 24  # points along each side of a section beyond the wing


def _addOutlines(obj):
    for name, tip in (("Below", "Outline below the root: stations (distance beyond the root rib, front, rear), mm from the hinge line"),
                      ("Above", "Outline above the tip: stations (distance beyond the tip rib, front, rear), mm from the hinge line")):
        if name not in obj.PropertiesList:
            obj.addProperty("App::PropertyVectorList", name, "Control surface", tip)


def checkExtension(points):
    """``points`` as ``[(distance, front, rear), ...]``; ``ValueError`` when they are not an outline."""
    out = []
    for point in points:
        values = tuple(float(v) for v in point)
        if len(values) != 3:
            raise ValueError(translate("ControlSurface", "each station of an outline is three numbers: distance, front, rear"))
        distance, front, rear = values
        if distance <= (out[-1][0] if out else 0.0) or rear <= front or rear <= 0:
            raise ValueError(translate("ControlSurface", "the distances of an outline must grow from the end of the wing, the rear behind the front and behind the hinge"))
        out.append(values)
    return out


def extension(definition, name):
    """The stations of the outline ``name`` (``Below`` or ``Above``) of ``definition``; empty when it has none, when the surface does
    not reach that end of the wing, or when they are not an outline."""
    points = list(getattr(definition, name, None) or [])
    wing = getattr(definition, "OwningWing", None)
    if not points or wing is None:
        return []
    ribs = distinctRibs(ribsOfWing(wing))
    if len(ribs) < 2:
        return []
    end, value = (ribs[0], definition.YStart) if name == "Below" else (ribs[-1], definition.YEnd)
    if abs(float(value) - end.Placement.Base.y) > END_TOLERANCE:
        return []
    try:
        return checkExtension(points)
    except ValueError:
        return []


def _profile(rib):
    """``(upper(x), lower(x))`` of the profile of ``rib``, x and the heights in mm in the frame of the rib."""
    from freecad.AirPlaneDesign.modules.airPlaneWing.wpanelObject import WingPanel

    inverse = rib.Placement.inverse()
    face = WingPanel._skinSection(rib)
    points = [inverse.multVec(p) for p in (face.Wires[0] if face.Faces else face).discretize(400)]
    segments = list(zip(points, points[1:] + points[:1]))
    low, high = min(p.x for p in points), max(p.x for p in points)

    def heights(x):
        x = min(max(x, low + 1e-6), high - 1e-6)
        found = [a.z + (b.z - a.z) * (x - a.x) / (b.x - a.x) for a, b in segments if abs(b.x - a.x) > 1e-9 and min(a.x, b.x) <= x <= max(a.x, b.x)]
        return (max(found), min(found)) if found else (0.0, 0.0)

    return lambda x: heights(x)[0], lambda x: heights(x)[1]


def _outlineSections(definition, ribs, name):
    """``(distances, section)`` of the moving part beyond the wing: the distances of its stations from the end rib (the first is 0, the rib
    itself) and ``section(distance) -> (y, wire)``, linear between two stations. None without an outline."""
    stations = extension(definition, name)
    if not stations:
        return None
    rib, side = (ribs[0], -1.0) if name == "Below" else (ribs[-1], 1.0)
    all_stations = _stations(ribs)
    y_end, chord = rib.Placement.Base.y, float(rib.Chord)
    half = float(definition.Gap) / 2.0

    def hinge(y):
        _y, placement, c = _at(all_stations, y)
        return placement.Base.x + definition.Proxy.hingePercent(definition, y) / 100.0 * c

    y0, y1 = float(definition.YStart), float(definition.YEnd)
    slope = (hinge(y1) - hinge(y0)) / (y1 - y0)  # the hinge is a straight line, carried on beyond the wing
    at_end = definition.Proxy.hingePercent(definition, y_end) / 100.0 * chord
    upper, lower = _profile(rib)
    start = at_end + half  # where the profile of the end rib is taken from
    width = chord - start
    sharp = abs(upper(chord) - lower(chord)) < 1e-3
    table = [(0.0, 0.0, chord - at_end)] + stations

    def section(distance):
        a, b = next(((a, b) for a, b in zip(table, table[1:]) if a[0] <= distance <= b[0]), (table[-2], table[-1]))
        t = (distance - a[0]) / (b[0] - a[0])
        front, rear = a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t
        y = y_end + side * distance
        _y, placement, _c = _at(all_stations, y)
        x_hinge = hinge(y_end) + slope * (y - y_end) - placement.Base.x
        x0, x1 = x_hinge + front + half, x_hinge + rear
        if x1 - x0 < 0.5:
            raise ValueError(translate("ControlSurface", "%s: a station of its outline is narrower than the gap") % definition.Label)
        scale = min(1.0, (x1 - x0) / width)  # a narrower station is thinner; a wider one (a horn) is not thicker
        us = [i / SAMPLES for i in range(SAMPLES + 1)]
        points = [(x0 + u * (x1 - x0), upper(start + u * width) * scale) for u in us]
        points += [(x0 + u * (x1 - x0), lower(start + u * width) * scale) for u in reversed(us[:-1] if sharp else us)]
        placed = [placement.multVec(FreeCAD.Vector(px, 0, pz)) for px, pz in points]
        return y, Part.makePolygon(placed + placed[:1])

    return [s[0] for s in table], section


def outlineSkin(definition, panels, ribs):
    """The moving part beyond the wing, solid or shell like the skin of the panels."""
    solid = bool(getattr(panels[0], "Solid", False))
    pieces = []
    for name, _end in ENDS:
        outline = _outlineSections(definition, ribs, name)
        if outline:
            distances, section = outline
            pieces.append(Part.makeLoft([section(d)[1] for d in distances], solid, True))
    return pieces


def outlineRibs(definition, panels, ribs):
    """A rib at each station of the outlines, towards the wing from it."""
    pieces = []
    for name, _end in ENDS:
        outline = _outlineSections(definition, ribs, name)
        if not outline:
            continue
        distances, section = outline
        thickness = _ribThickness(panels, section(0.0)[0])
        previous = 0.0
        for index, distance in enumerate(distances[1:], 1):
            if thickness <= 0:
                pieces.append(Part.Face(section(distance)[1]))
            elif distance - previous > thickness or index == len(distances) - 1:
                inner = max(distance - thickness, 0.0)
                pieces.append(Part.makeLoft([section(inner)[1], section(distance)[1]], True, True))
                previous = distance
    return pieces


# ---------------------------------------------------------------------- the volume behind the hinge
def _stations(ribs):
    """``[(y, placement, chord), ...]`` of ``ribs`` along the span."""
    return [(r.Placement.Base.y, r.Placement, float(r.Chord)) for r in distinctRibs(ribs)]


def _at(stations, y):
    """The station at span ``y``: between two ribs, or the end rib moved along the span beyond them."""
    first, last = stations[0], stations[-1]
    if y <= first[0] or y >= last[0]:
        end = first if y <= first[0] else last
        placement = FreeCAD.Placement(end[1].Base + FreeCAD.Vector(0, y - end[0], 0), end[1].Rotation)
        return y, placement, end[2]
    a, b = next((a, b) for a, b in zip(stations, stations[1:]) if a[0] <= y <= b[0])
    t = (y - a[0]) / (b[0] - a[0])
    base = a[1].Base + (b[1].Base - a[1].Base) * t
    return y, FreeCAD.Placement(base, a[1].Rotation.slerp(b[1].Rotation, t)), a[2] + (b[2] - a[2]) * t


def prism(definition, stations, y0, y1, side):
    """The solid behind the hinge line between the spans ``y0`` and ``y1``: ``side`` -1 starts half a gap ahead of the hinge
    (what the wing loses), +1 half a gap behind it (what the moving part keeps)."""
    ys = [y0] + [s[0] for s in stations if y0 + 1e-3 < s[0] < y1 - 1e-3] + [y1]
    wires = []
    for y in ys:
        _y, placement, chord = _at(stations, y)
        x = definition.Proxy.hingePercent(definition, y) / 100.0 * chord + side * float(definition.Gap) / 2.0
        far, high = 1.5 * chord, 0.5 * chord
        points = [placement.multVec(FreeCAD.Vector(px, 0, pz)) for px, pz in ((x, -high), (far, -high), (far, high), (x, high))]
        wires.append(Part.makePolygon(points + points[:1]))
    return Part.makeLoft(wires, True, True)


def cutSkin(panel, shape):
    """``shape`` (the skin of ``panel``) without what its control surfaces take away."""
    stations = _stations(panel.Ribs)
    if len(stations) < 2:
        return shape
    low, high = stations[0][0], stations[-1][0]
    for definition in getattr(panel, "ControlSurfaces", None) or []:
        y0, y1 = float(definition.YStart), float(definition.YEnd)
        if min(y1, high) - max(y0, low) <= TOLERANCE:
            continue
        # where the opening runs past the panel, the cut goes a little beyond it, to leave no sliver
        start = y0 if y0 > low + TOLERANCE else low - 1.0
        end = y1 if y1 < high - TOLERANCE else high + 1.0
        try:
            shape = shape.cut(prism(definition, stations, start, end, -1))
        except Part.OCCError as error:
            FreeCAD.Console.PrintError("%s: %s could not be cut out of the skin (%s)\n" % (panel.Label, definition.Label, error))
    return shape


# ---------------------------------------------------------------------- spars, combs and keys
MEMBERS = ("WingSpar", "WingComb", "WingKey")


def _members(wing):
    return [o for o in (getattr(wing, "StructureElements", None) or []) if type(getattr(o, "Proxy", None)).__name__ in MEMBERS]


def sideOfHinge(definition, element, ribs):
    """Where ``element`` passes the ribs of the range of ``definition``: "ahead" of the hinge, "behind" it, "across" it, or None
    when it has no section there."""
    half = float(definition.Gap) / 2.0
    sides = set()
    for rib in ribs:
        y = rib.Placement.Base.y
        if not definition.Proxy.covers(definition, y):
            continue
        x = definition.Proxy.hingePercent(definition, y) / 100.0 * float(rib.Chord)
        for face in element.Proxy.ribSection(element, rib):
            box = face.BoundBox
            sides.add("ahead" if box.XMax <= x - half + TOLERANCE else "behind" if box.XMin >= x + half - TOLERANCE else "across")
    if not sides:
        return None
    return sides.pop() if len(sides) == 1 else "across"


def splitMember(body, element, shape):
    """``shape`` (the body of a spar or a comb) interrupted at the gaps of the control surfaces it runs behind: the part
    between the gaps goes with the moving surface."""
    for definition in getattr(body, "ControlSurfaces", None) or []:
        panels = [o for o in definition.InList if "ControlSurfaces" in o.PropertiesList and "Ribs" in o.PropertiesList]
        ribs = distinctRibs([r for p in panels for r in p.Ribs])
        if len(ribs) < 2 or shape.isNull():
            continue
        side = sideOfHinge(definition, element, ribs)
        if side == "across":
            FreeCAD.Console.PrintWarning(translate("ControlSurface", "%s crosses the hinge of %s: it is left whole, move it ahead of the hinge or behind it\n") % (element.Label, definition.Label))
        if side != "behind":
            continue
        stations = _stations(ribs)
        start, end = opening(definition, ribs)
        gaps = prism(definition, stations, float(definition.YStart), float(definition.YEnd), -1)
        if end > start:
            gaps = gaps.cut(prism(definition, stations, start, end, 1))
        shape = shape.cut(gaps)
    return shape


class _Section:
    """A rib that is not an object (one added at an end of an opening), as the elements need it to give their section."""

    def __init__(self, ribs, y):
        nearest = min(ribs, key=lambda r: abs(r.Placement.Base.y - y))
        _y, self.Placement, self.Chord = _at(_stations(ribs), y)
        self.Coordinates, self.Thickness, self.Name, self.Label = nearest.Coordinates, nearest.Thickness, nearest.Name, nearest.Label
        self.Document = nearest.Document


def _passages(members, rib, low, thickness):
    """What ``members`` take out of a rib at ``rib`` (a rib or a ``_Section``): solids ``thickness`` mm thick from the span ``low``."""
    out = []
    for element in members:
        try:
            faces = element.Proxy.ribSection(element, rib)
        except Exception as error:  # noqa: BLE001 - a broken element must not break the surface
            FreeCAD.Console.PrintWarning("%s: no passage in the ribs of the control surface (%s)\n" % (element.Label, error))
            continue
        for face in faces:
            placed = face.copy()
            placed.Placement = rib.Placement.multiply(placed.Placement)
            placed.translate(FreeCAD.Vector(0, low - rib.Placement.Base.y - 1.0, 0))
            out.append(placed.extrude(FreeCAD.Vector(0, thickness + 2.0, 0)))
    return out


def _drill(shape, tools):
    return shape.cut(tools) if tools and not shape.isNull() else shape


# ---------------------------------------------------------------------- the moving part
def _extent(rib):
    """``(y_low, y_high)`` of the material of ``rib``."""
    low = rib.Placement.Base.y + thicknessOffset(rib)
    return low, low + float(rib.Thickness)


def opening(definition, ribs):
    """``(start, end)`` of the moving part along the span: the opening less the gap at each end, and less the ribs that stay
    whole there and reach into it."""
    y0, y1 = float(definition.YStart), float(definition.YEnd)
    start, end = y0, y1
    below, above = bool(extension(definition, "Below")), bool(extension(definition, "Above"))
    for rib in ribs:
        y = rib.Placement.Base.y
        low, high = _extent(rib)
        if y <= y0 + TOLERANCE and not below:
            start = max(start, high)
        if y >= y1 - TOLERANCE and not above:
            end = min(end, low)
    # the moving part runs through an end it goes beyond: no gap there
    return start if below else start + float(definition.Gap), end if above else end - float(definition.Gap)


def _uncutSkin(panel):
    """The skin of ``panel`` as it is without control surface."""
    from freecad.AirPlaneDesign.modules.airPlaneWing.panelGeometry import makeSurfaceSolid
    from freecad.AirPlaneDesign.modules.airPlaneWing.wpanelObject import WingPanel

    return makeSurfaceSolid([WingPanel._skinSection(r) for r in panel.Ribs], bool(getattr(panel, "Solid", False)))


def _fewer(points, tolerance=0.005, chord=4.0):
    """The points of a polyline worth keeping: none left out is more than ``tolerance`` mm off it, and none are more than ``chord`` mm apart."""
    kept = [False] * len(points)
    kept[0] = kept[-1] = True
    spans = [(0, len(points) - 1)]
    while spans:
        first, last = spans.pop()
        if last - first < 2:
            continue
        origin, along = points[first], points[last] - points[first]
        worst, at = tolerance, None
        for i in range(first + 1, last):
            off = points[i] - origin
            distance = off.cross(along).Length / along.Length if along.Length > 1e-9 else off.Length
            if distance > worst:
                worst, at = distance, i
        if at is None and along.Length > chord:
            at = (first + last) // 2
        if at is not None:
            kept[at] = True
            spans += [(first, at), (at, last)]
    return [p for p, keep in zip(points, kept) if keep]


def _smoothed(edge):
    """``edge``, or a smooth curve with a few poles in its place. A slice of the skin is a polyline of thousands of segments:
    every boolean against it takes seconds."""
    curve = edge.Curve
    if type(curve).__name__ != "BSplineCurve" or curve.NbPoles <= 200:
        return edge
    smooth = Part.BSplineCurve()
    smooth.approximate(Points=_fewer(edge.discretize(Deflection=0.01)), Tolerance=0.01, DegMin=3, DegMax=5)
    return smooth.toShape()


def _sectionWire(panel, y):
    """The edges of the uncut skin of ``panel`` at span ``y``, smoothed."""
    key = ("section", y, bool(getattr(panel, "Solid", False)), tuple(state(r, without=("Cutouts",)) for r in panel.Ribs))
    return reuse(key, lambda: [_smoothed(e) for w in _uncutSkin(panel).slice(FreeCAD.Vector(0, 1, 0), y) for e in w.Edges])


def _sectionSlab(panels, y, thickness):
    """The full profile of the wing at span ``y``, ``thickness`` mm thick towards +Y (a face when 0); None outside the wing."""
    for panel in panels:
        stations = _stations(panel.Ribs)
        if len(stations) < 2 or not stations[0][0] - TOLERANCE <= y <= stations[-1][0] + TOLERANCE:
            continue
        inside = min(max(y, stations[0][0] + 1e-4), stations[-1][0] - 1e-4)
        edges = _sectionWire(panel, inside)
        if not edges:
            continue
        face = Part.Face(Part.Wire(Part.__sortEdges__(edges)))
        face.translate(FreeCAD.Vector(0, y - inside, 0))
        return face.extrude(FreeCAD.Vector(0, thickness, 0)) if thickness > 0 else face
    return None


def _ribThickness(panels, y):
    for panel in panels:
        ys = [r.Placement.Base.y for r in panel.Ribs]
        if ys and min(ys) - TOLERANCE <= y <= max(ys) + TOLERANCE:
            return float(panel.RibThickness) if "RibThickness" in panel.PropertiesList else DEFAULT_RIB
    return DEFAULT_RIB


def movingSkin(definition, panels):
    ribs = distinctRibs([r for p in panels for r in p.Ribs])
    start, end = opening(definition, ribs)
    pieces = []
    for panel in panels:
        stations = _stations(panel.Ribs)
        low, high = max(start, stations[0][0]), min(end, stations[-1][0])
        if high - low <= TOLERANCE:
            continue
        piece = _uncutSkin(panel).common(prism(definition, stations, low, high, 1))
        if not piece.isNull():
            pieces.append(piece)
    return Part.makeCompound(pieces + outlineSkin(definition, panels, ribs))


def movingRibs(definition, panels, members=()):
    """The ribs of the moving part: one at each end, and what the ribs of the range have behind the hinge."""
    from freecad.AirPlaneDesign.modules.airPlaneWing.wpanelObject import WingPanel

    ribs = distinctRibs([r for p in panels for r in p.Ribs])
    stations = _stations(ribs)
    start, end = opening(definition, ribs)
    if end <= start:
        return Part.makeCompound([])
    below, above = bool(extension(definition, "Below")), bool(extension(definition, "Above"))
    # beyond an end with an outline, the rib of the wing there is part of the moving surface: the whole of its thickness
    first = min([start] + [_extent(r)[0] for r in ribs]) if below else start
    last = max([end] + [_extent(r)[1] for r in ribs]) if above else end
    behind = prism(definition, stations, first - 1e-4, last + 1e-4, 1)
    pieces, limits = [], [start, end]
    outer = (below, above)
    for index, y in enumerate((start, end)):
        if outer[index]:  # no end rib there: the part goes on, and the ribs of the wing at that end are its own
            limits[index] = -1e9 if index == 0 else 1e9
            continue
        thickness = _ribThickness(panels, y)
        slab = _sectionSlab(panels, y if index == 0 else y - thickness, thickness)
        if slab is not None:
            low = y if index == 0 else y - thickness
            pieces.append(_drill(slab.common(behind), _passages(members, _Section(ribs, low), low, thickness)))
            limits[index] = y + thickness if index == 0 else y - thickness
    for rib in ribs:
        low, high = _extent(rib)
        if definition.Proxy.covers(definition, rib.Placement.Base.y) and low >= limits[0] - TOLERANCE and high <= limits[1] + TOLERANCE:
            face = WingPanel._skinSection(rib)
            if not face.Faces:
                continue
            slab = face.extrude(FreeCAD.Vector(0, float(rib.Thickness), 0)) if float(rib.Thickness) > 0 else face.copy()
            slab.translate(FreeCAD.Vector(0, thicknessOffset(rib), 0))
            passing = [e for e in rib.Cutouts if e in members]
            pieces.append(_drill(slab.common(behind), _passages(passing, rib, low, float(rib.Thickness))))
    pieces += outlineRibs(definition, panels, ribs)
    return Part.makeCompound([p for p in pieces if not p.isNull() and (p.Solids or p.Faces)])


def closingRibs(definition, panels, members=()):
    """The ribs added to the wing at the ends of the opening where it has none: outside the opening."""
    ribs = distinctRibs([r for p in panels for r in p.Ribs])
    stations = _stations(ribs)
    pieces = []
    for y, side in ((float(definition.YStart), -1), (float(definition.YEnd), 1)):
        if extension(definition, "Below" if side < 0 else "Above"):
            continue
        thickness = _ribThickness(panels, y)
        if any(abs(r.Placement.Base.y - y) <= max(thickness, 1.0) for r in ribs):
            continue
        low, high = (y - thickness, y) if side < 0 else (y, y + thickness)
        slab = _sectionSlab(panels, low, thickness)
        if slab is None:
            continue
        ahead = slab.cut(prism(definition, stations, low - 1.0, high + 1.0, -1))
        pieces.append(_drill(ahead, _passages(members, _Section(ribs, low), low, thickness)))
    return Part.makeCompound(pieces)


class ControlSurfaceBody:
    """Proxy of one of the three solids of a control surface (``Part``: see the module text)."""

    def __init__(self, obj, definition, panels, part):
        obj.Proxy = self
        obj.addProperty("App::PropertyLink", "Control", "Control surface", "The control surface definition").Control = definition
        obj.addProperty("App::PropertyLinkList", "Panels", "Control surface", "The wing panels it runs along").Panels = panels
        obj.addProperty("App::PropertyString", "Part", "Control surface", "skin, ribs or closing (ribs of the wing)").Part = part
        obj.setEditorMode("Part", 1)

    def execute(self, obj):
        panels = [p for p in obj.Panels if getattr(p, "Ribs", None)]
        if not panels:
            obj.Shape = Part.Shape()
            return
        wing = getattr(obj.Control, "OwningWing", None)
        ribs = ribsOfWing(wing) if wing is not None else [r for p in panels for r in p.Ribs]
        members = [] if obj.Part == "skin" else list(getattr(obj, "Members", None) or [])
        build = {"skin": movingSkin, "ribs": movingRibs}.get(obj.Part, closingRibs)
        read = members + [m.Spar for m in members if getattr(m, "Spar", None) is not None]
        key = ("surface", build.__name__, state(obj.Control), tuple(state(o) for o in list(panels) + list(ribs) + read))
        obj.Shape = reuse(key, lambda: build(obj.Control, panels) if obj.Part == "skin" else build(obj.Control, panels, members))

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


# ---------------------------------------------------------------------- creation and links
def _definitions(wing):
    return [o for o in (getattr(wing, "StructureElements", None) or []) if type(getattr(o, "Proxy", None)).__name__ == "ControlSurface"]


def _runsAlong(definition, panel):
    ys = [r.Placement.Base.y for r in (getattr(panel, "Ribs", None) or [])]
    return bool(ys) and min(float(definition.YEnd), max(ys)) - max(float(definition.YStart), min(ys)) > TOLERANCE


def _setLinks(obj, name, wanted, tip):
    if name not in obj.PropertiesList:
        if not wanted:
            return
        obj.addProperty("App::PropertyLinkList", name, "Control surface", tip)
        obj.setEditorMode(name, 1)
    if list(getattr(obj, name)) != wanted:
        setattr(obj, name, wanted)


def syncPanels(wing, definitions=None):
    """Give each panel the control surfaces that run along it, and each body those panels."""
    definitions = _definitions(wing) if definitions is None else definitions
    for panel in wing.WingPanels:
        wanted = [d for d in definitions if _runsAlong(d, panel)]
        if "ControlSurfaces" not in panel.PropertiesList:
            if not wanted:
                continue
            panel.addProperty("App::PropertyLinkList", "ControlSurfaces", "WingPanel", "Ailerons and flaps cut out of the skin of this panel")
            panel.setEditorMode("ControlSurfaces", 1)
        if list(panel.ControlSurfaces) != wanted:
            panel.ControlSurfaces = wanted
    for definition in definitions:
        panels = [p for p in wing.WingPanels if _runsAlong(definition, p)]
        for body in definition.InList:
            if "Control" in body.PropertiesList and body.Control == definition:
                if list(body.Panels) != panels:
                    body.Panels = panels
                if body.Part != "skin":
                    _setLinks(body, "Members", _members(wing), "The spars, combs and keys that pass through these ribs")
    for element in _members(wing):
        for body in element.InList:
            if any(getattr(body, link, None) == element for link in ("Spar", "Comb")) and "Ribs" in body.PropertiesList:
                _setLinks(body, "ControlSurfaces", definitions, "The control surfaces that may interrupt it")


def _warnIfBent(definition, ribs):
    """A hinge must be a straight line: say when it is not one (seen from above)."""
    stations = _stations(ribs)
    inside = [s for s in stations if definition.Proxy.covers(definition, s[0])]
    points = [(y, placement.Base.x + definition.Proxy.hingePercent(definition, y) / 100.0 * chord)
              for y, placement, chord in [_at(stations, float(definition.YStart))] + inside + [_at(stations, float(definition.YEnd))]]
    (ya, xa), (yb, xb) = points[0], points[-1]
    bend = max(abs(x - (xa + (xb - xa) * (y - ya) / (yb - ya))) for y, x in points)
    if bend > 1.0:
        FreeCAD.Console.PrintWarning(
            "%s: the hinge line is not straight (%.1f mm off a straight line): a rigid surface cannot turn on it. Change its ends or end it at the change of taper.\n"
            % (definition.Label, bend))


def freeSpan(wing, length):
    """``(y_start, y_end)`` of a part of the span of ``wing`` no control surface uses, ``length`` mm long, or the longest free
    part when none is that long (``ValueError`` when even that one is too short to be worth it)."""
    ribs = distinctRibs(ribsOfWing(wing))
    low, high = ribs[0].Placement.Base.y, ribs[-1].Placement.Base.y
    between = 2 * DEFAULT_RIB  # room for the closing ribs of two neighbours
    free, start = [], low
    for other in sorted(_definitions(wing), key=lambda d: float(d.YStart)):
        free.append((start, float(other.YStart) - between))
        start = float(other.YEnd) + between
    free.append((start, high))
    for a, b in free:
        if b - a >= length:
            return a, a + length
    a, b = max(free, key=lambda part: part[1] - part[0])
    if b - a < max(length / 4.0, 4 * DEFAULT_RIB + 1):
        raise ValueError(translate("ControlSurface", "there is no free part of the span for a copy: shorten a control surface first"))
    return a, b


def makeControlSurface(wing, kind="aileron", y_start=None, y_end=None, start_chord=None, end_chord=None, gap=DEFAULT_GAP, below=None, above=None):
    """Cut an aileron or a flap out of ``wing`` between the spans ``y_start`` and ``y_end``; returns ``(definition, bodies)``.
    Everything is checked before anything is made (``ValueError``). ``below`` / ``above``: the outlines beyond the root / the tip (see the
    module text); the surface then starts / ends there when its span is not given."""
    if kind not in KINDS:
        raise ValueError("kind must be one of %s" % ", ".join(KINDS))
    requireRoot(wing)
    if any(getattr(o, "Pivot", False) for o in (getattr(wing, "StructureElements", None) or [])):
        raise ValueError(translate("ControlSurface", "%s moves as a whole: remove its pivot before cutting a control surface out of it") % wing.Label)
    ribs = distinctRibs(ribsOfWing(wing))
    if len(ribs) < 2:
        raise SurfaceError("%s needs at least two ribs" % wing.Label)
    low, high = ribs[0].Placement.Base.y, ribs[-1].Placement.Base.y
    first, last, hinge = DEFAULTS[kind]
    below, above = checkExtension(below or []), checkExtension(above or [])
    y_start = (low if below else low + (high - low) * first / 100.0) if y_start is None else float(y_start)
    y_end = (high if above else low + (high - low) * last / 100.0) if y_end is None else float(y_end)
    if (below and abs(y_start - low) > END_TOLERANCE) or (above and abs(y_end - high) > END_TOLERANCE):
        raise ValueError(translate("ControlSurface", "to go beyond the wing, the surface must reach that end of it (%.0f or %.0f mm)") % (low, high))
    start_chord = hinge if start_chord is None else float(start_chord)
    end_chord = start_chord if end_chord is None else float(end_chord)
    if not low - TOLERANCE <= y_start < y_end <= high + TOLERANCE:
        raise ValueError(translate("ControlSurface", "the control surface must lie within the span of the wing (%.0f to %.0f mm), its start before its end") % (low, high))
    if not (0 < start_chord < 100 and 0 < end_chord < 100):
        raise ValueError(translate("ControlSurface", "the hinge line must be between 0 and 100 % of the chord"))
    if gap < 0 or y_end - y_start <= 4 * max(gap, DEFAULT_RIB):
        raise ValueError(translate("ControlSurface", "the gap cannot be negative and the control surface must be longer than its ribs and gaps"))
    for other in _definitions(wing):
        if min(float(other.YEnd), y_end) - max(float(other.YStart), y_start) > TOLERANCE:
            raise ValueError(translate("ControlSurface", "%s already uses part of this span") % other.Label)

    doc = wing.Document
    name = kind.capitalize()
    definition = doc.addObject("Part::FeaturePython", name)
    attachView(definition)
    ControlSurface(definition, kind, y_start, y_end, start_chord, end_chord, gap)
    # A reverse link to the wing must not create a recompute dependency cycle.
    definition.addProperty("App::PropertyLinkHidden", "OwningWing", "Control surface", "The wing it is cut out of")
    definition.OwningWing = wing
    definition.setEditorMode("OwningWing", 2)
    definition.Below = [FreeCAD.Vector(*s) for s in below]
    definition.Above = [FreeCAD.Vector(*s) for s in above]
    from .structure import setRibCutout

    for rib in ribsOfWing(wing):
        setRibCutout(rib, definition, definition.Proxy.covers(definition, rib.Placement.Base.y))
    panels = [p for p in wing.WingPanels if _runsAlong(definition, p)]
    bodies = []
    for part, suffix in zip(PARTS, ("Skin", "Ribs", "ClosingRibs")):
        body = doc.addObject("Part::FeaturePython", name + suffix)
        attachView(body)
        ControlSurfaceBody(body, definition, panels, part)
        skin = part == "skin"
        colors.paint(getattr(body, "ViewObject", None), colors.SKIN if skin else colors.RIB, colors.SKIN_TRANSPARENCY if skin else None)
        bodies.append(body)
    syncPanels(wing, _definitions(wing) + [definition])
    _warnIfBent(definition, ribs)
    return definition, bodies
