"""A rectangular cut-out: the simplest structure element. It proves the chain
*element -> section in the rib plane -> rib subtracts it* that spars, the wing key
and combs build on, and is usable on its own (a lightening hole, a slot).

Its position is a fraction of the chord of each rib it cuts (and a height as a
fraction of that chord), so it follows a tapered wing.
"""

__title__ = "FreeCAD airPlaneStructure - rectangular cut-out"


from . import lightening
from .view import attachView


class WingCutout:
    """Proxy of the ``WingCutout`` object: a hole ``Width`` x ``Height`` (mm)
    centred at ``ChordPosition`` (% of the chord) and ``HeightOffset`` (% of the
    chord, above the chord line) in every rib that lists it in ``Cutouts``.
    ``HoleShape`` is ``rectangle`` (the default, what the documents of before 0.8.4b have),
    ``rounded`` (``CornerRadius`` mm), ``oblong`` (a slot) or ``circle`` (``Width`` is
    the diameter)."""

    def __init__(self, obj, chord_position=40.0, width=10.0, height=6.0, height_offset=0.0, shape="rectangle", corner_radius=0.0):
        obj.Proxy = self
        obj.addProperty("App::PropertyFloat", "ChordPosition", "Cutout", "Centre of the cut-out, % of the chord").ChordPosition = chord_position
        obj.addProperty("App::PropertyLength", "Width", "Cutout", "Size along the chord (mm)").Width = width
        obj.addProperty("App::PropertyLength", "Height", "Cutout", "Size across the profile (mm)").Height = height
        obj.addProperty("App::PropertyFloat", "HeightOffset", "Cutout", "Centre above the chord line, % of the chord").HeightOffset = height_offset
        self._addShapeProperties(obj, shape, corner_radius)

    @staticmethod
    def _addShapeProperties(obj, shape="rectangle", corner_radius=0.0):
        """The properties of 0.8.4b (also added to a document saved before)."""
        if "HoleShape" not in obj.PropertiesList:
            obj.addProperty("App::PropertyEnumeration", "HoleShape", "Cutout", "Shape of the hole")
            obj.HoleShape = list(lightening.SHAPES)
            obj.HoleShape = shape if shape in lightening.SHAPES else "rectangle"
        if "CornerRadius" not in obj.PropertiesList:
            obj.addProperty("App::PropertyLength", "CornerRadius", "Cutout", "Radius of the corners of a rounded rectangle (mm)").CornerRadius = corner_radius

    def onDocumentRestored(self, obj):
        self._addShapeProperties(obj)  # a document of before 0.8.4b: its holes stay rectangles

    def execute(self, obj):
        pass  # no shape of its own: it only cuts the ribs

    def ribSection(self, obj, rib):
        """The rectangle in the plane of ``rib``, as a list of one planar face, in the
        rib's own frame (chord along X, the profile in the XZ plane: the frame a rib's
        face is built in, the rib's Placement then puts it in the wing)."""
        chord = float(rib.Chord)
        cx = obj.ChordPosition / 100.0 * chord
        cz = obj.HeightOffset / 100.0 * chord
        shape = obj.HoleShape if "HoleShape" in obj.PropertiesList else "rectangle"
        radius = float(obj.CornerRadius) if "CornerRadius" in obj.PropertiesList else 0.0
        return [lightening.outline(shape, cx, cz, float(obj.Width), float(obj.Height), radius)]

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def makeCutout(doc, ribs, chord_position=40.0, width=10.0, height=6.0, height_offset=0.0, name="WingCutout", shape="rectangle", corner_radius=0.0):
    """Create a ``WingCutout`` and make it cut ``ribs``."""
    obj = doc.addObject("Part::FeaturePython", name)
    attachView(obj)
    WingCutout(obj, chord_position, width, height, height_offset, shape, corner_radius)
    for rib in ribs:
        rib.Cutouts = list(rib.Cutouts) + [obj]
    return obj
