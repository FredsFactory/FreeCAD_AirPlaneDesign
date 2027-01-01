"""Combs (peignes): a thin web, perpendicular to the ribs, that runs along the span at a
chord position; the ribs are slotted into it. Seen from the side it is a plate (thickness
``Width`` along the chord) whose bottom and top edges follow the profile (or a level
inside it) and that has one slot per rib, opening on one edge (``Side``) over
``SlotDepth`` (by default a third of the height of the web). Each rib is notched over the rest of the web, where the web passes, so the
two interlock: the rib in the slot, the web in the notch of the rib. A comb can be at the
top or at the bottom of the profile; around a square spar the usual pair is one comb
under and one over it (``makeCombsAroundSpar``).

Like the spar it is two objects (no cycle): ``WingComb`` (parameters, listed in the
``Cutouts`` of the ribs) and ``WingCombBody`` (the solid, linking the ribs)."""

__title__ = "FreeCAD airPlaneStructure - comb"

import FreeCAD
import Part

from .view import attachView
from . import combLightening
from . import orientation as OR
from .reuse import reuse, state

from freecad.AirPlaneDesign.modules.airPlaneRib.ribObject import thicknessOffset

from .spar import _mean_line_z, _z_limits, distinctRibs, ribsOfWing

SIDES = ("bottom", "top")
BESIDE = ("none", "front", "rear")
REFS = ("contour", "meanline", "upper_surface", "lower_surface")
OUTSIDE = 2.0  # mm: how far a notch goes past the profile when the web reaches the contour
DEFAULT_SLOT_FRACTION = 1.0 / 3.0  # a slot is this part of the height of the web when SlotDepth is 0 (it used to be a half)


def _addSparProperties(obj, spar=None, beside="none"):
    obj.addProperty("App::PropertyLink", "Spar", "Beside a spar", "The spar the comb stands beside (set when the comb is made beside a spar)").Spar = spar
    obj.addProperty("App::PropertyEnumeration", "BesideSpar", "Beside a spar", "none: the chord position and ChordOffset of the comb; front / rear: the comb touches the front / rear face of its spar and follows its chord position and width")
    obj.BesideSpar = list(BESIDE)
    obj.BesideSpar = beside


TRAILING = "trailing_edge"  # the orientation only a comb has: parallel to the trailing edge
DEFAULT_TRAILING_OFFSET = 10.0  # mm


def _addTrailingEdge(obj):
    """Let the comb follow the trailing edge: the fourth orientation and its distance."""
    if TRAILING not in obj.getEnumerationsOfProperty("Orientation"):
        current = obj.Orientation
        obj.Orientation = list(OR.ORIENTATIONS) + [TRAILING]
        obj.Orientation = current
    if "TrailingOffset" not in obj.PropertiesList:
        obj.addProperty("App::PropertyLength", "TrailingOffset", "Orientation", "trailing_edge: distance ahead of the trailing edge, to the middle of the web (mm)").TrailingOffset = DEFAULT_TRAILING_OFFSET


