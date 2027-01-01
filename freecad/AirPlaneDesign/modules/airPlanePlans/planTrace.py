"""Read the planform of a wing off the plans (roadmap 8.3.3): the points clicked on the plans become the rows of the wizard table.

On the **top plan** the user clicks, for each station of the wing (the root, every junction, the tip), the **leading edge** then the **trailing edge**:
``2 * (panels + 1)`` points, root first. ``planformRows`` turns them into one row per panel: the span (along Y, from one station to the next), the root
chord and the tip chord, the sweep (how far the leading edge goes back in X). On the **side plan** (the front view of the aircraft, seen from the nose: its right wing, +Y, is on the LEFT of the drawing; the front view of the
aircraft) one click per station, anywhere on the wing at that station, gives the **dihedral** of each panel (the rise from one station to the next);
the Y of these clicks is compared with the stations of the top plan, so that a plan that is badly drawn or badly calibrated shows.

The plans have to be calibrated first (``planScale``): the numbers are read in millimetres in the model. ``PlanformTracer`` runs the clicks (a status
line says which point is next); the conversion itself needs no interface.
"""

__title__ = "AirPlaneDesign - reading a planform off the plans"

import FreeCAD

from freecad.AirPlaneDesign.i18n import translate

from .planImages import PlanError

DEFAULT_RIBS = 2  # intermediate ribs given to each panel (the table lets the user change it)


def stationLabels(panels):
    """What the user is asked to click, in order: ``["Root, leading edge", "Root, trailing edge", "Junction 1, leading edge", ..., "Tip, trailing edge"]``."""
    names = [translate("PlanTrace", "Root")] + [translate("PlanTrace", "Junction %d") % i for i in range(1, panels)] + [translate("PlanTrace", "Tip")]
    out = []
    for name in names:
        out += ["%s, %s" % (name, translate("PlanTrace", "leading edge")), "%s, %s" % (name, translate("PlanTrace", "trailing edge"))]
    return out


def planformOutline(panels):
    """What to draw from the points of ``planformSteps``: the leading edge (orange), the trailing edge (cyan), the chord of each station and, on the
    nose-on plan, the path of the wing (its dihedral)."""
    count = 2 * (panels + 1)

    def draw(points):
        lines = []

        def chain(part, colour):
            lines.extend((a, b, colour) for a, b in zip(part, part[1:]) if a is not None and b is not None)

        chain(points[0:count:2], (1.0, 0.45, 0.0))
        chain(points[1:count:2], (0.0, 0.75, 1.0))
        lines.extend((a, b, (0.2, 0.5, 1.0)) for a, b in zip(points[0:count:2], points[1:count:2]) if a is not None and b is not None)
        chain(points[count:], (1.0, 0.2, 0.85))
        return lines, []

    return draw


def planformRows(points, side_points=None, ribs=DEFAULT_RIBS, tolerance=0.5, axis="y"):
    """The rows of the wizard table from the clicked points. ``points``: the world points of the top plan, ``2 * (panels + 1)`` of them (leading
    edge, trailing edge, station by station from the root). ``side_points``: optionally one world point per station on the side plan. Returns
    ``(rows, report)``: ``report["station_y_gap"]`` lists, per station, how far the stations of the side plan are from those of the top plan (mm).
    ``PlanError`` when the points cannot make a wing (an odd number, fewer than two stations, stations that do not go outward along +Y, a trailing
    edge in front of the leading edge). ``axis``: ``"y"`` (a wing or a stabiliser read on the top plan: the span goes along Y) or ``"z"`` (a fin read
    on the front plan: the span goes up along Z); ``report["origin"]`` is the point of the root leading edge, where the surface starts in the model."""
    if len(points) < 4 or len(points) % 2:
        raise PlanError(translate("PlanTrace", "a wing needs the leading and the trailing edge of at least two stations (an even number of points, at least 4): %d given") % len(points))
    stations = [(points[i], points[i + 1]) for i in range(0, len(points), 2)]
    along = (lambda p: p.z) if axis == "z" else (lambda p: p.y)
    ys = [(along(le) + along(te)) / 2.0 for le, te in stations]
    for i, ((le, te), y) in enumerate(zip(stations, ys)):
        if te.x - le.x <= 0:
            raise PlanError(translate("PlanTrace", "station %d: the trailing edge is not behind the leading edge (X: %.1f then %.1f)") % (i + 1, le.x, te.x))
        if i and y <= ys[i - 1] + tolerance:
            raise PlanError(translate("PlanTrace", "station %d is not further out than station %d (%.1f then %.1f): click the stations from the root to the tip") % (i + 1, i, ys[i - 1], y))
    if side_points is not None and len(side_points) != len(stations):
        raise PlanError(translate("PlanTrace", "the side plan needs one point per station (%d), %d given") % (len(stations), len(side_points)))
    rows = []
    for i in range(len(stations) - 1):
        (le0, te0), (le1, te1) = stations[i], stations[i + 1]
        rows.append({
            "span": ys[i + 1] - ys[i],
            "root_chord": te0.x - le0.x,
            "tip_chord": te1.x - le1.x,
            "sweep": le1.x - le0.x,
            "dihedral": (side_points[i + 1].z - side_points[i].z) if side_points is not None else 0.0,
            "twist": 0.0,
            "ribs": ribs,
        })
    report = {"origin": stations[0][0], "station_y_gap": [abs(sp.y - y) for sp, y in zip(side_points, ys)] if side_points is not None else []}
    return rows, report


