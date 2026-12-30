"""Read the outlines of a fuselage on the plans: the top and the bottom line on the profile, then on the top view the axis of the aircraft (its
nose and tail ends) and one side, the other being its mirror (the same number of points for each line, from the nose to the tail). The points can be redone before **Validate**, as for the wings (``PointCollector``)."""

__title__ = "AirPlaneDesign - reading a fuselage off the plans"

from airplanedesign.i18n import translate
from airplanedesign.modules.airPlanePlans import planImages as PI

from airplanedesign.core import fuselage as F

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
            + [(top, translate("Fuselage", "Top plan: the axis of the aircraft, at the tip of the nose")), (top, translate("Fuselage", "Top plan: the axis of the aircraft, at the end of the tail"))]
            + line(top, translate("Fuselage", "Top plan, one side: point %d of %d")))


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


class FuselageTracer:
    """``count`` points per outline; ``finished()`` when the fuselage was changed or the reading given up."""

    def __init__(self, gui_view, obj, count=DEFAULT_POINTS, finished=None, main=None):
        from airplanedesign.modules.airPlanePlans.pointCollector import PointCollector

        self.obj, self.count = obj, int(count)
        self.plane, profile, top = planOfFuselage(obj)
        steps = outlineSteps(profile, top, self.count)
        done = finished or (lambda: None)
        self.collector = PointCollector(gui_view, steps, self._finish, cancelled=done, finished=done, title=translate("Fuselage", "Read the fuselage off the plans"),
                                        explanation=translate("Fuselage", "Follow each line from the nose to the tail, with more points where it bends. On the top plan the axis first, then one side: the other is its mirror. Leave the canopy out. The wheel zooms."), main=main, draw=symmetry(self.count))

    def _finish(self, points):
        top, bottom, side = outlinesOf(points)
        FO.fuselageFromOutlines(self.obj.Document, self.plane, top, bottom, side, self.count, obj=self.obj)
