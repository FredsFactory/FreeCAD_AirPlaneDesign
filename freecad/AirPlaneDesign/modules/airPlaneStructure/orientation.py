"""Where a spar or a comb stands along the chord, for each rib: its orientation.

* ``perpendicular`` (the default): a straight line along the span, perpendicular to the
  root rib, at ``Position`` mm behind the leading edge of the root rib (``RootX`` + ``Position``
  in the wing's X): the same X on every rib.
* ``leading_edge``: parallel to the leading edge, ``Position`` mm behind it on every rib.
* ``chord``: a fixed percentage of the local chord (what spars and combs did before the
  orientation could be chosen), taken from the element's own chord positions.

The functions work on the rib's own frame (chord along X). With a twisted rib the line
is perpendicular in plan view to within the effect of the twist on the height of the element."""

__title__ = "FreeCAD airPlaneStructure - orientation"

import FreeCAD

ORIENTATIONS = ("perpendicular", "leading_edge", "chord")
DEFAULT_ORIENTATION = "perpendicular"


def addOrientationProperties(obj, orientation=None, position=0.0, root_x=0.0, group="Orientation"):
    """Add ``Orientation``, ``Position`` and ``RootX`` to ``obj`` (a spar or a comb)."""
    obj.addProperty(
        "App::PropertyEnumeration", "Orientation", group,
        "perpendicular: a straight line along the span, perpendicular to the root rib; leading_edge: parallel to the leading edge; chord: a percentage of the local chord (the chord positions of the element)",
    )
    obj.Orientation = list(ORIENTATIONS)
    obj.Orientation = orientation or DEFAULT_ORIENTATION
    obj.addProperty("App::PropertyLength", "Position", group, "perpendicular / leading_edge: distance behind the leading edge of the root rib (mm)").Position = position
    obj.addProperty("App::PropertyDistance", "RootX", group, "perpendicular: X of the leading edge of the root rib (mm)").RootX = root_x


def addLegacyOrientation(obj):
    """Give an element saved before the orientation existed the behaviour it had: ``chord``."""
    if "Orientation" not in obj.PropertiesList:
        addOrientationProperties(obj, "chord")


def rootReference(wing, percent):
    """``(position, root_x)`` for an element at ``percent`` of the root chord of ``wing``."""
    from freecad.AirPlaneDesign.modules.airPlaneRib.ribProfile import requireRoot

    root = requireRoot(wing)
    return percent / 100.0 * float(root.Chord), float(root.Placement.Base.x)


def localX(obj, rib, percent):
    """X of the element in the frame of ``rib`` (mm along its chord); ``percent`` is the chord
    position the element has there in ``chord`` orientation."""
    mode = getattr(obj, "Orientation", "chord")
    if mode == "chord":
        return percent / 100.0 * float(rib.Chord)
    if mode == "leading_edge":
        return float(obj.Position)
    # perpendicular: the same global X on every rib
    direction = rib.Placement.Rotation.multVec(FreeCAD.Vector(1, 0, 0))
    along = direction.x if abs(direction.x) > 0.2 else 1.0
    return (float(obj.RootX) + float(obj.Position) - rib.Placement.Base.x) / along


def fractionOf(x, rib):
    """The position ``x`` (rib frame) as a fraction of the chord, kept inside the profile."""
    chord = float(rib.Chord)
    return min(1.0, max(0.0, x / chord)) if chord else 0.0
