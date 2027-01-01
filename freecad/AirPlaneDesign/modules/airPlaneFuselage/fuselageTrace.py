"""Read the outlines of a fuselage on the plans: the top and the bottom line on the profile, then on the top view the axis of the aircraft (its
nose and tail ends) and one side, the other being its mirror (the same number of points for each line, from the nose to the tail). The points can be redone before **Validate**, as for the wings (``PointCollector``)."""

__title__ = "AirPlaneDesign - reading a fuselage off the plans"

import math

from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.modules.airPlanePlans import planImages as PI

import FreeCAD

from freecad.AirPlaneDesign.core import fuselage as F

from . import fuselageObject as FO

DEFAULT_POINTS = 10


def planOfFuselage(obj):
    """``(plane, profile plan, top plan)`` of the fuselage ``obj``; ``ValueError`` when a plan is missing."""
    plane = PI.planeOf(obj)
    found = PI.plans(obj.Document, plane)
    if "front" not in found or "top" not in found:
        raise ValueError(translate("Fuselage", "the outlines are read on the profile and the top plan: add them first (Plans)"))
    return plane, found["front"], found["top"]


def outlinesOf(points):
    """``(top, bottom, side)`` from the clicked world points: the top line, the bottom line, the two ends of the axis, the side, whose points are
    given from the axis. Without the axis (three thirds) the side is taken as it is, the axis being y = 0."""
    n = len(points) // 3
    top = [(p.x, p.z) for p in points[:n]]
    bottom = [(p.x, p.z) for p in points[n:2 * n]]
    side = [(p.x, p.y) for p in points[len(points) - n:]]
    if len(points) - 3 * n == 2:
        side = F.aboutAxis(side, [(p.x, p.y) for p in points[2 * n:2 * n + 2]])
    return top, bottom, side


def outlineSteps(profile, top, count):
    """``[(plan, label)]`` of the points ``outlinesOf`` expects."""
    line = lambda plan, name: [(plan, name % (i + 1, count)) for i in range(count)]
    return (line(profile, translate("Fuselage", "Profile, top line: point %d of %d")) + line(profile, translate("Fuselage", "Profile, bottom line: point %d of %d"))
            + [(top, translate("Fuselage", "Top plan: the axis of the aircraft, at the tip of the nose")), (top, translate("Fuselage", "Top plan: the axis of the aircraft, at the end of the fuselage (before the rudder)"))]
            + line(top, translate("Fuselage", "Top plan, one side: point %d of %d")))


def spinnerSteps(profile):
    """The points of the propeller spinner, read on their own: its tip, then the two edges of its back."""
    return [(profile, translate("Fuselage", "Profile: the tip of the propeller spinner")), (profile, translate("Fuselage", "Profile: the back of the propeller spinner, its top edge")),
            (profile, translate("Fuselage", "Profile: the back of the propeller spinner, its bottom edge"))]


def spinnerLength(points):
    """The length of the spinner from the points of ``spinnerSteps``, mm: from the tip to the middle of its back."""
    back = points[1:3]
    return round(max(sum(p.x for p in back) / len(back) - points[0].x, 0.0), 1)


def spinnerDiameter(points):
    """The diameter of the back of the spinner from the points of ``spinnerSteps``, mm (0 without its two edges)."""
    return round(abs(points[1].z - points[2].z), 1) if len(points) > 2 else 0.0


def endsSteps(profile, top):
    """The four points a proposal of the outlines starts from."""
    return [(profile, translate("Fuselage", "Profile: the tip of the nose")), (profile, translate("Fuselage", "Profile: the end of the fuselage (before the rudder)")),
            (top, translate("Fuselage", "Top plan: the axis of the aircraft, at the tip of the nose")), (top, translate("Fuselage", "Top plan: the axis of the aircraft, at the end of the fuselage (before the rudder)"))]


def _inkOf(plan):
    """``(dark(u, v), (width, height), world point -> pixel, pixel -> world point)`` of the image of a plan."""
    from PySide import QtGui

    image = QtGui.QImage(plan.ImageFile)
    if image.isNull():
        raise ValueError(translate("Fuselage", "the image of the plan %s cannot be read") % plan.Label)
    image = image.convertToFormat(QtGui.QImage.Format_ARGB32)
    width, height, sx, sy = image.width(), image.height(), float(plan.XSize), float(plan.YSize)

    def dark(u, v):
        pixel = image.pixel(u, v)
        return (pixel >> 24) & 255 > 128 and ((pixel >> 16 & 255) * 11 + (pixel >> 8 & 255) * 16 + (pixel & 255) * 5) // 32 < 75  # the drawn lines, not the colours of the livery

    def toPixel(point):
        local = plan.Placement.inverse().multVec(point)
        return ((local.x / sx + 0.5) * width, (0.5 - local.y / sy) * height)

    def toWorld(pixel):
        return plan.Placement.multVec(FreeCAD.Vector((pixel[0] / width - 0.5) * sx, (0.5 - pixel[1] / height) * sy, 0.0))

    return dark, (width, height), toPixel, toWorld


