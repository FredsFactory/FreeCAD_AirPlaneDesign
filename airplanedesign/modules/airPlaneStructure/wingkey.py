"""The wing key (clé d'aile): the rod that joins the two half-wings, with the sleeve
it is fixed in. It runs along the span from the root, straight (perpendicular to
the root rib seen from above), inclined like the leading edge, or following a fixed percentage of the local chord (``Orientation``).
It rises with the dihedral of the wing path of the panel it starts in, and cuts a
hole along that axis in every rib it crosses (sleeve diameter where the sleeve is, rod
diameter beyond), and has its own solid. It links no rib: the ribs list it in
``Cutouts`` and ask it for their hole, so there is no dependency cycle."""

__title__ = "FreeCAD airPlaneStructure - wing key"

import FreeCAD
import Part

from .view import attachKeyView


KEY_ORIENTATIONS = ("perpendicular", "leading_edge", "chord")
DEFAULT_KEY_ORIENTATION = "chord"  # what a new key gets (roadmap: structure defaults)
DEFAULT_KEY_DIAMETER = 5.0  # mm


def _addOrientation(obj, orientation="perpendicular", slope=0.0, chord_position=30.0):
    obj.addProperty("App::PropertyEnumeration", "Orientation", "WingKey", "perpendicular: straight along the span, perpendicular to the root rib; leading_edge: inclined like the leading edge (SlopeX); chord: a straight line through the same percentage of the local chord at the root and at the end of the key (ChordPosition)")
    obj.Orientation = list(KEY_ORIENTATIONS)
    obj.Orientation = orientation
    obj.addProperty("App::PropertyFloat", "SlopeX", "WingKey", "leading_edge: shift of the key in X per mm of span (the slope of the leading edge at the root)").SlopeX = slope
    _addChordPosition(obj, chord_position)


def _addChordPosition(obj, chord_position=30.0):
    obj.addProperty("App::PropertyFloat", "ChordPosition", "WingKey", "chord: position of the axis of the key along the chord, in percent of the local chord (the root chord at the root of the key)").ChordPosition = chord_position


