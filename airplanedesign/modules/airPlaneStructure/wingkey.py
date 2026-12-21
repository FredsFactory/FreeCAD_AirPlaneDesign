"""The wing key (clé d'aile): the rod that joins the two half-wings, with the sleeve
it is fixed in. It runs along the span from the root, straight (global Y, perpendicular to
the root rib) or inclined like the leading edge (``Orientation``), cuts a
hole along that axis in every rib it crosses (sleeve diameter where the sleeve is, rod
diameter beyond), and has its own solid. It links no rib: the ribs list it in
``Cutouts`` and ask it for their hole, so there is no dependency cycle."""

__title__ = "FreeCAD airPlaneStructure - wing key"

import FreeCAD
import Part

from .view import attachView


KEY_ORIENTATIONS = ("perpendicular", "leading_edge")


def _addOrientation(obj, orientation="perpendicular", slope=0.0):
    obj.addProperty("App::PropertyEnumeration", "Orientation", "WingKey", "perpendicular: straight along the span, perpendicular to the root rib; leading_edge: inclined like the leading edge (SlopeX)")
    obj.Orientation = list(KEY_ORIENTATIONS)
    obj.Orientation = orientation
    obj.addProperty("App::PropertyFloat", "SlopeX", "WingKey", "leading_edge: shift of the key in X per mm of span (the slope of the leading edge at the root)").SlopeX = slope


class WingKey:
    """Proxy of the ``WingKey`` object."""

    def __init__(self, obj, x=0.0, z=0.0, y_start=0.0, length=300.0, diameter=8.0,
                 sleeve_length=100.0, sleeve_diameter=10.0, clearance=0.2, orientation="perpendicular", slope=0.0):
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
        _addOrientation(obj, orientation, slope)

    def onDocumentRestored(self, obj):
        if "Orientation" not in obj.PropertiesList:  # a key saved before the orientation could be chosen: straight
            _addOrientation(obj)

    @staticmethod
    def axisOf(obj):
        """``(unit direction, factor)``: the direction of the key and the length along it that
        makes ``Length`` the extent along the span (Y)."""
        slope = float(getattr(obj, "SlopeX", 0.0)) if getattr(obj, "Orientation", "perpendicular") == "leading_edge" else 0.0
        factor = (1.0 + slope * slope) ** 0.5
        return FreeCAD.Vector(slope / factor, 1.0 / factor, 0), factor

    def execute(self, obj):
        d, y0 = float(obj.Diameter), float(obj.YStart)
        axis, factor = self.axisOf(obj)
        base = FreeCAD.Vector(float(obj.X), y0, float(obj.Z))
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
        base = FreeCAD.Vector(float(obj.X), float(obj.YStart), float(obj.Z))
        axis, factor = self.axisOf(obj)
        sizes = [(diameter, float(obj.Length) * factor)]
        sleeve = float(obj.SleeveDiameter)
        sleeve_length = float(obj.SleeveLength) * factor
        if sleeve_length > 0 and sleeve > diameter:
            sizes.append((sleeve, sleeve_length))
        inverse = rib.Placement.inverse()
        cutters = []
        slope = abs(axis.x / axis.y) if axis.y else 0.0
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


def makeKey(wing, chord_position=30.0, diameter=8.0, length=300.0, sleeve_length=100.0,
            sleeve_diameter=10.0, clearance=0.2, name="WingKey", orientation="perpendicular"):
    """Create a wing key on the root of ``wing``: its axis at ``chord_position`` (% of the
    root chord) on the mean line of the root profile; it cuts the ribs it crosses.
    Returns the key."""
    from .spar import _mean_line_z, ribsOfWing

    from airplanedesign.modules.airPlaneRib.ribProfile import wingRoot

    doc = wing.Document
    root = wingRoot(wing)
    chord = float(root.Chord)
    fraction = chord_position / 100.0
    zc = _mean_line_z(root.Coordinates, fraction) * chord if len(root.Coordinates) else 0.0
    local = FreeCAD.Vector(fraction * chord, 0, zc)
    axis = root.Placement.multVec(local)
    key = doc.addObject("Part::FeaturePython", name)
    attachView(key)
    WingKey(key, axis.x, axis.z, root.Placement.Base.y, length, diameter, sleeve_length, sleeve_diameter, clearance,
            orientation, _leadingEdgeSlope(wing))
    for rib in ribsOfWing(wing):
        if key.Proxy.covers(key, rib.Placement.Base.y):
            rib.Cutouts = list(rib.Cutouts) + [key]
    return key
