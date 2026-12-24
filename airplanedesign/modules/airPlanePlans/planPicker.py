"""Click points on a plan image in the 3D view (roadmap 8.3.2; 8.3.3 picks the points of the wing the same way).

``PlanPicker(view, plane, count, done)`` waits for ``count`` left clicks on the 3D view; each click is turned into the world point where the ray of the
mouse meets the plane of the plan, and a small marker is drawn there. The clicks are taken on the widget of the view before FreeCAD's navigation (as
the wing handles do: the Touchpad style would turn them into a selection rectangle); a click that moves more than a few pixels is not a click, a drag
with another button still turns the view. Escape cancels. ``done(points)`` is called with the world points when the last one is clicked,
``cancelled()`` when Escape is pressed.
"""

__title__ = "AirPlaneDesign - picking points on a plan image"

import traceback

import FreeCAD
from PySide import QtCore

try:
    from pivy import coin
except ImportError:  # pragma: no cover - no interface
    coin = None

CLICK_PIXELS = 5  # a press and a release closer than this (logical pixels) make a click
MARKER_FRACTION = 0.006  # radius of a marker: this fraction of the height of the view


def planeHit(origin, direction, point, normal):
    den = direction.dot(normal)
    if abs(den) < 1e-9:
        return None
    return origin + direction * ((point - origin).dot(normal) / den)


class PlanPicker:
    def __init__(self, view, plane, count, done, cancelled=None):
        self.view, self.plane, self.count, self.done, self.cancelled = view, plane, count, done, cancelled
        self.viewer = view.getViewer()
        self.sg = view.getSceneGraph()
        self.points = []
        self.ray = None
        self.root = coin.SoAnnotation()
        self.root.pickCulling.setValue(coin.SoSeparator.OFF)  # a ray that misses the markers must still pass the callback that reads the ray
        grab = coin.SoCallback()
        grab.setCallback(self._grabRay)
        self.root.addChild(grab)
        self.sg.addChild(self.root)
        self.widget = view.graphicsView().viewport()
        self.filter = _Filter(self)
        self.widget.installEventFilter(self.filter)
        self.pressed = None
        self.finished = False

    # ------------------------------------------------------------------ the ray of a mouse position
    def _grabRay(self, data, action):
        if not action.isOfType(coin.SoRayPickAction.getClassTypeId()):
            return
        try:
            line = coin.cast(action, "SoRayPickAction").getLine()  # in the world frame: first node of a group that has no transform
            self.ray = (FreeCAD.Vector(*line.getPosition().getValue()), FreeCAD.Vector(*line.getDirection().getValue()))
        except Exception:  # noqa: BLE001
            FreeCAD.Console.PrintError("Plan picker: %s\n" % traceback.format_exc())

    def _coin(self, event):
        point = event.position()
        ratio = self.widget.devicePixelRatioF()
        height = self.viewer.getSoRenderManager().getViewportRegion().getViewportSizePixels()[1]
        return (point.x() * ratio, height - 1 - point.y() * ratio)

    def worldPoint(self, position):
        """Where the mouse ray at ``position`` (Coin pixels) meets the plane of the plan, or None."""
        manager = self.viewer.getSoRenderManager()
        action = coin.SoRayPickAction(manager.getViewportRegion())
        action.setPoint(coin.SbVec2s(int(position[0]), int(position[1])))
        self.ray = None
        action.apply(manager.getSceneGraph())  # the action stays alive while the callback reads it
        if self.ray is None:
            return None
        normal = self.plane.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
        return planeHit(self.ray[0], self.ray[1], self.plane.Placement.Base, normal)

    # ------------------------------------------------------------------ markers and events
    def _marker(self, point):
        height = self.viewer.getSoRenderManager().getCamera()
        seen = height.height.getValue() if height is not None and hasattr(height, "height") else 1000.0
        sep, move, sphere = coin.SoSeparator(), coin.SoTranslation(), coin.SoSphere()
        colour = coin.SoBaseColor()
        colour.rgb.setValue(1.0, 0.2, 0.2)
        move.translation.setValue(point.x, point.y, point.z)
        sphere.radius.setValue(MARKER_FRACTION * seen)
        for node in (colour, move, sphere):
            sep.addChild(node)
        self.root.addChild(sep)

    def add(self, point):
        self.points.append(point)
        self._marker(point)
        if len(self.points) >= self.count:
            self.finish()

    def finish(self):
        points = list(self.points)
        self.close()
        self.done(points)

    def cancel(self):
        self.close()
        if self.cancelled is not None:
            self.cancelled()

    def close(self):
        if self.finished:
            return
        self.finished = True
        try:
            self.widget.removeEventFilter(self.filter)
        except Exception:  # noqa: BLE001 - the view is already closed
            pass
        try:
            self.sg.removeChild(self.root)
        except Exception:  # noqa: BLE001
            pass

    def handle(self, event):
        """True when the picker takes the event (the widget then never sees it)."""
        kind = event.type()
        types = QtCore.QEvent.Type
        try:
            if kind == types.MouseButtonPress and event.button() == QtCore.Qt.LeftButton and event.modifiers() == QtCore.Qt.NoModifier:
                self.pressed = event.position()
                return True
            if kind == types.MouseButtonRelease and event.button() == QtCore.Qt.LeftButton and self.pressed is not None:
                moved = (event.position() - self.pressed).manhattanLength()
                self.pressed = None
                if moved <= CLICK_PIXELS:
                    point = self.worldPoint(self._coin(event))
                    if point is not None:
                        self.add(point)
                return True
            if kind == types.KeyPress and event.key() == QtCore.Qt.Key_Escape:
                self.cancel()
                return True
        except Exception:  # noqa: BLE001 - never raise into Qt
            FreeCAD.Console.PrintError("Plan picker: %s\n" % traceback.format_exc())
            self.cancel()
        return False


class _Filter(QtCore.QObject):
    def __init__(self, picker):
        super().__init__()
        self.picker = picker

    def eventFilter(self, obj, event):
        return self.picker.handle(event)
