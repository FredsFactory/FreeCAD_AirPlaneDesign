"""Click a list of points on the plans, and be able to redo any of them before it counts (roadmap 0.8.4).

``PointCollector(view, steps, finish, ...)``: ``steps`` is the list of the points to click, ``[(plan, label), ...]`` (the plan the point is clicked on, and what it is). The points
are only COLLECTED: nothing is applied while they are clicked, so any point can be clicked again. The panel on the screen (``PickGuide``) lists them; a point that is
done (ticked) can be clicked in the list to enter it again; when all are entered the **Validate** button calls ``finish(points)`` (the points as world points, in order).
If ``finish`` raises (a refused value: stations in the wrong order), the message is shown in the panel and the points stay: redo the wrong one and validate again.

After a point entered again the sequence does **not** go on by itself: the panel waits, the user picks another point of the list or presses *Resume the sequence*.

While no click is awaited (all entered, or the sequence waits), a point can also be **dragged** with the mouse on its plan; what ``draw`` makes of the
points follows. Escape takes the drag back. *Other plan* looks at the next plan of the step (a point can only be dragged where its plan is seen).

``cursor`` is the point being entered (None while the panel waits), ``reached`` how many were entered for the first time. A point is marked in the 3D view by a sphere (red, orange while it is redone).
``feed(points)`` answers the next clicks without the mouse (the tests). Escape (in the 3D view) or the Cancel button ends it: ``cancelled()``.
"""

__title__ = "AirPlaneDesign - collecting points on the plans"

import traceback

import FreeCAD
from PySide import QtCore

from airplanedesign.i18n import translate

try:
    from pivy import coin
except ImportError:  # pragma: no cover - no interface
    coin = None

MARKER_FRACTION = 0.006  # radius of a marker: this fraction of the height of the view
PICK_PIXELS = 7.0  # a press this close to a marker (logical pixels) takes it
LINE_COLOR = (0.2, 0.5, 1.0)


