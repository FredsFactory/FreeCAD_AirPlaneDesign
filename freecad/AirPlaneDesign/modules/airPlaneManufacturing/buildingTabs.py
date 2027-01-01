"""Building tabs (roadmap 8.6.5): to build a surface the traditional way on a flat board, each rib gets small legs under it, whose feet all
lie in the plane of the board of its panel. The ribs then stand at the incidence, twist and dihedral of the model; the tabs are cut off at
their top, which follows the lower surface of the profile.

The board of a panel contains the chord direction of the wing (X) and the line from the root of the panel to its tip, so that the panel is
built flat on it. It is below the ribs, ``TabHeight`` under the lowest tab. The ribs themselves are not changed: the tabs are a separate object,
``BuildingTabs``, one per surface (a junction rib has tabs for both panels, which are built on their own boards)."""

__title__ = "AirPlaneDesign - building tabs"

import FreeCAD
import Part

from freecad.AirPlaneDesign import colors
from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.modules.airPlaneRib.ribObject import thicknessOffset
from freecad.AirPlaneDesign.modules.airPlaneStructure.spar import _z_limits, distinctRibs
from freecad.AirPlaneDesign.modules.airPlaneStructure.view import attachView
from freecad.AirPlaneDesign.undo import undoStep

from . import manufacturing as MF

SAMPLES = 12  # points of the lower surface along a tab


def positions(wing):
    """The positions of the middle of the tabs, % of the chord: ``TabCount`` of them from ``TabFirst`` to ``TabLast``."""
    count, first, last = int(wing.TabCount), float(wing.TabFirst), float(wing.TabLast)
    if count < 1:
        raise ValueError(translate("Manufacturing", "there must be at least one tab per rib"))
    if not 0.0 <= first <= last <= 100.0:
        raise ValueError(translate("Manufacturing", "the tabs must stand between 0 and 100 % of the chord, the first one ahead of the last"))
    if float(wing.TabWidth) <= 0 or float(wing.TabHeight) <= 0:
        raise ValueError(translate("Manufacturing", "the width and the height of the tabs must be more than zero"))
    return [first] if count == 1 else [first + (last - first) * i / (count - 1) for i in range(count)]


def boardNormal(ribs):
    """The unit normal of the board of the panel of ``ribs`` (sorted along the span), upwards."""
    span = ribs[-1].Placement.Base - ribs[0].Placement.Base
    normal = FreeCAD.Vector(0, -span.z, span.y)
    if normal.Length < 1e-9:
        normal = FreeCAD.Vector(0, 0, 1)
    normal.normalize()
    return normal


def _lower(rib, width, percent):
    """The points (local x, z) of the lower surface above a tab ``width`` mm wide centred at ``percent`` of the chord of ``rib``."""
    chord = float(rib.Chord)
    middle = percent / 100.0 * chord
    x0, x1 = max(0.0, middle - width / 2.0), min(chord, middle + width / 2.0)
    xs = [x0 + (x1 - x0) * i / SAMPLES for i in range(SAMPLES + 1)]
    return [(x, _z_limits(rib.Coordinates, x / chord)[0] * chord) for x in xs]


def _global(rib, x, z, dy):
    return rib.Placement.multVec(FreeCAD.Vector(x, 0, z)) + FreeCAD.Vector(0, dy, 0)


