"""The scale of the plan images (roadmap 8.3.2): calibrate a plan from a length known in the real model, and check two views against each other.

A plan starts 1000 mm wide (``planImages.DEFAULT_WIDTH``): its scale is a guess. To calibrate it, two points are marked on the image (world points,
on the plane of the plan) and the real distance between them is given (the span of the wing, the length of the fuselage...): ``calibrate`` scales the
plan by ``real / measured`` **about the first point**, which stays where it is, and records the factor (``PlanScale``, cumulative) and that the plan
is ``Calibrated``. ``crossCheck`` compares what two views say of the same length along the axis they share (X for the top and the front view, Y for the
top and the side view, Z for the front and the side view) and gives the difference in mm and in percent.
"""

__title__ = "AirPlaneDesign - scale of the plan images"

import FreeCAD

from freecad.AirPlaneDesign.i18n import translate

from .planImages import PlanError, VIEWS

SHARED_AXIS = {
    frozenset(("top", "front")): FreeCAD.Vector(1, 0, 0),
    frozenset(("top", "side")): FreeCAD.Vector(0, 1, 0),
    frozenset(("front", "side")): FreeCAD.Vector(0, 0, 1),
}


def localPoint(plane, world):
    """``world`` in the frame of the plan (x right, y up, z out of the plane), centred on the plan."""
    return plane.Placement.inverse().multVec(world)


def pixelOf(plane, world):
    """The pixel ``(column, row)`` of the image under the world point ``world`` (row 0 at the top of the image); not clipped to the image."""
    local = localPoint(plane, world)
    width, height = float(plane.XSize.Value), float(plane.YSize.Value)
    return ((local.x + width / 2.0) / width * plane.PixelWidth, (height / 2.0 - local.y) / height * plane.PixelHeight)


def worldOf(plane, pixel):
    """The world point on the plane of the plan that is under the pixel ``(column, row)`` of the image."""
    width, height = float(plane.XSize.Value), float(plane.YSize.Value)
    local = FreeCAD.Vector(pixel[0] / plane.PixelWidth * width - width / 2.0, height / 2.0 - pixel[1] / plane.PixelHeight * height, 0.0)
    return plane.Placement.multVec(local)


def mmPerPixel(plane):
    return float(plane.XSize.Value) / plane.PixelWidth


def measure(a, b):
    """The distance in mm between two world points."""
    return (b - a).Length


def calibrate(plane, a, b, real_mm):
    """Scale ``plane`` so that the world points ``a`` and ``b`` (on its plane) are ``real_mm`` apart; ``a`` does not move. Returns the factor
    applied. ``PlanError`` (nothing changed) for two points that are the same or a length that is not positive. The caller opens the undo step."""
    real_mm = float(real_mm)
    if real_mm <= 0:
        raise PlanError(translate("PlanScale", "the real length must be positive"))
    measured = measure(a, b)
    if measured < 1e-6:
        raise PlanError(translate("PlanScale", "the two points are the same: pick two points far apart on the plan"))
    factor = real_mm / measured
    plane.XSize = float(plane.XSize.Value) * factor
    plane.YSize = float(plane.YSize.Value) * factor
    placement = plane.Placement
    plane.Placement = FreeCAD.Placement(a + (placement.Base - a) * factor, placement.Rotation)  # about the first point
    plane.PlanScale = float(plane.PlanScale) * factor
    plane.Calibrated = True
    rememberReference(plane, a, a + (b - a) * factor, real_mm)
    return factor


def rememberReference(plane, a, b, real_mm):
    """Keep the two points the plan was calibrated on, as they are now (``RefPointA``, ``RefPointB``) and their real distance (``RefLength``): the
    other views are checked against them (``crossCheckWith``)."""
    for name, doc_text, value in (("RefPointA", "First point of the calibration", a), ("RefPointB", "Second point of the calibration", b)):
        if name not in plane.PropertiesList:
            plane.addProperty("App::PropertyVector", name, "Plan", doc_text)
        setattr(plane, name, value)
    if "RefLength" not in plane.PropertiesList:
        plane.addProperty("App::PropertyFloat", "RefLength", "Plan", "Real distance between the two points of the calibration (mm)")
    plane.RefLength = float(real_mm)


