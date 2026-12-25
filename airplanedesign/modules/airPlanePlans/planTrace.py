"""Read the planform of a wing off the plans (roadmap 8.3.3): the points clicked on the plans become the rows of the wizard table.

On the **top plan** the user clicks, for each station of the wing (the root, every junction, the tip), the **leading edge** then the **trailing edge**:
``2 * (panels + 1)`` points, root first. ``planformRows`` turns them into one row per panel: the span (along Y, from one station to the next), the root
chord and the tip chord, the sweep (how far the leading edge goes back in X). On the **side plan** (Y to the right, Z up: the front view of the
aircraft) one click per station, anywhere on the wing at that station, gives the **dihedral** of each panel (the rise from one station to the next);
the Y of these clicks is compared with the stations of the top plan, so that a plan that is badly drawn or badly calibrated shows.

The plans have to be calibrated first (``planScale``): the numbers are read in millimetres in the model. ``PlanformTracer`` runs the clicks (a status
line says which point is next); the conversion itself needs no interface.
"""

__title__ = "AirPlaneDesign - reading a planform off the plans"

import FreeCAD

from airplanedesign.i18n import translate

from .planImages import PlanError

DEFAULT_RIBS = 2  # intermediate ribs given to each panel (the table lets the user change it)


def stationLabels(panels):
    """What the user is asked to click, in order: ``["Root, leading edge", "Root, trailing edge", "Junction 1, leading edge", ..., "Tip, trailing edge"]``."""
    names = [translate("PlanTrace", "Root")] + [translate("PlanTrace", "Junction %d") % i for i in range(1, panels)] + [translate("PlanTrace", "Tip")]
    out = []
    for name in names:
        out += ["%s, %s" % (name, translate("PlanTrace", "leading edge")), "%s, %s" % (name, translate("PlanTrace", "trailing edge"))]
    return out


def planformRows(points, side_points=None, ribs=DEFAULT_RIBS, tolerance=0.5):
    """The rows of the wizard table from the clicked points. ``points``: the world points of the top plan, ``2 * (panels + 1)`` of them (leading
    edge, trailing edge, station by station from the root). ``side_points``: optionally one world point per station on the side plan. Returns
    ``(rows, report)``: ``report["station_y_gap"]`` lists, per station, how far the stations of the side plan are from those of the top plan (mm).
    ``PlanError`` when the points cannot make a wing (an odd number, fewer than two stations, stations that do not go outward along +Y, a trailing
    edge in front of the leading edge)."""
    if len(points) < 4 or len(points) % 2:
        raise PlanError(translate("PlanTrace", "a wing needs the leading and the trailing edge of at least two stations (an even number of points, at least 4): %d given") % len(points))
    stations = [(points[i], points[i + 1]) for i in range(0, len(points), 2)]
    ys = [(le.y + te.y) / 2.0 for le, te in stations]
    for i, ((le, te), y) in enumerate(zip(stations, ys)):
        if te.x - le.x <= 0:
            raise PlanError(translate("PlanTrace", "station %d: the trailing edge is not behind the leading edge (X: %.1f then %.1f)") % (i + 1, le.x, te.x))
        if i and y <= ys[i - 1] + tolerance:
            raise PlanError(translate("PlanTrace", "station %d is not further out than station %d (Y: %.1f then %.1f): click the stations from the root to the tip") % (i + 1, i, ys[i - 1], y))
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
    report = {"station_y_gap": [abs(sp.y - y) for sp, y in zip(side_points, ys)] if side_points is not None else []}
    return rows, report


class PlanformTracer:
    """The clicks of ``planformRows``: first the top plan, then (when there is a side plan) the side plan; ``done(rows, report)`` at the end.
    ``prompt(text)`` shows what the next click is (the status line); ``cancelled()`` when Escape is pressed."""

    def __init__(self, gui_view, top_plane, panels, side_plane=None, done=None, prompt=None, cancelled=None):
        from .planPicker import PlanPicker

        self.gui_view, self.top, self.side, self.panels = gui_view, top_plane, side_plane, panels
        self.done, self.prompt, self.cancelled = done, prompt or (lambda text: None), cancelled or (lambda: None)
        self.labels = stationLabels(panels)
        self.top_points = []
        self._lookAt(top_plane)
        self.picker = PlanPicker(gui_view, top_plane, len(self.labels), self._topDone, self._cancel, onPoint=self._topPoint)
        self.prompt(self._say(0))

    def _lookAt(self, plane):
        """Look at ``plane`` straight on (the side plan is edge-on from above)."""
        from .planCommand import VIEW_COMMANDS

        try:
            getattr(self.gui_view, VIEW_COMMANDS[plane.PlanView])()
            self.gui_view.fitAll()
        except Exception:  # noqa: BLE001 - a view without these commands (tests): the caller sets the view
            pass

    def _say(self, index):
        return translate("PlanTrace", "Top plan: click %s (%d of %d) - Escape cancels") % (self.labels[index], index + 1, len(self.labels))

    def _topPoint(self, index, point):
        if index + 1 < len(self.labels):
            self.prompt(self._say(index + 1))

    def _topDone(self, points):
        self.top_points = list(points)
        if self.side is None:
            self._finish(None)
            return
        from .planPicker import PlanPicker

        stations = self.panels + 1
        self._lookAt(self.side)
        self.side_labels = [translate("PlanTrace", "Side plan: click the wing at station %d of %d (the root is 1) - Escape cancels") % (i + 1, stations) for i in range(stations)]
        self.picker = PlanPicker(self.gui_view, self.side, stations, self._finish, self._cancel,
                                 onPoint=lambda i, p: self.prompt(self.side_labels[i + 1]) if i + 1 < stations else None)
        self.prompt(self.side_labels[0])

    def _finish(self, side_points):
        self.prompt("")
        try:
            rows, report = planformRows(self.top_points, side_points)
        except PlanError as exc:
            FreeCAD.Console.PrintError("%s\n" % exc)
            self.cancelled()
            return
        if self.done:
            self.done(rows, report)

    def _cancel(self):
        self.prompt("")
        self.cancelled()
