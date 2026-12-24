"""3D handles on the wing (roadmap 8.1.6): an orange ball on the tip of every panel (the junction with the next panel; the tip of the wing for
the last one). Drag it along the span: the *span* of that panel changes, through the same code as the Wing panel (``panelEdit.setField``),
in ONE undo step per drag. Escape during a drag takes it back.

The Wing panel (``wingDock``) owns them: it calls ``sync(wing)`` when it shows a wing and ``sync(None)`` when it shows nothing, hides or is
removed. Nothing here is saved in the document: the balls are Coin3D nodes of the view's scene graph. Without an interface everything is a no-op.
Spike and limits: ``docs/SPIKE_8.1.6_HANDLES.md``.
"""

__title__ = "AirPlaneDesign - 3D handles of the wing"

import math
import traceback

import FreeCAD
from PySide import QtCore

from airplanedesign.i18n import translate

try:
    import FreeCADGui
    from pivy import coin
except ImportError:  # pragma: no cover - no interface (freecadcmd): the handles do nothing
    FreeCADGui = None
    coin = None

from . import panelEdit as PE
from . import wingDockModel as M

RADIUS_PIXELS = 7.0  # the ball keeps this size on the screen whatever the zoom
PICK_PIXELS = 9.0  # a press this close to the centre of a ball (logical pixels) takes it
COLOR = (1.0, 0.45, 0.0)
COLOR_ACTIVE = (1.0, 0.85, 0.1)

_state = {"handles": None}
_listener = [None]


def available():
    return coin is not None and FreeCADGui is not None and getattr(FreeCAD, "GuiUp", False)


def tips(wing):
    """Where the handle of each panel sits, in the global frame: on the leading edge of the panel's tip rib, above the wing (so that it
    is in the open and a click on it does not pick the wing). The bounding box is used: a rib with cut-outs is a Compound, which has no
    ``CenterOfMass``."""
    points = []
    for panel in wing.WingPanels:
        box = panel.Ribs[-1].Shape.BoundBox
        lift = max(5.0, 0.15 * box.XLength)
        points.append(FreeCAD.Vector(box.XMin, (box.YMin + box.YMax) / 2.0, box.ZMax + lift))
    return points


def closestParam(origin, direction, axisPoint, axisDir):
    """Parameter ``t`` of the point of the line ``axisPoint + t * axisDir`` nearest to the ray ``origin + s * direction`` (None if parallel)."""
    w0 = axisPoint - origin
    a, b, c = direction.dot(direction), direction.dot(axisDir), axisDir.dot(axisDir)
    d, e = direction.dot(w0), axisDir.dot(w0)
    den = a * c - b * b
    if abs(den) < 1e-12:
        return None
    return (a * e - b * d) / den