class WingComb:
    """Proxy of the ``WingComb`` definition."""

    def __init__(self, obj, y_start=0.0, y_end=100.0, chord=2.0, width=2.0, lower=("contour", 0.0),
                 upper=("contour", 0.0), slot_width=0.0, slot_depth=0.0, side="top", clearance=0.0, slot_offset=0.0,
                 orientation=None, position=0.0, root_x=0.0):
        obj.Proxy = self
        obj.addProperty("App::PropertyLength", "YStart", "Comb", "Span position where the comb starts (mm)").YStart = y_start
        obj.addProperty("App::PropertyLength", "YEnd", "Comb", "Span position where the comb ends (mm)").YEnd = y_end
        obj.addProperty("App::PropertyFloat", "ChordPosition", "Comb", "Centre of the web, % of the local chord").ChordPosition = chord
        obj.addProperty("App::PropertyFloat", "ChordPositionEnd", "Comb", "Centre of the web at the end of the span range, % of the local chord (-1 = same as the start)").ChordPositionEnd = -1.0
        obj.addProperty("App::PropertyDistance", "ChordOffset", "Comb", "Extra shift of the web along the chord, in mm (negative = towards the leading edge); a web beside a spar uses it for the gap to the spar").ChordOffset = 0.0
        obj.addProperty("App::PropertyLength", "Width", "Comb", "Thickness of the web, along the chord (mm)").Width = width
        obj.addProperty("App::PropertyEnumeration", "LowerRef", "Comb", "What the bottom edge of the web follows: the lower surface of the profile (contour), its mean line, or the upper / lower surface (offset measured upward)")
        obj.LowerRef = list(REFS)
        obj.LowerRef = lower[0]
        obj.addProperty("App::PropertyDistance", "LowerOffset", "Comb", "Bottom edge: inside the lower surface (contour, mm) or above the mean line (meanline, mm)").LowerOffset = lower[1]
        obj.addProperty("App::PropertyEnumeration", "UpperRef", "Comb", "What the top edge of the web follows: the upper surface of the profile (contour), its mean line, or the upper / lower surface (offset measured upward)")
        obj.UpperRef = list(REFS)
        obj.UpperRef = upper[0]
        obj.addProperty("App::PropertyDistance", "UpperOffset", "Comb", "Top edge: inside the upper surface (contour, mm) or above the mean line (meanline, mm)").UpperOffset = upper[1]
        obj.addProperty("App::PropertyLength", "SlotWidth", "Comb", "Width of a slot, along the span (mm); 0 = the thickness of each rib").SlotWidth = slot_width
        obj.addProperty("App::PropertyLength", "SlotOffset", "Comb", "Extra width on each side of a slot, and on each side of the notch of a rib, for the fit of the parts when they are cut (mm). Used by the 3D model only when ApplySlotOffset is on").SlotOffset = slot_offset
        obj.addProperty("App::PropertyBool", "ApplySlotOffset", "Comb", "Apply SlotOffset to the 3D model: every slot of the comb and every notch of a rib is widened by it on each side. Off: the model is the nominal one").ApplySlotOffset = False
        obj.addProperty("App::PropertyLength", "SlotDepth", "Comb", "Depth of a slot across the web (mm); 0 = a third of the web height").SlotDepth = slot_depth
        obj.addProperty("App::PropertyEnumeration", "Side", "Comb", "Edge the slots open on (the ribs are notched from the other one)")
        obj.Side = list(SIDES)
        obj.Side = side
        obj.addProperty("App::PropertyFloatList", "SplitAt", "Split", "Span positions (mm) where the comb is cut in separate parts, for a comb too long to make in one piece; empty = one piece").SplitAt = []
        obj.addProperty("App::PropertyBool", "Teeth", "Split", "Join the parts with interlocking teeth instead of a straight cut").Teeth = True
        obj.addProperty("App::PropertyInteger", "TeethCount", "Split", "Number of teeth of a joint").TeethCount = 2
        obj.addProperty("App::PropertyLength", "TeethDepth", "Split", "How far a tooth reaches along the span (mm); 0 = half of the web height").TeethDepth = 0.0
        obj.addProperty("App::PropertyLength", "Clearance", "Comb", "Extra room cut in the ribs around the web (mm)").Clearance = clearance
        _addSparProperties(obj)
        OR.addOrientationProperties(obj, None if orientation == TRAILING else orientation, position, root_x)
        _addTrailingEdge(obj)
        if orientation == TRAILING:
            obj.Orientation = TRAILING
        combLightening.addProperties(obj)

    def onDocumentRestored(self, obj):
        combLightening.addProperties(obj)  # a comb saved before the lightening holes: it keeps no hole
        if "ApplySlotOffset" not in obj.PropertiesList:  # a comb saved before the offset could be applied
            obj.addProperty("App::PropertyBool", "ApplySlotOffset", "Comb", "Apply SlotOffset to the 3D model: every slot of the comb and every notch of a rib is widened by it on each side. Off: the model is the nominal one").ApplySlotOffset = False
        if "BesideSpar" not in obj.PropertiesList:  # a comb saved before it could stand beside a spar
            _addSparProperties(obj)
        OR.addLegacyOrientation(obj)  # a comb saved before the orientation could be chosen: a % of the chord
        _addTrailingEdge(obj)  # a comb saved before it could follow the trailing edge

    def execute(self, obj):
        pass

    def covers(self, obj, y, tolerance=1e-6):
        return float(obj.YStart) - tolerance <= y <= float(obj.YEnd) + tolerance

    @staticmethod
    def sparOf(obj):
        """The spar the comb follows (it stands beside it), or ``None``."""
        spar = getattr(obj, "Spar", None)
        return spar if spar is not None and getattr(obj, "BesideSpar", "none") in ("front", "rear") else None

    def offsetOf(self, obj):
        """Shift of the web along the chord (mm): against the face of its spar, or ``ChordOffset``."""
        spar = self.sparOf(obj)
        if spar is None:
            return float(getattr(obj, "ChordOffset", 0.0))
        gap = float(spar.Width) / 2.0 + float(obj.Width) / 2.0
        return -gap if obj.BesideSpar == "front" else gap

    def chordAt(self, obj, y):
        """Chord position (%) of the strip at span ``y``."""
        spar = self.sparOf(obj)
        if spar is not None:
            return spar.Proxy.chordPosition(spar, y)
        end = obj.ChordPositionEnd
        if end < 0:
            return obj.ChordPosition
        span = float(obj.YEnd) - float(obj.YStart)
        t = 0.0 if span == 0 else min(1.0, max(0.0, (y - float(obj.YStart)) / span))
        return obj.ChordPosition + (end - obj.ChordPosition) * t

    def _frame(self, obj, rib):
        """``(x_centre, z_bottom, z_top)`` of the web in the rib's own frame."""
        chord = float(rib.Chord)
        spar = self.sparOf(obj)
        if spar is not None:
            x = spar.Proxy.localX(spar, rib) + self.offsetOf(obj)  # against its spar, wherever the spar stands
        else:
            if getattr(obj, "Orientation", "chord") == TRAILING:
                x = chord - float(obj.TrailingOffset) + self.offsetOf(obj)  # the same distance from the trailing edge on every rib
            else:
                x = OR.localX(obj, rib, self.chordAt(obj, rib.Placement.Base.y)) + self.offsetOf(obj)
        fraction = min(1.0, max(0.0, x / chord)) if chord else 0.0  # where the web really stands in the profile
        coords = rib.Coordinates
        if len(coords):
            lo, hi = _z_limits(coords, fraction)
            mean = _mean_line_z(coords, fraction)
        else:
            lo = hi = mean = 0.0
        z0 = self._edge(obj.LowerRef, float(obj.LowerOffset), lo, hi, mean, chord, lower=True)
        z1 = self._edge(obj.UpperRef, float(obj.UpperOffset), lo, hi, mean, chord, lower=False)
        return x, z0, max(z1, z0 + 1e-3)

    def leavesEnvelope(self, obj, ribs):
        """True when, on one of ``ribs``, the web is not entirely between the leading edge and the trailing edge of the wing (``WingLeadingEdge`` and ``WingTrailingEdge``:
        x = 0 and x = chord in the frame of the rib)."""
        half = float(obj.Width) / 2.0
        for rib in ribs:
            x = self._frame(obj, rib)[0]
            if x - half < -1e-6 or x + half > float(rib.Chord) + 1e-6:
                return True
        return False

    @staticmethod
    def envelope(ribs):
        """The wing between its leading edge and its trailing edge as a tall solid (the planform through the ribs, extruded far above and below): what a comb is cut by where it
        comes out of the wing. The edges are straight between two ribs, like the strip of the comb."""
        ordered = sorted(ribs, key=lambda r: r.Placement.Base.y)
        leading = [(r.Placement.Base.x, r.Placement.Base.y) for r in ordered]
        trailing = [(r.Placement.Base.x + float(r.Chord), r.Placement.Base.y) for r in ordered]
        reach = 20.0 * max(float(r.Chord) for r in ordered) + 1.0
        zs = [r.Placement.Base.z for r in ordered]
        z0, z1 = min(zs) - reach, max(zs) + reach
        points = [FreeCAD.Vector(x, y, z0) for x, y in leading + trailing[::-1]]
        return Part.Face(Part.makePolygon(points + [points[0]])).extrude(FreeCAD.Vector(0, 0, z1 - z0))

    def trimmed(self, solids, ribs):
        """``solids`` cut at the leading edge and at the trailing edge of the wing: the comb keeps its line and ends where it meets them."""
        wing = self.envelope(ribs)
        kept = []
        for solid in solids:
            kept += [part for part in solid.common(wing).Solids if part.Volume > 1e-9]
        return kept

    @staticmethod
    def _edge(ref, offset, lo, hi, mean, chord, lower):
        """Height of one edge of the web. ``contour``: the surface the edge faces, ``offset`` mm
        inside it; ``meanline`` / ``upper_surface`` / ``lower_surface``: that line, ``offset`` mm above it."""
        if ref == "contour":
            return lo * chord + offset if lower else hi * chord - offset
        base = {"meanline": mean, "upper_surface": hi, "lower_surface": lo}[ref]
        return base * chord + offset

    @staticmethod
    def slotWidth(obj, rib):
        """Width of the slot a rib sits in: ``SlotWidth``, or the rib thickness when it is 0."""
        width = float(obj.SlotWidth)
        return width if width > 0 else float(rib.Thickness)

    @staticmethod
    def fit(obj):
        """Extra width on each side of a slot and of a notch: ``SlotOffset`` when ``ApplySlotOffset`` is on,
        else 0 (the nominal model)."""
        return float(obj.SlotOffset) if getattr(obj, "ApplySlotOffset", False) else 0.0

    def cutWidth(self, obj, rib):
        """Width of the slot as it is cut in the web: the nominal ``slotWidth`` plus the fit on each side."""
        return self.slotWidth(obj, rib) + 2.0 * self.fit(obj)

    def _slot(self, obj, z0, z1):
        """Depth of the slots for a web between ``z0`` and ``z1``."""
        depth = float(obj.SlotDepth)
        height = z1 - z0
        return min(depth if depth > 0 else height * DEFAULT_SLOT_FRACTION, 0.95 * height)

    def ribSection(self, obj, rib):
        """The notch of the rib: the part of the web that is not slotted."""
        if not self.covers(obj, rib.Placement.Base.y):
            return []
        cx, z0, z1 = self._frame(obj, rib)
        depth, c = self._slot(obj, z0, z1), float(obj.Clearance)
        lo, hi = (z0 + depth, z1) if obj.Side == "bottom" else (z0, z1 - depth)
        if obj.LowerRef == "contour" and float(obj.LowerOffset) <= 0 and obj.Side == "top":
            lo -= OUTSIDE  # the web reaches the lower surface: the notch opens onto it
        if obj.UpperRef == "contour" and float(obj.UpperOffset) <= 0 and obj.Side == "bottom":
            hi += OUTSIDE
        w = float(obj.Width) / 2.0 + c + self.fit(obj)
        pts = [FreeCAD.Vector(cx - w, 0, lo - c), FreeCAD.Vector(cx + w, 0, lo - c), FreeCAD.Vector(cx + w, 0, hi + c), FreeCAD.Vector(cx - w, 0, hi + c)]
        return [Part.Face(Part.makePolygon(pts + [pts[0]]))]

    def _corners(self, obj, rib, z0, z1):
        """The four corners (global) of the strip's section between the heights ``z0`` and ``z1``."""
        cx, _b, _t = self._frame(obj, rib)
        w = float(obj.Width) / 2.0
        return [rib.Placement.multVec(FreeCAD.Vector(x, 0, z)) for x, z in ((cx - w, z0), (cx + w, z0), (cx + w, z1), (cx - w, z1))]

    def pieces(self, obj, ribs):
        """The comb as plain solids, without any boolean (cutting a slot out of a loft is
        slow): between two ribs the full strip, from one slot to the next; at each rib the
        unslotted plate that fills the slot's width, so the strip is slotted there."""
        out = []
        combLightening.forget(obj)

        def wire(points):
            return Part.makePolygon(points + [points[0]])

        def shifted(points, rib, amount):
            n = rib.Placement.Rotation.multVec(FreeCAD.Vector(0, 1, 0))
            return [p + n * amount for p in points]

        bounds = []
        for k, rib in enumerate(ribs):
            half = self.cutWidth(obj, rib) / 2.0
            centre = thicknessOffset(rib) + float(rib.Thickness) / 2.0
            start, end = centre - half, centre + half
            if k == 0:
                start, end = max(0.0, start), max(0.0, end)
            elif k == len(ribs) - 1:
                start, end = min(0.0, start), min(0.0, end)
            bounds.append((start, end))

        for k in range(len(ribs) - 1):
            # the web between two slots must not be of negative length: wide slots on close ribs would
            # give an invalid loft, so say it
            normal = ribs[k].Placement.Rotation.multVec(FreeCAD.Vector(0, 1, 0))
            distance = (ribs[k + 1].Placement.Base - ribs[k].Placement.Base).dot(normal)
            if distance + bounds[k + 1][0] - bounds[k][1] <= 1e-6:
                raise ValueError(
                    "the slots of %s and %s overlap (ribs %.2f mm apart, slots %.2f and %.2f mm wide): reduce the slot width or the slot offset"
                    % (ribs[k].Label, ribs[k + 1].Label, distance, self.cutWidth(obj, ribs[k]), self.cutWidth(obj, ribs[k + 1]))
                )

        for k, rib in enumerate(ribs):
            _cx, z0, z1 = self._frame(obj, rib)
            full = self._corners(obj, rib, z0, z1)
            depth = self._slot(obj, z0, z1)
            lo, hi = (z0 + depth, z1) if obj.Side == "bottom" else (z0, z1 - depth)
            plate = self._corners(obj, rib, lo, hi)
            start, end = bounds[k]
            if k == 0 and start > 0:
                out.append(Part.makeLoft([wire(full), wire(shifted(full, rib, start))], True, True))
            if end > start:
                out.append(Part.makeLoft([wire(shifted(plate, rib, start)), wire(shifted(plate, rib, end))], True, True))
            if k < len(ribs) - 1:
                nxt = ribs[k + 1]
                _cx2, a0, a1 = self._frame(obj, nxt)
                next_full = self._corners(obj, nxt, a0, a1)
                here, there = shifted(full, rib, end), shifted(next_full, nxt, bounds[k + 1][0])
                strip = Part.makeLoft([wire(here), wire(there)], True, True)
                out += combLightening.lightened(obj, strip, k, here, there)  # the web between two slots, with its lightening holes
            elif end < 0:
                out.append(Part.makeLoft([wire(shifted(full, rib, end)), wire(full)], True, True))
        if self.leavesEnvelope(obj, ribs):
            out = self.trimmed(out, ribs)  # the comb is cut where it meets the leading edge or the trailing edge, it is not moved
        return out

    def cuts(self, obj):
        """The span positions of the cuts, sorted, inside the comb."""
        return sorted(c for c in (obj.SplitAt or []) if float(obj.YStart) < c < float(obj.YEnd))

    def split(self, obj, solids):
        """Cut the comb at each ``SplitAt`` position. Returns the parts, left to right, each a
        list of solids. A cut is straight, or a zigzag of ``TeethCount`` teeth (``Teeth``):
        the two parts then interlock like the teeth of the drawing, and sum to the whole comb."""
        compound = Part.makeCompound(solids)
        box = compound.BoundBox
        parts = []
        rest = list(solids)
        for position in self.cuts(obj):
            across = [x.BoundBox for x in solids if x.BoundBox.YMin <= position <= x.BoundBox.YMax]
            if not across:
                continue  # nothing of the comb at that span
            z0, z1 = min(b.ZMin for b in across) - 1.0, max(b.ZMax for b in across) + 1.0
            height = z1 - z0
            depth = float(obj.TeethDepth) if float(obj.TeethDepth) > 0 else (height - 2.0) / 2.0
            count = max(1, int(obj.TeethCount))
            x0 = box.XMin - 5
            pts = [FreeCAD.Vector(x0, position, z0)]
            if obj.Teeth:
                for i in range(count):
                    pts.append(FreeCAD.Vector(x0, position + depth, z0 + (i + 0.5) * height / count))
                    pts.append(FreeCAD.Vector(x0, position, z0 + (i + 1) * height / count))
            else:
                pts.append(FreeCAD.Vector(x0, position, z1))
            far = box.YMax + 5.0 + depth
            pts += [FreeCAD.Vector(x0, far, z1), FreeCAD.Vector(x0, far, z0)]
            region = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(FreeCAD.Vector(box.XLength + 10, 0, 0))
            left, right = [], []
            reach = position + (depth if obj.Teeth else 0.0)
            for solid in rest:
                bb = solid.BoundBox
                if bb.YMax <= position + 1e-9:
                    left.append(solid)   # wholly before the cut: no boolean needed
                    continue
                if bb.YMin >= reach - 1e-9:
                    right.append(solid)  # wholly after the teeth
                    continue
                inside = solid.common(region)
                outside = solid.cut(region)
                left += [x for x in outside.Solids if x.Volume > 1e-9]
                right += [x for x in inside.Solids if x.Volume > 1e-9]
            parts.append(left)
            rest = right
        parts.append(rest)
        return parts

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
        from .controlSurface import splitMember  # here: controlSurface imports spar

        comb = obj.Comb
        ribs = distinctRibs([r for r in obj.Ribs if comb.Proxy.covers(comb, r.Placement.Base.y)])
        if len(ribs) < 2:
            obj.Shape = Part.Shape()
            return
        surfaces = list(getattr(obj, "ControlSurfaces", None) or [])
        panels = [o for d in surfaces for o in d.InList if "ControlSurfaces" in o.PropertiesList and "Ribs" in o.PropertiesList]
        read = [comb, getattr(comb, "Spar", None)] + surfaces + panels + list(obj.Ribs) + [r for p in panels for r in p.Ribs]
        key = ("comb", state(obj), tuple(state(o) for o in read))

        def make():
            solids = comb.Proxy.pieces(comb, ribs)
            if comb.Proxy.cuts(comb):
                shape = Part.makeCompound([Part.makeCompound(part) for part in comb.Proxy.split(comb, solids)])
            else:
                shape = Part.makeCompound(solids)
            return splitMember(obj, comb, shape), combLightening.records(comb)

        obj.Shape, records = reuse(key, make)
        combLightening.restore(comb, records)  # what the report of the holes reads

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def makeComb(wing, y_start=None, y_end=None, chord=2.0, width=2.0, lower=("contour", 0.0), upper=("contour", 0.0),
             slot_width=0.0, slot_depth=0.0, side="top", clearance=0.0, name="WingComb", slot_offset=0.0,
             orientation=None):
    """Create a comb on ``wing`` between two spans (the whole wing by default): the
    definition, its slotted body and ``Cutouts`` on every rib in range. ``lower`` and
    ``upper`` are ``(reference, offset)`` pairs for the bottom and top edges of the web:
    reference ``"contour"`` (the surface of the profile, offset = distance inside) or
    ``"meanline"`` (offset = height above it). Returns the definition."""
    doc = wing.Document
    position, root_x = OR.rootReference(wing, chord)  # refuses a wing without root rib, before anything is made
    ribs = ribsOfWing(wing)
    ys = [r.Placement.Base.y for r in ribs]
    comb = doc.addObject("Part::FeaturePython", name)
    attachView(comb)
    WingComb(comb, min(ys) if y_start is None else y_start, max(ys) if y_end is None else y_end, chord, width,
             lower, upper, slot_width, slot_depth, side, clearance, slot_offset, orientation, position, root_x)
    covered = [r for r in ribs if comb.Proxy.covers(comb, r.Placement.Base.y)]
    for rib in covered:
        rib.Cutouts = list(rib.Cutouts) + [comb]
    body = doc.addObject("Part::FeaturePython", name + "Body")
    attachView(body)
    WingCombBody(body, comb, covered)
    return comb