class WingKey:
    """Proxy of the ``WingKey`` object."""

    def __init__(self, obj, x=0.0, z=0.0, y_start=0.0, length=300.0, diameter=DEFAULT_KEY_DIAMETER,
                 sleeve_length=100.0, sleeve_diameter=7.0, clearance=0.2, orientation="perpendicular", slope=0.0, chord_position=30.0):
        obj.Proxy = self
        for name, value, doc in (
            ("X", x, "Axis of the key: position along the chord (global X, mm)"),
            ("Z", z, "Axis of the key: height (global Z, mm)"),
            ("YStart", y_start, "Span position of the root end of the key (mm)"),
            ("Length", length, "Length of the key along the span (mm)"),
            ("Diameter", diameter, "Diameter of the rod (mm)"),
            ("SleeveLength", sleeve_length, "Length of the sleeve from the root end (mm, 0 = no sleeve)"),
            ("SleeveDiameter", sleeve_diameter, "Outer diameter of the sleeve (mm)"),
            ("Clearance", clearance, "Extra radius cut in the ribs around the key (mm)"),
        ):
            obj.addProperty("App::PropertyLength", name, "WingKey", doc)
            setattr(obj, name, value)
        _addOrientation(obj, orientation, slope, chord_position)

    def onDocumentRestored(self, obj):
        if "Orientation" not in obj.PropertiesList:  # a key saved before the orientation could be chosen: straight
            _addOrientation(obj)
        elif "ChordPosition" not in obj.PropertiesList:  # saved before the chord orientation existed
            _addChordPosition(obj)

    @staticmethod
    def axisOf(obj):
        """``(unit direction, factor)``: the direction of the key and the length along it that
        makes ``Length`` the extent along the span (Y)."""
        mode = getattr(obj, "Orientation", "perpendicular")
        slope = float(getattr(obj, "SlopeX", 0.0)) if mode == "leading_edge" else ((WingKey.chordLine(obj) or (0.0, 0.0))[1] if mode == "chord" else 0.0)
        rise = WingKey.rise(obj)
        factor = (1.0 + slope * slope + rise * rise) ** 0.5
        return FreeCAD.Vector(slope / factor, 1.0 / factor, rise / factor), factor

    @staticmethod
    def coveredRibs(obj):
        """The ribs the key crosses, from the root (they list the key in their ``Cutouts``, so they are its ``InList``)."""
        return sorted((o for o in obj.InList if type(getattr(o, "Proxy", None)).__name__ == "WingRib" and obj.Proxy.covers(obj, o.Placement.Base.y)),
                      key=lambda r: r.Placement.Base.y)

    @staticmethod
    def rise(obj):
        """Height gained per mm of span by the wing path where the key starts: the ribs stand on it, and the first two
        stations the key crosses give the direction of its panel (a rod is straight, it cannot follow the next one)."""
        ribs = WingKey.coveredRibs(obj)
        for rib in ribs[1:]:
            span = rib.Placement.Base.y - ribs[0].Placement.Base.y
            if span > 1e-6:
                return (rib.Placement.Base.z - ribs[0].Placement.Base.z) / span
        return 0.0

    @staticmethod
    def chordLine(obj):
        """``(x at the root end of the key, shift in X per mm of span)`` of the straight line through ``ChordPosition``
        percent of the chord of the first and of the last rib the key crosses. ``None`` with fewer than two ribs."""
        ribs = WingKey.coveredRibs(obj)
        if len(ribs) < 2:
            return None
        fraction = float(getattr(obj, "ChordPosition", 30.0)) / 100.0
        a, b = (r.Placement.multVec(FreeCAD.Vector(fraction * float(r.Chord), 0, 0)) for r in (ribs[0], ribs[-1]))
        if abs(b.y - a.y) < 1e-9:
            return None
        slope = (b.x - a.x) / (b.y - a.y)
        return a.x + slope * (float(obj.YStart) - a.y), slope

    @staticmethod
    def baseOf(obj):
        """The point of the axis at the root end of the key. In ``chord`` orientation its X is the ``ChordPosition`` point of
        the first rib (so that editing ``ChordPosition`` moves the whole axis), else the ``X`` property."""
        x = float(obj.X)
        if getattr(obj, "Orientation", "perpendicular") == "chord":
            line = WingKey.chordLine(obj)
            if line is not None:
                x = line[0]
        return FreeCAD.Vector(x, float(obj.YStart), float(obj.Z))

    def execute(self, obj):
        d, y0 = float(obj.Diameter), float(obj.YStart)
        axis, factor = self.axisOf(obj)
        base = self.baseOf(obj)
        parts = [Part.makeCylinder(d / 2.0, float(obj.Length) * factor, base, axis)]
        sleeve = float(obj.SleeveLength) * factor
        if sleeve > 0 and float(obj.SleeveDiameter) > d:
            ring = Part.makeCylinder(float(obj.SleeveDiameter) / 2.0, sleeve, base, axis).cut(Part.makeCylinder(d / 2.0, sleeve, base, axis))
            parts.append(ring)
        obj.Shape = Part.makeCompound(parts)

    def covers(self, obj, y, tolerance=1e-6):
        return float(obj.YStart) - tolerance <= y <= float(obj.YStart) + float(obj.Length) + tolerance

    def ribCutters(self, obj, rib):
        """The rod and sleeve clearances in the rib's own frame, along the key axis."""
        diameter = float(obj.Diameter)
        clearance = float(obj.Clearance)
        base = self.baseOf(obj)
        axis, factor = self.axisOf(obj)
        sizes = [(diameter, float(obj.Length) * factor)]
        sleeve = float(obj.SleeveDiameter)
        sleeve_length = float(obj.SleeveLength) * factor
        if sleeve_length > 0 and sleeve > diameter:
            sizes.append((sleeve, sleeve_length))
        inverse = rib.Placement.inverse()
        cutters = []
        slope = (axis.x * axis.x + axis.z * axis.z) ** 0.5 / abs(axis.y) if axis.y else 0.0
        for width, length in sizes:
            # an inclined key ends with a cap square to its axis: past that cap the ribs at the ends of the key
            # must still get the whole ellipse, so the cutter reaches beyond both ends by what the tilt needs
            pad = (width / 2.0 + clearance) * slope * 2.0
            cutter = Part.makeCylinder(width / 2.0 + clearance, length + 2.0 * pad, base - axis * pad, axis)
            cutter.Placement = inverse.multiply(cutter.Placement)
            cutters.append(cutter)
        return cutters

    def ribSection(self, obj, rib):
        """Exact planar intersection, also used by the structure preview."""
        plane = Part.Plane(FreeCAD.Vector(), FreeCAD.Vector(0, 1, 0)).toShape()
        sections = [face for cutter in self.ribCutters(obj, rib)
                    for face in cutter.common(plane).Faces]
        if len(sections) == 2:
            return sections[0].fuse(sections[1]).removeSplitter().Faces
        return sections

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def _leadingEdgeSlope(wing):
    """Shift of the leading edge in X per mm of span at the root (the first panel is straight)."""
    from .spar import ribsOfWing

    from airplanedesign.modules.airPlaneRib.ribProfile import wingRoot

    root = wingRoot(wing).Placement.Base
    ahead = sorted((r.Placement.Base for r in ribsOfWing(wing) if r.Placement.Base.y > root.y + 1e-6), key=lambda p: p.y)
    return (ahead[0].x - root.x) / (ahead[0].y - root.y) if ahead else 0.0


def makeKey(wing, chord_position=30.0, diameter=DEFAULT_KEY_DIAMETER, length=300.0, sleeve_length=100.0,
            sleeve_diameter=7.0, clearance=0.2, name="WingKey", orientation=DEFAULT_KEY_ORIENTATION):
    """Create a wing key on the root of ``wing``: its axis at ``chord_position`` (% of the
    root chord) on the mean line of the root profile; it cuts the ribs it crosses.
    Returns the key."""
    from .spar import _mean_line_z, ribsOfWing

    from airplanedesign.modules.airPlaneRib.ribProfile import requireRoot

    doc = wing.Document
    root = requireRoot(wing)
    chord = float(root.Chord)
    fraction = chord_position / 100.0
    zc = _mean_line_z(root.Coordinates, fraction) * chord if len(root.Coordinates) else 0.0
    local = FreeCAD.Vector(fraction * chord, 0, zc)
    axis = root.Placement.multVec(local)
    key = doc.addObject("Part::FeaturePython", name)
    attachKeyView(key)
    WingKey(key, axis.x, axis.z, root.Placement.Base.y, length, diameter, sleeve_length, sleeve_diameter, clearance,
            orientation, _leadingEdgeSlope(wing), chord_position)
    for rib in ribsOfWing(wing):
        if key.Proxy.covers(key, rib.Placement.Base.y):
            rib.Cutouts = list(rib.Cutouts) + [key]
    return key
