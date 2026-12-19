"""The wing key (clé d'aile): the rod that joins the two half-wings, with the sleeve
it is fixed in. It runs straight along the span (global Y) from the root, cuts a
round hole in every rib it crosses (sleeve diameter where the sleeve is, rod
diameter beyond), and has its own solid. It links no rib: the ribs list it in
``Cutouts`` and ask it for their hole, so there is no dependency cycle."""

__title__ = "FreeCAD airPlaneStructure - wing key"

import math

import FreeCAD
import Part

SEGMENTS = 48


class WingKey:
    """Proxy of the ``WingKey`` object."""

    def __init__(self, obj, x=0.0, z=0.0, y_start=0.0, length=300.0, diameter=8.0,
                 sleeve_length=100.0, sleeve_diameter=10.0, clearance=0.2):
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

    def execute(self, obj):
        d, y0 = float(obj.Diameter), float(obj.YStart)
        axis = FreeCAD.Vector(0, 1, 0)
        base = FreeCAD.Vector(float(obj.X), y0, float(obj.Z))
        parts = [Part.makeCylinder(d / 2.0, float(obj.Length), base, axis)]
        sleeve = float(obj.SleeveLength)
        if sleeve > 0 and float(obj.SleeveDiameter) > d:
            ring = Part.makeCylinder(float(obj.SleeveDiameter) / 2.0, sleeve, base, axis).cut(Part.makeCylinder(d / 2.0, sleeve, base, axis))
            parts.append(ring)
        obj.Shape = Part.makeCompound(parts)

    def covers(self, obj, y, tolerance=1e-6):
        return float(obj.YStart) - tolerance <= y <= float(obj.YStart) + float(obj.Length) + tolerance

    def holeRadius(self, obj, y):
        """Radius of the hole at span ``y``: sleeve where there is one, rod beyond, plus clearance."""
        in_sleeve = float(obj.SleeveLength) > 0 and y <= float(obj.YStart) + float(obj.SleeveLength) + 1e-6
        diameter = max(float(obj.SleeveDiameter), float(obj.Diameter)) if in_sleeve else float(obj.Diameter)
        return diameter / 2.0 + float(obj.Clearance)

    def ribSection(self, obj, rib):
        """The round hole in the rib's own frame (where the key axis meets the rib plane)."""
        y = rib.Placement.Base.y
        if not self.covers(obj, y):
            return []
        placement = rib.Placement
        origin = placement.Base
        normal = placement.Rotation.multVec(FreeCAD.Vector(0, 1, 0))
        direction = FreeCAD.Vector(0, 1, 0)
        p0 = FreeCAD.Vector(float(obj.X), 0, float(obj.Z))
        denominator = direction.dot(normal)
        if abs(denominator) < 1e-9:
            return []
        t = (origin - p0).dot(normal) / denominator
        local = placement.inverse().multVec(p0 + direction * t)
        r = self.holeRadius(obj, y)
        pts = [FreeCAD.Vector(local.x + r * math.cos(2 * math.pi * k / SEGMENTS), 0, local.z + r * math.sin(2 * math.pi * k / SEGMENTS)) for k in range(SEGMENTS)]
        return [Part.Face(Part.makePolygon(pts + [pts[0]]))]

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def makeKey(wing, chord_position=30.0, diameter=8.0, length=300.0, sleeve_length=100.0,
            sleeve_diameter=10.0, clearance=0.2, name="WingKey"):
    """Create a wing key on the root of ``wing``: its axis at ``chord_position`` (% of the
    root chord) on the mean line of the root profile; it cuts the ribs it crosses.
    Returns the key."""
    from .spar import _mean_line_z, ribsOfWing

    doc = wing.Document
    root = wing.RootRib
    chord = float(root.Chord)
    fraction = chord_position / 100.0
    zc = _mean_line_z(root.Coordinates, fraction) * chord if len(root.Coordinates) else 0.0
    local = FreeCAD.Vector(fraction * chord, 0, zc)
    axis = root.Placement.multVec(local)
    key = doc.addObject("Part::FeaturePython", name)
    WingKey(key, axis.x, axis.z, root.Placement.Base.y, length, diameter, sleeve_length, sleeve_diameter, clearance)
    for rib in ribsOfWing(wing):
        if key.Proxy.covers(key, rib.Placement.Base.y):
            rib.Cutouts = list(rib.Cutouts) + [key]
    return key