def toAxis(rows, report, axis, least):
    """The rows of a surface whose root was clicked away from the axis of the aircraft (where it meets the fuselage): the first panel is carried
    on to the axis, along its own leading and trailing edges. ``axis``: the y of the axis on the plan; ``least``: under this distance the root
    is on it already. Returns ``(rows, origin, rise)``: the root leading edge on the axis, and how far below the clicked root it is (dihedral)."""
    origin = report["origin"]
    off = origin.y - axis
    if off <= least:
        return rows, FreeCAD.Vector(origin.x, axis, origin.z), 0.0
    first = dict(rows[0])
    k = off / first["span"]
    moved = FreeCAD.Vector(origin.x - first["sweep"] * k, axis, origin.z)
    rise = first["dihedral"] * k
    first["root_chord"] = max(first["root_chord"] + (first["root_chord"] - first["tip_chord"]) * k, 1.0)
    for key in ("span", "sweep", "dihedral"):
        first[key] *= 1.0 + k
    return [first] + list(rows[1:]), moved, rise


def surfacePlans(found, role):
    """The plans a surface is read on: ``(plan of the planform, plan of the dihedral or None, axis)``. A wing and a stabiliser: the top plan and the
    side plan (the dihedral), span along Y; a fin: the front plan (the profile of the aircraft), span up along Z. ``PlanError`` names the missing plan."""
    if role == "fin":
        if "front" not in found:
            raise PlanError(translate("PlanTrace", "a fin is read on the front plan (the profile of the aircraft): there is none"))
        return found["front"], None, "z"
    if "top" not in found:
        raise PlanError(translate("PlanTrace", "there is no top plan"))
    return found["top"], found.get("side"), "y"


def surfacePlacement(role, origin):
    """The placement of the frame of a surface whose root leading edge is at ``origin`` (read on the plans): a fin has its span axis turned up (90
    degrees about X), a wing and a stabiliser are only moved."""
    rotation = FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), 90) if role == "fin" else FreeCAD.Rotation()
    point = FreeCAD.Vector(origin.x, 0.0, origin.z) if role == "fin" else FreeCAD.Vector(origin.x, origin.y, origin.z)
    return FreeCAD.Placement(point, rotation)


class PlanformTracer:
    """Click the points of ``planformRows`` with a ``PointCollector``: the leading then the trailing edge of each station on the top plan (the profile for a fin: ``axis``
    ``"z"``) and, when there is a side plan, a point per station on it. Each point can be redone from the list of the panel on the screen; **Validate** turns the points
    into rows and calls ``done(rows, report)``; the rows are refused (stations in the wrong order...) with the reason in the panel and the points kept.
    ``prompt(text)`` shows what the next click is (the status line); ``cancelled()`` when Escape is pressed."""

    def __init__(self, gui_view, top_plane, panels, side_plane=None, done=None, prompt=None, cancelled=None, axis="y"):
        import FreeCADGui

        from .pointCollector import PointCollector

        self.top, self.side, self.panels, self.axis, self.done = top_plane, side_plane, panels, axis, done
        names = {"top": translate("PlanTrace", "Top plan"), "front": translate("PlanTrace", "Profile"), "side": translate("PlanTrace", "Nose-on plan")}
        steps = [(top_plane, "%s: %s" % (names.get(top_plane.PlanView, top_plane.Label), label)) for label in stationLabels(panels)]
        if side_plane is not None:
            steps += [(side_plane, translate("PlanTrace", "Nose-on plan: the wing at station %d of %d") % (i + 1, panels + 1)) for i in range(panels + 1)]
        self.collector = PointCollector(gui_view, steps, self._finish, prompt, cancelled, title=translate("PlanTrace", "Read the shape off the plans"),
                                        explanation=translate("PlanTrace", "For each station, from the root to the tip, click the front edge (leading edge) then the rear edge (trailing edge) on the plan. The wheel zooms."),
                                        main=FreeCADGui.getMainWindow(), draw=planformOutline(panels))

    def _finish(self, points):
        count = 2 * (self.panels + 1)
        rows, report = planformRows(list(points[:count]), list(points[count:]) or None, axis=self.axis)
        if self.done:
            self.done(rows, report)