def proposedPoints(profile, top, ends, count, spinner=0.0):
    """The points of ``outlineSteps`` found on the two plans from the world points of ``endsSteps``: a proposal, to be corrected by hand. ``spinner``: its length, mm: a point is put just behind it on
    each line."""
    behind = 1.08 * spinner / max((ends[1] - ends[0]).Length, 1e-6)  # as a share of the length
    dark, size, toPixel, toWorld = _inkOf(profile)
    nose, tail = toPixel(ends[0]), toPixel(ends[1])
    points = []
    for sign in (1, -1):
        line = F.tracedSide(dark, size, nose, tail, sign)
        points += [toWorld(p) for p in F.tracedPoints(line, nose, tail, sign, count, behind * math.dist(nose, tail))]
    dark, size, toPixel, toWorld = _inkOf(top)
    nose, tail = toPixel(ends[2]), toPixel(ends[3])
    one, other = (F.tracedSide(dark, size, nose, tail, sign) for sign in (1, -1))
    narrowest = F.narrowest(one, other)  # the fuselage is symmetrical: what sticks out on one side is not it
    return points + [ends[2], ends[3]] + [toWorld(p) for p in F.tracedPoints(narrowest, nose, tail, 1, count, behind * math.dist(nose, tail))]


def symmetry(count):
    """What to draw while the points of ``outlineSteps`` are clicked: ``(lines, mirrored points)``, the axis and the other side of the fuselage."""

    def draw(points):
        nose, tail = points[2 * count], points[2 * count + 1]
        if nose is None or tail is None:
            return [], []
        along = tail - nose
        if along.Length < 1e-6:
            return [], []
        along.normalize()
        mirrored = [(nose + along * (p - nose).dot(along)) * 2.0 - p for p in points[2 * count + 2:] if p is not None]
        return [(nose, tail)], mirrored

    return draw


def _collector(view, steps, finish, done, title, explanation, main, **more):
    from freecad.AirPlaneDesign.modules.airPlanePlans.pointCollector import PointCollector

    return PointCollector(view, steps, finish, cancelled=done, finished=done, title=title, explanation=explanation, main=main, **more)


class SpinnerTracer:
    """Read the length of the propeller spinner of ``obj`` on the profile."""

    def __init__(self, gui_view, obj, finished=None, main=None):
        _plane, profile, _top = planOfFuselage(obj)
        self.collector = _collector(gui_view, spinnerSteps(profile), lambda points: FO.setStations(obj, spinner=spinnerLength(points), spinner_diameter=spinnerDiameter(points)), finished or (lambda: None),
                                    translate("Fuselage", "Read the propeller spinner off the profile"), translate("Fuselage", "Click the tip of the spinner, then the top and the bottom of its back: they give its diameter. The wheel zooms."), main)


CANOPY_POINTS = 5


def canopySteps(profile, top):
    """The top line of the canopy on the profile, then its widest place on the top view."""
    steps = [(profile, translate("Fuselage", "Profile: the top of the canopy, point %d of %d, from the front") % (i + 1, CANOPY_POINTS)) for i in range(CANOPY_POINTS)]
    return steps + [(top, translate("Fuselage", "Top plan: one side of the canopy, at its widest")), (top, translate("Fuselage", "Top plan: the other side, facing it"))]


def canopyOf(obj, points):
    """``(points [(x, z)], width)`` in the frame of the fuselage from the world points of ``canopySteps``."""
    base = obj.Placement.Base
    return [(p.x - base.x, p.z - base.z) for p in points[:CANOPY_POINTS]], abs(points[CANOPY_POINTS].y - points[CANOPY_POINTS + 1].y)


class CanopyTracer:
    """Read the canopy of ``obj`` on the plans."""

    def __init__(self, gui_view, obj, finished=None, main=None):
        from . import fuselageStructure as FS

        _plane, profile, top = planOfFuselage(obj)
        self.collector = _collector(gui_view, canopySteps(profile, top), lambda points: FS.setCanopy(obj, *canopyOf(obj, points)), finished or (lambda: None),
                                    translate("Fuselage", "Read the canopy off the plans"),
                                    translate("Fuselage", "Follow the top of the canopy on the profile from the front to the back, then click its two sides on the top view. The wheel zooms."), main)


class EndsPicker:
    """The nose and the tail on both plans, then ``done(points)`` with the proposal of the outlines; ``finished()`` when given up."""

    def __init__(self, gui_view, obj, count, done, finished=None, main=None):
        from PySide import QtCore

        _plane, profile, top = planOfFuselage(obj)

        def finish(ends):
            points = proposedPoints(profile, top, ends, count, FO.spinnerOf(obj))
            QtCore.QTimer.singleShot(0, lambda: done(points))  # once this panel is gone

        self.collector = _collector(gui_view, endsSteps(profile, top), finish, finished or (lambda: None), translate("Fuselage", "Preposition the points on the plans"),
                                    translate("Fuselage", "Click the nose and the end of the fuselage (where the rudder starts) on each plan: the points of the outlines are placed on the drawing, for you to correct."), main)


class FuselageTracer:
    """``count`` points per outline; ``finished()`` when the fuselage was changed or the reading given up."""

    def __init__(self, gui_view, obj, count=DEFAULT_POINTS, finished=None, main=None, proposal=None):
        from freecad.AirPlaneDesign.modules.airPlanePlans.pointCollector import PointCollector

        self.obj, self.count = obj, int(count)
        self.plane, profile, top = planOfFuselage(obj)
        steps = outlineSteps(profile, top, self.count)
        done = finished or (lambda: None)
        self.collector = PointCollector(gui_view, steps, self._finish, cancelled=done, finished=done, title=translate("Fuselage", "Read the fuselage off the plans"),
                                        explanation=translate("Fuselage", "Follow each line from the nose to the tail, with more points where it bends. On the top plan the axis first, then one side: the other is its mirror. Leave the canopy out. The wheel zooms."), main=main, draw=symmetry(self.count), initial=proposal)

    def _finish(self, points):
        top, bottom, side = outlinesOf(points)
        FO.fuselageFromOutlines(self.obj.Document, self.plane, top, bottom, side, self.count, obj=self.obj, spinner=FO.spinnerOf(self.obj) or None)
