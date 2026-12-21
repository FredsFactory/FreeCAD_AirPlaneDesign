"""A rectangular cut-out: the simplest structure element. It proves the chain
*element -> section in the rib plane -> rib subtracts it* that spars, the wing key
and combs build on, and is usable on its own (a lightening hole, a slot).

Its position is a fraction of the chord of each rib it cuts (and a height as a
fraction of that chord), so it follows a tapered wing.
"""

__title__ = "FreeCAD airPlaneStructure - rectangular cut-out"

import FreeCAD
import Part

from .view import attachView


class WingCutout:
    """Proxy of the ``WingCutout`` object: a rectangle ``Width`` x ``Height`` (mm)
    centred at ``ChordPosition`` (% of the chord) and ``HeightOffset`` (% of the
    chord, above the chord line) in every rib that lists it in ``Cutouts``."""

    def __init__(self, obj, chord_position=40.0, width=10.0, height=6.0, height_offset=0.0):
        obj.Proxy = self
        obj.addProperty("App::PropertyFloat", "ChordPosition", "Cutout", "Centre of the cut-out, % of the chord").ChordPosition = chord_position
        obj.addProperty("App::PropertyLength", "Width", "Cutout", "Size along the chord (mm)").Width = width
        obj.addProperty("App::PropertyLength", "Height", "Cutout", "Size across the profile (mm)").Height = height
        obj.addProperty("App::PropertyFloat", "HeightOffset", "Cutout", "Centre above the chord line, % of the chord").HeightOffset = height_offset

    def execute(self, obj):
        pass  # no shape of its own: it only cuts the ribs

    def ribSection(self, obj, rib):
        """The rectangle in the plane of ``rib``, as a list of one planar face, in the
        rib's own frame (chord along X, the profile in the XZ plane: the frame a rib's
        face is built in, the rib's Placement then puts it in the wing)."""
        chord = float(rib.Chord)
        cx = obj.ChordPosition / 100.0 * chord
        cz = obj.HeightOffset / 100.0 * chord
        hw, hh = float(obj.Width) / 2.0, float(obj.Height) / 2.0
        local = [(cx - hw, cz - hh), (cx + hw, cz - hh), (cx + hw, cz + hh), (cx - hw, cz + hh)]
        pts = [FreeCAD.Vector(x, 0, z) for x, z in local]
        return [Part.Face(Part.makePolygon(pts + [pts[0]]))]

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def makeCutout(doc, ribs, chord_position=40.0, width=10.0, height=6.0, height_offset=0.0, name="WingCutout"):
    """Create a ``WingCutout`` and make it cut ``ribs``."""
    obj = doc.addObject("Part::FeaturePython", name)
    attachView(obj)
    WingCutout(obj, chord_position, width, height, height_offset)
    for rib in ribs:
        rib.Cutouts = list(rib.Cutouts) + [obj]
    return obj