class Handles:
    def __init__(self, view, wing):
        self.view = view
        self.viewer = view.getViewer()
        self.sg = view.getSceneGraph()
        self.wing = wing
        self.nodes = []  # (separator, translation, sphere, material) per panel
        self.root = coin.SoAnnotation()  # drawn over the wing, never hidden by it
        self.root.setName("APD_wing_handles")
        self.sg.addChild(self.root)
        self.drag = None
        self.sensor = None
        self.camera = None
        # The mouse is caught on the 3D widget, before FreeCAD's navigation style: the Touchpad style (and others) turns a left press into a
        # selection rectangle and the scene graph never sees it.
        self.widget = view.graphicsView().viewport()
        self.filter = _MouseFilter(self)
        self.widget.installEventFilter(self.filter)
        self.rebuild(wing)

    # ------------------------------------------------------------------ nodes
    def rebuild(self, wing):
        self.wing = wing
        try:
            points = tips(wing)
        except Exception:  # noqa: BLE001 - a wing being rebuilt: keep what is there, but say why when there is nothing to show
            if not self.nodes:
                FreeCAD.Console.PrintWarning("Wing handles: not shown: %s\n" % traceback.format_exc().splitlines()[-1])
            return
        if len(points) != len(self.nodes):
            self.root.removeAllChildren()
            self.nodes = []
            for _ in points:
                sep, pos, mat, ball = coin.SoSeparator(), coin.SoTranslation(), coin.SoMaterial(), coin.SoSphere()
                mat.diffuseColor.setValue(*COLOR)
                mat.emissiveColor.setValue(*COLOR)
                for node in (mat, pos, ball):
                    sep.addChild(node)
                self.root.addChild(sep)
                self.nodes.append((sep, pos, ball, mat))
        for (_sep, pos, _ball, _mat), point in zip(self.nodes, points):
            pos.translation.setValue(point.x, point.y, point.z)
        self._attachCamera()
        self.rescale()

    def _attachCamera(self):
        camera = self.viewer.getSoRenderManager().getCamera()
        if camera is self.camera and self.sensor is not None:
            return
        self._detachCamera()
        self.camera = camera
        if camera is not None:
            self.sensor = coin.SoNodeSensor(lambda *args: self.rescale(), None)
            self.sensor.attach(camera)

    def _detachCamera(self):
        if self.sensor is not None:
            self.sensor.detach()
        self.sensor = self.camera = None

    def rescale(self):
        """Radius = ``RADIUS_PIXELS`` on the screen for every ball (the size of one pixel at the ball)."""
        manager = self.viewer.getSoRenderManager()
        camera = manager.getCamera()
        if camera is None:
            return
        pixels = max(1.0, float(manager.getViewportRegion().getViewportSizePixels()[1]))
        for _sep, pos, ball, _mat in self.nodes:
            if camera.isOfType(coin.SoOrthographicCamera.getClassTypeId()):
                world = camera.height.getValue() / pixels
            else:
                distance = (coin.SbVec3f(*pos.translation.getValue().getValue()) - camera.position.getValue()).length()
                world = 2.0 * distance * math.tan(camera.heightAngle.getValue() / 2.0) / pixels
            ball.radius.setValue(RADIUS_PIXELS * world)

    def remove(self):
        if self.drag is not None:
            self._endDrag(commit=False)
        self._detachCamera()
        try:
            self.widget.removeEventFilter(self.filter)
        except Exception:  # noqa: BLE001 - the view is already closed
            pass
        try:
            self.sg.removeChild(self.root)
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------ picking and dragging
    def _pick(self, position):
        """The index of the handle under ``position`` (Coin pixels), or None. Done by projecting the centre of each ball to the screen: a
        ``SoRayPickAction`` returned nothing on FreeCAD's scene graph, even over a ball that is drawn."""
        manager = self.viewer.getSoRenderManager()
        region = manager.getViewportRegion()
        width, height = region.getViewportSizePixels()
        volume = manager.getCamera().getViewVolume(region.getViewportAspectRatio())
        best, best_distance = None, PICK_PIXELS * self.widget.devicePixelRatioF()
        for i, (_sep, pos, _ball, _mat) in enumerate(self.nodes):
            screen = volume.projectToScreen(coin.SbVec3f(*pos.translation.getValue().getValue()))
            distance = math.hypot(screen[0] * width - position[0], screen[1] * height - position[1])
            if distance <= best_distance:
                best, best_distance = i, distance
        return best

    def _ray(self, position):
        manager = self.viewer.getSoRenderManager()
        region = manager.getViewportRegion()
        width, height = region.getViewportSizePixels()
        volume = manager.getCamera().getViewVolume(region.getViewportAspectRatio())
        line = volume.projectPointToLine(coin.SbVec2f(position[0] / float(width), position[1] / float(height)))
        p0, p1 = (line[0], line[1]) if isinstance(line, (tuple, list)) else (line.getPosition(), line.getPosition() + line.getDirection())
        origin = FreeCAD.Vector(*p0.getValue())
        return origin, FreeCAD.Vector(*p1.getValue()) - origin

    def _param(self, position):
        """Where the mouse is along the span axis, measured from the handle being dragged (None when the view looks along the span)."""
        origin, direction = self._ray(position)
        axis = self.wing.Placement.Rotation.multVec(FreeCAD.Vector(0, 1, 0))
        return closestParam(origin, direction, tips(self.wing)[self.drag["index"]], axis)

    def _beginDrag(self, index, position):
        panel = list(self.wing.WingPanels)[index]
        self.drag = {"index": index, "panel": panel}
        offset = self._param(position)
        if offset is None:
            self.drag = None
            return False
        from airplanedesign.undo import Step

        step = Step(self.wing.Document, translate("WingHandles", "Move a junction: %s") % panel.Label)
        step.begin()
        self.drag.update(step=step, offset=offset)
        self._color(index, COLOR_ACTIVE)
        return True

    def _move(self, position):
        drag = self.drag
        t = self._param(position)  # from the handle where it is now: the mouse offset minus where it grabbed it is the move to make
        if t is None:
            return
        span = PE.geometryOf(self.wing, drag["panel"])["span"]
        try:
            PE.setField(self.wing, drag["panel"], "span", span + t - drag["offset"])
            drag["step"].refresh()
        except PE.PanelEditError as exc:
            FreeCAD.Console.PrintMessage("%s\n" % exc)  # out of range: the handle stays where it was
            return
        self.rebuild(self.wing)
        _notify()

    def _endDrag(self, commit):
        drag, self.drag = self.drag, None
        if drag is None:
            return
        self._color(drag["index"], COLOR)
        try:
            drag["step"].commit() if commit else drag["step"].abort()
        except Exception as exc:  # noqa: BLE001 - the step aborted itself
            FreeCAD.Console.PrintError("Wing handles: %s\n" % exc)
        if M.isAlive(self.wing):
            self.rebuild(self.wing)
        _notify()

    def _color(self, index, rgb):
        if 0 <= index < len(self.nodes):
            self.nodes[index][3].diffuseColor.setValue(*rgb)
            self.nodes[index][3].emissiveColor.setValue(*rgb)

    def _coin(self, event):
        """The position of a Qt mouse event in the pixels of the Coin viewport (device pixels, origin at the bottom left)."""
        point = event.position()
        ratio = self.widget.devicePixelRatioF()
        height = self.viewer.getSoRenderManager().getViewportRegion().getViewportSizePixels()[1]
        return (point.x() * ratio, height - 1 - point.y() * ratio)

    def handle(self, event):
        """Called for every event of the 3D widget; True when the handles take it (the widget then never sees it)."""
        kind = event.type()
        types = QtCore.QEvent.Type
        try:
            if kind == types.MouseButtonPress and event.button() == QtCore.Qt.LeftButton and self.drag is None:
                if event.modifiers() != QtCore.Qt.NoModifier:
                    return False
                position = self._coin(event)
                index = self._pick(position)
                return index is not None and self._beginDrag(index, position)
            if self.drag is None:
                return False
            if kind == types.MouseMove:
                self._move(self._coin(event))
                return True
            if kind == types.MouseButtonRelease and event.button() == QtCore.Qt.LeftButton:
                self._endDrag(commit=True)
                return True
            if kind == types.KeyPress and event.key() == QtCore.Qt.Key_Escape:
                self._endDrag(commit=False)
                return True
        except Exception:  # noqa: BLE001 - never raise into Qt
            FreeCAD.Console.PrintError("Wing handles: %s\n" % traceback.format_exc())
            if self.drag is not None:
                self._endDrag(commit=False)
        return False


