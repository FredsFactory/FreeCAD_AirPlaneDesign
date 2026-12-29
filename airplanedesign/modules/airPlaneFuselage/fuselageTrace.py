"""Read the outlines of a fuselage on the plans: the top and the bottom line on the profile, one side on the top view (the same number of
points for each, from the nose to the tail). The points can be redone before **Validate**, as for the wings (``PointCollector``)."""

__title__ = "AirPlaneDesign - reading a fuselage off the plans"

from airplanedesign.i18n import translate
from airplanedesign.modules.airPlanePlans import planImages as PI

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
    """``(top, bottom, side)`` from the clicked world points: a third each."""
    n = len(points) // 3
    top = [(p.x, p.z) for p in points[:n]]
    bottom = [(p.x, p.z) for p in points[n:2 * n]]
    side = [(p.x, p.y) for p in points[2 * n:]]
    return top, bottom, side


class FuselageTracer:
    """``count`` points per outline; ``finished()`` when the fuselage was changed or the reading given up."""

    def __init__(self, gui_view, obj, count=DEFAULT_POINTS, finished=None, main=None):
        from airplanedesign.modules.airPlanePlans.pointCollector import PointCollector

        self.obj, self.count = obj, int(count)
        self.plane, profile, top = planOfFuselage(obj)
        names = (translate("Fuselage", "Profile, top line: point %d of %d"), translate("Fuselage", "Profile, bottom line: point %d of %d"),
                 translate("Fuselage", "Top plan, one side: point %d of %d"))
        steps = [(plan, name % (i + 1, self.count)) for plan, name in zip((profile, profile, top), names) for i in range(self.count)]
        done = finished or (lambda: None)
        self.collector = PointCollector(gui_view, steps, self._finish, cancelled=done, finished=done, title=translate("Fuselage", "Read the fuselage off the plans"),
                                        explanation=translate("Fuselage", "Follow each line from the nose to the tail, with more points where it bends. Leave the canopy out. The wheel zooms."), main=main)

    def _finish(self, points):
        top, bottom, side = outlinesOf(points)
        FO.fuselageFromOutlines(self.obj.Document, self.plane, top, bottom, side, self.count, obj=self.obj)