def _copyOrientation(spar, comb):
    """A comb made around or beside a spar stands where the spar stands: same orientation."""
    comb.Orientation = spar.Orientation
    comb.Position = spar.Position
    comb.RootX = spar.RootX


def sparEdges(spar):
    """The bottom and top faces of ``spar`` as comb edge references ``(ref, offset)``, following its ``ZMode``."""
    h = (float(spar.Width) if spar.Kind == "tube" else float(spar.Height)) / 2.0
    mode, off = getattr(spar, "ZMode", "meanline"), float(getattr(spar, "ZOffset", 0.0))
    if mode == "top":
        return ("upper_surface", -off - 2 * h), ("upper_surface", -off)
    if mode == "bottom":
        return ("lower_surface", off), ("lower_surface", off + 2 * h)
    centre = off if mode == "free" else 0.0
    return ("meanline", centre - h), ("meanline", centre + h)


def makeCombsAroundSpar(wing, spar, width=2.0, slot_width=0.0, clearance=0.0, name="WingComb"):
    """Two combs enclosing ``spar``: a web under it (from the lower surface up to the
    bottom of the spar, slots opening upward) and a web over it (from the top of the spar
    to the upper surface, slots opening downward). They follow the spar's chord position
    along the span and its height at the time they are made (``ZMode``). When the spar is
    flush with a surface there is no room on that side: only the other web is made and
    ``None`` stands for the missing one. Returns ``(bottom, top)``."""
    below, above = sparEdges(spar)
    common = dict(y_start=float(spar.YStart), y_end=float(spar.YEnd), chord=spar.StartChord, width=width,
                  slot_width=slot_width, clearance=clearance)
    flush_top = getattr(spar, "ZMode", "") == "top" and float(spar.ZOffset) <= 0.01
    flush_bottom = getattr(spar, "ZMode", "") == "bottom" and float(spar.ZOffset) <= 0.01
    bottom = None if flush_bottom else makeComb(wing, lower=("contour", 0.0), upper=below, side="top", name=name + "Bottom", **common)
    top = None if flush_top else makeComb(wing, lower=above, upper=("contour", 0.0), side="bottom", name=name + "Top", **common)
    for comb in (bottom, top):
        if comb is not None:
            comb.ChordPositionEnd = spar.EndChord
            _copyOrientation(spar, comb)
    return bottom, top


def makeCombBesideSpar(wing, spar, where="front", width=2.0, slot_width=0.0, clearance=0.0, side="top",
                       name=None):
    """A comb standing right beside ``spar``, in front of it (towards the leading edge) or
    behind it, as tall as the profile (from the lower to the upper surface). It follows the
    chord position of the spar along the span; the gap between the two is the half width of
    the spar plus the half thickness of the web, so they touch. ``side`` is the edge the
    slots open on (the ribs are notched from the other one). Returns the comb."""
    if where not in ("front", "rear"):
        raise ValueError("where must be 'front' or 'rear'")
    gap = float(spar.Width) / 2.0 + float(width) / 2.0
    comb = makeComb(wing, y_start=float(spar.YStart), y_end=float(spar.YEnd), chord=spar.StartChord, width=width,
                    lower=("contour", 0.0), upper=("contour", 0.0), slot_width=slot_width, side=side,
                    clearance=clearance, name=name or ("WingComb" + ("Front" if where == "front" else "Rear")))
    comb.ChordPositionEnd = spar.EndChord
    _copyOrientation(spar, comb)
    comb.ChordOffset = -gap if where == "front" else gap  # what it falls back to if the spar goes away
    comb.Spar = spar
    comb.BesideSpar = where
    return comb