class PointCollector:
    """``draw(points) -> (lines, points)``: what to show from the points entered so far (lines as pairs, and points that are only shown, in blue).
    ``initial``: the points entered before (world points, one per step): they are shown as entered, the user redoes what is wrong and validates."""

    def __init__(self, view, steps, finish, prompt=None, cancelled=None, finished=None, title="", explanation="", main=None, initial=None, draw=None):
        from .pickGuide import PickGuide

        self.view, self.steps, self.finish = view, list(steps), finish
        self.prompt = prompt or (lambda text: None)
        self.cancelled, self.finished = cancelled or (lambda: None), finished or (lambda: None)
        self.points = [None] * len(self.steps)
        self.cursor, self.reached = 0, 0
        self.picker, self.last_plan, self.closed = None, None, False
        self.marks = {}
        self.draw, self.extra, self.shown = draw, coin.SoSeparator(), ([], [])
        self.root = coin.SoAnnotation()
        self.root.pickCulling.setValue(coin.SoSeparator.OFF)
        self.scene = view.getSceneGraph()
        self.scene.addChild(self.root)
        self.root.addChild(self.extra)
        self.dragging, self.widget, self.filter = None, None, None
        plans = {plan.Name for plan, _label in self.steps if hasattr(plan, "Name")}
        self.guide = PickGuide(main, title, [label for _plan, label in self.steps], explanation, cancel=self.cancel, select=self.edit, validate=self.validate, resume=self.resume,
                               otherPlan=self.otherPlan if len(plans) > 1 else None)
        try:
            self.widget = view.graphicsView().viewport()
            self.filter = _Filter(self)
            self.widget.installEventFilter(self.filter)
        except AttributeError:  # a view without a widget (tests)
            self.widget = None
        if initial is not None and len(initial) == len(self.steps) and self.steps:
            self._look(self.steps[0][0])
            self.points, self.reached, self.cursor = list(initial), len(self.steps), len(self.steps)
            for index, point in enumerate(self.points):
                self._mark(index, point)
            self._decorate()
        self._arm()

    # ------------------------------------------------------------------ what is entered
    def entered(self):
        """The indexes of the points that were entered."""
        return {i for i, p in enumerate(self.points) if p is not None}

    def complete(self):
        return all(p is not None for p in self.points)

    def _show(self):
        self.guide.setCurrent(self.cursor, self.entered())
        self.guide.setReady(self.complete())

    def _look(self, plan):
        """Look at ``plan`` straight on, but do not reset the view for the next point of the same plan."""
        from .planCommand import VIEW_COMMANDS

        if plan is self.last_plan:
            return
        try:
            getattr(self.view, VIEW_COMMANDS[plan.PlanView])()
            self.view.fitAll()
        except Exception:  # noqa: BLE001 - a view without these commands (tests)
            pass
        self.last_plan = plan

    def _arm(self):
        """Wait for the click of the point ``cursor`` (nothing when all are entered: the user validates or redoes one)."""
        from .planPicker import PlanPicker

        if self.picker is not None:
            self.picker.close()
            self.picker = None
        self._colour()
        self._show()
        if self.cursor is None:
            self.prompt(translate("PointCollector", "Point taken again: choose another point in the list, or Resume the sequence."))
            return
        if self.cursor >= len(self.steps):
            self.prompt(translate("PointCollector", "All the points are entered: Validate, or click a point of the list to redo it."))
            return
        plan, label = self.steps[self.cursor]
        self._look(plan)
        self.prompt(translate("PointCollector", "Point %d of %d: %s - Escape cancels") % (self.cursor + 1, len(self.steps), label))
        self.picker = PlanPicker(self.view, plan, 1, self._got, self.cancel)

    # ------------------------------------------------------------------ the clicks
    def _got(self, points):
        """The point ``cursor`` was clicked."""
        self.picker = None
        index = self.cursor
        self.points[index] = points[0]
        self._mark(index, points[0])
        self._decorate()
        first_time = index == self.reached
        if first_time:
            self.reached += 1
        if self.complete():
            self.cursor = len(self.steps)  # nothing left to enter
        else:
            self.cursor = self.reached if first_time else None  # a point taken again: the user says what comes next
        self._arm()

    def edit(self, index):
        """Enter the point ``index`` again (the list of the panel calls it). Only a point that was entered, or the next one of the sequence."""
        if self.closed or index < 0 or index >= len(self.steps) or index > self.reached or index == self.cursor:
            return False
        self.cursor = index
        self._arm()
        return True

    def resume(self):
        """Go on with the first point not entered (the button of the panel). Returns True when there was a sequence to resume."""
        if self.closed or self.cursor is not None:
            return False
        self.cursor = self.reached
        self._arm()
        return True

    # ------------------------------------------------------------------ moving a point entered
    def draggable(self):
        """True while no click is awaited: the points can be moved."""
        return not self.closed and self.picker is None and bool(self.entered())

    def move(self, index, point):
        """Put the point ``index``, already entered, at the world point ``point`` (a drag does it). Returns True when it was moved."""
        if not self.draggable() or index not in self.entered():
            return False
        self.points[index] = point
        self._mark(index, point)
        self._colour()
        self._decorate()
        return True

    def otherPlan(self):
        """Look at the next plan of the step (the button of the panel)."""
        plans = []
        for plan, _label in self.steps:
            if plan not in plans:
                plans.append(plan)
        at = plans.index(self.last_plan) if self.last_plan in plans else -1
        self._look(plans[(at + 1) % len(plans)])

    def _position(self, event):
        """A mouse event in the pixels of the Coin viewport (device pixels, origin at the bottom left)."""
        ratio = self.widget.devicePixelRatioF()
        height = self.view.getViewer().getSoRenderManager().getViewportRegion().getViewportSizePixels()[1]
        return (event.position().x() * ratio, height - 1 - event.position().y() * ratio)

    def _markerAt(self, position):
        """The index of the point whose marker is under ``position``, or None."""
        manager = self.view.getViewer().getSoRenderManager()
        action = coin.SoRayPickAction(manager.getViewportRegion())
        action.setPoint(coin.SbVec2s(int(position[0]), int(position[1])))
        action.setRadius(PICK_PIXELS * self.widget.devicePixelRatioF())
        action.setPickAll(True)
        action.apply(manager.getSceneGraph())
        found = action.getPickedPointList()
        for k in range(found.getLength()):
            path = found[k].getPath()
            for index, (sep, _colour) in self.marks.items():
                if path is not None and path.findNode(sep) >= 0:
                    return index
        return None

    def _beginDrag(self, index):
        from airplanedesign.pickplane import PickPlane

        plan = self.steps[index][0]
        holder = coin.SoSeparator()
        self.root.addChild(holder)
        surface = PickPlane(self.view.getViewer(), holder)
        surface.setPlane(plan.Placement.Base, plan.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1)))
        self.dragging = (index, self.points[index], surface, holder)

    def _endDrag(self, keep):
        index, before, _surface, holder = self.dragging
        self.dragging = None
        self.root.removeChild(holder)
        if not keep:
            self.move(index, before)
        self._show()

    def handle(self, event):
        """True when a drag takes the event (the widget then never sees it)."""
        kind, types = event.type(), QtCore.QEvent.Type
        try:
            if self.dragging is None:
                if kind == types.MouseButtonPress and event.button() == QtCore.Qt.LeftButton and event.modifiers() == QtCore.Qt.NoModifier and self.draggable():
                    index = self._markerAt(self._position(event))
                    if index is not None:
                        self._beginDrag(index)
                        return True
                return False
            if kind == types.MouseMove:
                point = self.dragging[2].hit(self._position(event))
                if point is not None:
                    self.move(self.dragging[0], point)
                return True
            if kind == types.MouseButtonRelease and event.button() == QtCore.Qt.LeftButton:
                self._endDrag(keep=True)
                return True
            if kind == types.KeyPress and event.key() == QtCore.Qt.Key_Escape:
                self._endDrag(keep=False)
                return True
        except Exception:  # noqa: BLE001 - never raise into Qt
            FreeCAD.Console.PrintError("Plan points: %s\n" % traceback.format_exc())
            if self.dragging is not None:
                self._endDrag(keep=False)
        return False

    def feed(self, points):
        """Answer the next clicks with ``points`` (world points) without the mouse."""
        for point in points:
            if self.picker is None:
                raise RuntimeError("no point is waiting: all are entered, or the sequence is to be resumed")
            self.picker.close()
            self._got([point])

    # ------------------------------------------------------------------ the end
    def validate(self):
        """Apply the points (``finish``). A refused value leaves the panel open with the reason; returns True when it went through."""
        if self.closed or not self.complete():
            return False
        try:
            self.finish(list(self.points))
        except Exception as exc:  # noqa: BLE001 - a refused value (PlanError): say it, keep the points, let the user redo one
            FreeCAD.Console.PrintError("%s\n" % exc)
            self.guide.setNotice(str(exc))
            return False
        self._close()
        self.finished()
        return True

    def cancel(self):
        if self.closed:
            return
        self._close()
        self.cancelled()

    def _close(self):
        self.closed = True
        if self.widget is not None:
            try:
                self.widget.removeEventFilter(self.filter)
            except RuntimeError:  # the view is already closed
                pass
        if self.picker is not None:
            self.picker.close()
            self.picker = None
        try:
            self.scene.removeChild(self.root)
        except Exception:  # noqa: BLE001 - the view is already closed
            pass
        self.guide.close()
        self.prompt("")

    # ------------------------------------------------------------------ the markers
    def _mark(self, index, point):
        old = self.marks.pop(index, None)
        if old is not None:
            self.root.removeChild(old[0])
        camera = self.view.getViewer().getSoRenderManager().getCamera()
        seen = camera.height.getValue() if camera is not None and hasattr(camera, "height") else 1000.0
        sep, colour, move, sphere = coin.SoSeparator(), coin.SoBaseColor(), coin.SoTranslation(), coin.SoSphere()
        move.translation.setValue(point.x, point.y, point.z)
        sphere.radius.setValue(MARKER_FRACTION * seen)
        for node in (colour, move, sphere):
            sep.addChild(node)
        self.root.addChild(sep)
        self.marks[index] = (sep, colour)

    def _decorate(self):
        """Draw again what ``draw`` makes of the points."""
        if self.draw is None:
            return
        self.shown = self.draw(list(self.points))
        lines, others = self.shown
        self.extra.removeAllChildren()
        camera = self.view.getViewer().getSoRenderManager().getCamera()
        radius = MARKER_FRACTION * (camera.height.getValue() if camera is not None and hasattr(camera, "height") else 1000.0)
        for a, b, *rgb in lines:
            sep, colour, coords, line = coin.SoSeparator(), coin.SoBaseColor(), coin.SoCoordinate3(), coin.SoLineSet()
            colour.rgb.setValue(*(rgb[0] if rgb else LINE_COLOR))
            coords.point.setValues(0, 2, [(a.x, a.y, a.z), (b.x, b.y, b.z)])
            for node in (colour, coords, line):
                sep.addChild(node)
            self.extra.addChild(sep)
        for point in others:
            sep, colour, move, sphere = coin.SoSeparator(), coin.SoBaseColor(), coin.SoTranslation(), coin.SoSphere()
            colour.rgb.setValue(*LINE_COLOR)
            move.translation.setValue(point.x, point.y, point.z)
            sphere.radius.setValue(radius)
            for node in (colour, move, sphere):
                sep.addChild(node)
            self.extra.addChild(sep)

    def _colour(self):
        """Orange for the marker of the point being redone, red for the others."""
        for index, (_sep, colour) in self.marks.items():
            colour.rgb.setValue(1.0, 0.6, 0.0) if index == self.cursor else colour.rgb.setValue(1.0, 0.2, 0.2)


class _Filter(QtCore.QObject):
    def __init__(self, collector):
        super().__init__()
        self.collector = collector

    def eventFilter(self, obj, event):
        return self.collector.handle(event)