MIN_SHARED_LENGTH = 1.0  # mm: below this a calibration says nothing along the shared axis


def crossCheckWith(doc, plane):
    """``plane`` has just been calibrated: for every other plan of ``doc`` calibrated on two points, what the two views say of the length between
    them along their shared axis (``crossCheck`` of the two references). A list of ``dict`` (``view``: the other plan's view, then the keys of
    ``crossCheck``)."""
    from .planImages import plans, planeOf

    out = []
    if "RefPointA" not in plane.PropertiesList:
        return out
    for view, other in plans(doc, planeOf(plane)).items():
        if other is plane or "RefPointA" not in other.PropertiesList or view == plane.PlanView:
            continue
        result = crossCheck(plane.PlanView, plane.RefPointA, plane.RefPointB, view, other.RefPointA, other.RefPointB)
        if min(result["length_a"], result["length_b"]) < MIN_SHARED_LENGTH:
            continue  # one of the two calibrations shows nothing along the shared axis (a span has no length along X): nothing to compare
        result["view"] = view
        out.append(result)
    return out


def moveTo(plane, point, target):
    """Move the plan so that the world point ``point`` (a feature of the image) is at ``target`` (where it is in the model, for example the leading
    edge of the root rib at the origin). The caller opens the undo step."""
    placement = plane.Placement
    shift = target - point
    plane.Placement = FreeCAD.Placement(placement.Base + shift, placement.Rotation)
    for name in ("RefPointA", "RefPointB"):  # the two points of its calibration move with it
        if name in plane.PropertiesList:
            setattr(plane, name, getattr(plane, name) + shift)


def turn(plane, degrees):
    """Turn the plan ``degrees`` clockwise (as it is seen from the front: the side of the image that faces the viewer) about its centre, by ANY angle, to straighten a
    crooked image. The two points of its calibration (``RefPointA``, ``RefPointB``) turn with it. The caller opens the undo step."""
    degrees = float(degrees)
    before = plane.Placement
    plane.Placement = FreeCAD.Placement(before.Base, before.Rotation * FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), -degrees))
    delta = plane.Placement.multiply(before.inverse())  # the movement every point of the plan made
    for name in ("RefPointA", "RefPointB"):
        if name in plane.PropertiesList:
            setattr(plane, name, delta.multVec(getattr(plane, name)))
    return plane


def sharedAxis(view_a, view_b):
    key = frozenset((view_a, view_b))
    if len(key) != 2 or not key <= set(VIEWS):
        raise PlanError(translate("PlanScale", "two different views are needed (top, front or side)"))
    return SHARED_AXIS[key]


def crossCheck(view_a, a1, a2, view_b, b1, b2):
    """What two views say of the same length: ``a1``, ``a2`` are two world points picked in the plan of ``view_a``, ``b1``, ``b2`` the same two
    features picked in the plan of ``view_b``. Compared along the axis the views share. Returns ``{"axis", "length_a", "length_b", "difference_mm"
    (a - b), "difference_percent" (of the longer one)}``."""
    axis = sharedAxis(view_a, view_b)
    length_a = abs((a2 - a1).dot(axis))
    length_b = abs((b2 - b1).dot(axis))
    longest = max(length_a, length_b)
    return {
        "axis": "XYZ"[[abs(axis.x), abs(axis.y), abs(axis.z)].index(1.0)],
        "length_a": length_a,
        "length_b": length_b,
        "difference_mm": length_a - length_b,
        "difference_percent": 0.0 if longest < 1e-9 else 100.0 * (length_a - length_b) / longest,
    }