class _MouseFilter(QtCore.QObject):
    def __init__(self, handles):
        super().__init__()
        self.handles = handles

    def eventFilter(self, obj, event):
        return self.handles.handle(event)


def _notify():
    if _listener[0] is not None:
        try:
            _listener[0]()
        except Exception:  # noqa: BLE001
            FreeCAD.Console.PrintError("Wing handles: %s\n" % traceback.format_exc())


def onChange(listener):
    """``listener()`` is called after a drag changed the wing (the dock redraws its numbers); None removes it."""
    _listener[0] = listener


def current():
    return _state["handles"]


def clear():
    handles, _state["handles"] = _state["handles"], None
    if handles is not None:
        handles.remove()


def sync(wing):
    """Show the handles of ``wing`` in its document's 3D view, or none when ``wing`` is None / cannot be edited."""
    if not available():
        return
    try:
        if wing is None or not M.isAlive(wing) or not M.isReadable(wing) or not PE.editableGeometry(wing)[0]:
            clear()
            return
        view = FreeCADGui.getDocument(wing.Document.Name).ActiveView
        if not hasattr(view, "getSceneGraph"):
            clear()
            return
        handles = _state["handles"]
        if handles is not None and handles.drag is not None:
            return  # a drag is moving them
        if handles is None or handles.view is not view:
            clear()
            _state["handles"] = Handles(view, wing)
        else:
            handles.rebuild(wing)
    except Exception:  # noqa: BLE001 - the handles are a convenience: never break the dock
        FreeCAD.Console.PrintError("Wing handles: %s\n" % traceback.format_exc())
        clear()
