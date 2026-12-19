"""Combs (peignes): a strip along the span with one slot per rib; the ribs sit in
the slots, which locks them at their stations. The strip and the ribs interlock:
the slots of the comb open on one side (``Side``) over ``SlotDepth`` of its height,
and each rib is notched over the rest, where the strip passes.

Like the spar it is two objects (no cycle): ``WingComb`` (parameters, listed in the
``Cutouts`` of the ribs) and ``WingCombBody`` (the solid, linking the ribs)."""

__title__ = "FreeCAD airPlaneStructure - comb"

import FreeCAD
import Part

from .spar import _mean_line_z, ribsOfWing

SIDES = ("bottom", "top")


class WingComb:
    """Proxy of the ``WingComb`` definition."""

    def __init__(self, obj, y_start=0.0, y_end=100.0, chord=2.0, width=6.0, height=4.0,
                 slot_width=2.2, slot_depth=2.0, side="bottom", clearance=0.0):
        obj.Proxy = self
        obj.addProperty("App::PropertyLength", "YStart", "Comb", "Span position where the comb starts (mm)").YStart = y_start
        obj.addProperty("App::PropertyLength", "YEnd", "Comb", "Span position where the comb ends (mm)").YEnd = y_end
        obj.addProperty("App::PropertyFloat", "ChordPosition", "Comb", "Centre of the strip, % of the local chord").ChordPosition = chord
        obj.addProperty("App::PropertyLength", "Width", "Comb", "Size of the strip along the chord (mm)").Width = width
        obj.addProperty("App::PropertyLength", "Height", "Comb", "Size of the strip across the profile (mm)").Height = height
        obj.addProperty("App::PropertyLength", "SlotWidth", "Comb", "Width of a slot, along the span (mm): the rib thickness plus play").SlotWidth = slot_width
        obj.addProperty("App::PropertyLength", "SlotDepth", "Comb", "Depth of a slot across the strip (mm)").SlotDepth = slot_depth
        obj.addProperty("App::PropertyEnumeration", "Side", "Comb", "Side the slots open on (the ribs are notched on the other)")
        obj.Side = list(SIDES)
        obj.Side = side
        obj.addProperty("App::PropertyLength", "Clearance", "Comb", "Extra room cut in the ribs around the strip (mm)").Clearance = clearance

    def execute(self, obj):
        pass

    def covers(self, obj, y, tolerance=1e-6):
        return float(obj.YStart) - tolerance <= y <= float(obj.YEnd) + tolerance

    def _frame(self, obj, rib):
        """``(x_centre, z_bottom, z_top)`` of the strip in the rib's own frame."""
        chord = float(rib.Chord)
        fraction = obj.ChordPosition / 100.0
        zc = _mean_line_z(rib.Coordinates, fraction) * chord if len(rib.Coordinates) else 0.0
        h = float(obj.Height)
        return fraction * chord, zc - h / 2.0, zc + h / 2.0

    def ribSection(self, obj, rib):
        """The notch of the rib: the part of the strip that is not slotted."""
        if not self.covers(obj, rib.Placement.Base.y):
            return []
        cx, z0, z1 = self._frame(obj, rib)
        depth, c = float(obj.SlotDepth), float(obj.Clearance)
        lo, hi = (z0 + depth, z1) if obj.Side == "bottom" else (z0, z1 - depth)
        w = float(obj.Width) / 2.0 + c
        pts = [FreeCAD.Vector(cx - w, 0, lo - c), FreeCAD.Vector(cx + w, 0, lo - c), FreeCAD.Vector(cx + w, 0, hi + c), FreeCAD.Vector(cx - w, 0, hi + c)]
        return [Part.Face(Part.makePolygon(pts + [pts[0]]))]

    def stripWire(self, obj, rib):
        cx, z0, z1 = self._frame(obj, rib)
        w = float(obj.Width) / 2.0
        pts = [rib.Placement.multVec(FreeCAD.Vector(x, 0, z)) for x, z in ((cx - w, z0), (cx + w, z0), (cx + w, z1), (cx - w, z1))]
        return Part.makePolygon(pts + [pts[0]])

    def slot(self, obj, rib):
        """The slot of one rib, as a solid in global coordinates."""
        cx, z0, z1 = self._frame(obj, rib)
        depth, sw, w = float(obj.SlotDepth), float(obj.SlotWidth), float(obj.Width)
        zs = z0 if obj.Side == "bottom" else z1 - depth
        box = Part.makeBox(w + 2.0, sw, depth + 1e-3 + 0.0, FreeCAD.Vector(cx - w / 2.0 - 1.0, -sw / 2.0, zs - (1e-3 if obj.Side == "bottom" else 0.0)))
        box.Placement = rib.Placement.multiply(box.Placement)
        return box

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


class WingCombBody:
    """Proxy of the ``WingCombBody`` solid: the strip lofted through the ribs, slotted at each rib."""

    def __init__(self, obj, comb, ribs):
        obj.Proxy = self
        obj.addProperty("App::PropertyLink", "Comb", "Comb", "The comb definition").Comb = comb
        obj.addProperty("App::PropertyLinkList", "Ribs", "Comb", "The ribs the comb holds").Ribs = ribs

    def execute(self, obj):
        comb = obj.Comb
        ribs = sorted([r for r in obj.Ribs if comb.Proxy.covers(comb, r.Placement.Base.y)], key=lambda r: r.Placement.Base.y)
        if len(ribs) < 2:
            obj.Shape = Part.Shape()
            return
        strip = Part.makeLoft([comb.Proxy.stripWire(comb, r) for r in ribs], True, True)
        for rib in ribs:
            strip = strip.cut(comb.Proxy.slot(comb, rib))
        obj.Shape = strip

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def makeComb(wing, y_start=None, y_end=None, chord=2.0, width=6.0, height=4.0, slot_width=2.2,
             slot_depth=2.0, side="bottom", clearance=0.0, name="WingComb"):
    """Create a comb on ``wing`` between two spans (the whole wing by default): the
    definition, its slotted body and ``Cutouts`` on every rib in range. Returns the definition."""
    doc = wing.Document
    ribs = ribsOfWing(wing)
    ys = [r.Placement.Base.y for r in ribs]
    comb = doc.addObject("Part::FeaturePython", name)
    WingComb(comb, min(ys) if y_start is None else y_start, max(ys) if y_end is None else y_end, chord, width, height, slot_width, slot_depth, side, clearance)
    covered = [r for r in ribs if comb.Proxy.covers(comb, r.Placement.Base.y)]
    for rib in covered:
        rib.Cutouts = list(rib.Cutouts) + [comb]
    body = doc.addObject("Part::FeaturePython", name + "Body")
    WingCombBody(body, comb, covered)
    return comb