def panelTabs(wing, panel):
    """``(normal, level, [tab shapes], [mark wires], board wire)`` of ``panel``: every foot is in the plane ``normal . p = level``."""
    ribs = distinctRibs(panel.Ribs)
    if len(ribs) < 2:
        return None
    where, width, height = positions(wing), float(wing.TabWidth), float(wing.TabHeight)
    normal = boardNormal(ribs)
    tops = []  # (rib, [(x, z)], offsets along the span of the two faces)
    for rib in ribs:
        if not len(rib.Coordinates):
            continue
        offset, thickness = thicknessOffset(rib), float(rib.Thickness)
        faces = (offset, offset + thickness) if thickness > 0 else (0.0,)
        tops += [(rib, _lower(rib, width, percent), faces) for percent in where]
    if not tops:
        return None
    level = min(normal.dot(_global(rib, x, z, dy)) for rib, points, faces in tops for x, z in points for dy in faces) - height
    tabs, marks, feet = [], [], []
    for rib, points, faces in tops:
        wires = []
        across = normal.dot(rib.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1)))
        along = normal.dot(rib.Placement.Rotation.multVec(FreeCAD.Vector(1, 0, 0)))
        for dy in faces:
            start = normal.dot(_global(rib, 0, 0, dy))
            # the foot: the points of the plane of the rib face that are in the board
            foot = [_global(rib, x, (level - start - x * along) / across, dy) for x in (points[0][0], points[-1][0])]
            top = [_global(rib, x, z, dy) for x, z in points]
            outline = [foot[0], foot[1]] + top[::-1]
            wires.append(Part.makePolygon(outline + outline[:1]))
            feet += foot
        tabs.append(Part.makeLoft(wires, True, True) if len(wires) > 1 else Part.Face(wires[0]))
        marks.append(Part.makePolygon([_global(rib, x, z, faces[0]) for x, z in points]))
    xs, ys = [p.x for p in feet], [p.y for p in feet]
    corners = []
    for x, y in ((min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))):
        corners.append(FreeCAD.Vector(x, y, (level - normal.y * y) / normal.z))
    return normal, level, tabs, marks, Part.makePolygon(corners + corners[:1])


class BuildingTabs:
    """Proxy of the ``BuildingTabs`` object of a surface: for each panel a compound of its tabs, their cut marks and the outline of its board."""

    def __init__(self, obj, wing):
        obj.Proxy = self
        obj.addProperty("App::PropertyLink", "Surface", "Manufacturing", "The surface the tabs hold on the board").Surface = wing
        obj.setEditorMode("Surface", 1)

    def execute(self, obj):
        wing = obj.Surface
        parts = []
        try:
            for panel in wing.WingPanels:
                made = panelTabs(wing, panel)
                if made is not None:
                    _normal, _level, tabs, marks, board = made
                    parts.append(Part.makeCompound(tabs + marks + [board]))
        except ValueError as error:
            FreeCAD.Console.PrintError("%s: %s\n" % (obj.Label, error))
            obj.Shape = Part.Shape()
            return
        obj.Shape = Part.makeCompound(parts)

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def tabsOf(wing):
    """The ``BuildingTabs`` object of ``wing``, or None."""
    return next((o for o in wing.InList if type(getattr(o, "Proxy", None)).__name__ == "BuildingTabs" and o.Surface == wing), None)


def makeTabs(wing):
    """Make the building tabs of ``wing`` (one undo step), or remake them; returns the object. ``ValueError`` when the settings are wrong."""
    from freecad.AirPlaneDesign.modules.airPlaneWing.wingFrame import syncFrame

    if MF.method(wing) != "traditional":
        raise ValueError(translate("Manufacturing", "building tabs are for the traditional build"))
    positions(wing)
    doc = wing.Document
    with undoStep(doc, translate("Manufacturing", "Building tabs")):
        obj = tabsOf(wing)
        if obj is None:
            obj = doc.addObject("Part::FeaturePython", "BuildingTabs")
            BuildingTabs(obj, wing)
            attachView(obj)
            if getattr(obj, "ViewObject", None) is not None:
                obj.ViewObject.ShapeColor = colors.TABS
            syncFrame(wing)  # in the frame of the surface, if it has one
        else:
            obj.touch()
        doc.recompute()
    return obj


def removeTabs(wing):
    obj = tabsOf(wing)
    if obj is not None:
        with undoStep(wing.Document, translate("Manufacturing", "Remove the building tabs")):
            wing.Document.removeObject(obj.Name)
            wing.Document.recompute()
