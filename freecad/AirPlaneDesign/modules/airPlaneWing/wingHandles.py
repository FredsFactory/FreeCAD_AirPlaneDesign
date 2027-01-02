"""3D handles on the wing (roadmap 8.1.6): two balls on the tip of every panel (the junction with the next panel; the tip of the wing for the
last one), an orange one on the leading edge and a cyan one on the trailing edge, above the wing. A drag is free in the plane of the view
(Shift locks it to the main axis) and is made of the three components along the wing: along Y the *span* of the panel, along X the *sweep*
(leading edge ball) or the *tip chord* (trailing edge ball), along Z the *dihedral*. All through the same code as the Wing panel
(``panelEdit.setField``), in ONE undo step per drag. Two more balls end the list: a cyan one on the trailing edge of the root rib (along X it changes
the *root chord*) and a magenta one on the leading edge of the root, the origin of the wing: it moves the WHOLE wing, in any direction, by changing the
placement of its frame (an ``App::Part``, made on the first move if the wing has none: ``wingFrame``), for example to place the wing against a fuselage. While dragging only the ball and a ghost of the wing (a wire outline) move: the wing is
recomputed once, on release. Escape during a drag takes it back.

On a wing whose leading and trailing edges are curved (an elliptic planform) only the *dihedral* (along Z) and the move of the whole wing are possible:
the root chord ball is not drawn, and the other balls only follow the mouse along Z (so use a side or front view). The shape of the ellipse is changed with the
planform command.

The Wing panel (``wingDock``) owns them: it calls ``sync(wing)`` when it shows a wing and ``sync(None)`` when it shows nothing, hides or is
removed. Nothing here is saved in the document: the balls are Coin3D nodes of the view's scene graph. Without an interface everything is a no-op.
Spike and limits: ``docs/SPIKE_8.1.6_HANDLES.md``.
"""

__title__ = "AirPlaneDesign - 3D handles of the wing"

import math
import traceback

import FreeCAD
from PySide import QtCore

from freecad.AirPlaneDesign.i18n import translate

try:
    import FreeCADGui
    from pivy import coin
except ImportError:  # pragma: no cover - no interface (freecadcmd): the handles do nothing
    FreeCADGui = None
    coin = None

from . import panelEdit as PE
from . import wingFrame as FF
from . import wingDockModel as M

RADIUS_FRACTION = 0.008  # radius of a ball: this fraction of the height of the view at the ball (so it keeps its size on the screen at any zoom)
PICK_PIXELS = 7.0  # a press this close to a ball (logical pixels) takes it
COLOR_LE = (1.0, 0.45, 0.0)  # leading edge ball
COLOR_TE = (0.0, 0.75, 1.0)  # trailing edge ball
COLOR_ORIGIN = (1.0, 0.2, 0.85)  # the ball that moves the whole wing: no influence on any rib
COLOR_TWIST = (0.3, 0.9, 0.3)  # the ball that twists the tip of a panel
COLOR_STRUCTURE = (0.65, 0.45, 1.0)  # the balls at the two ends of a spar or a comb: the chord position there
# the chord positions (% of the local chord) a structure element has at its two ends (the wing key has one axis: both balls move it); a comb that
# stands beside a spar follows the spar: no ball
CHORD_FIELDS = {"WingSpar": ("StartChord", "EndChord"), "WingComb": ("ChordPosition", "ChordPositionEnd"), "WingKey": ("ChordPosition", "ChordPosition")}  # a key has one axis: both balls move it
TWIST_REACH = 1.1  # the twist ball sits this many chords behind the leading edge of the tip rib, on its chord line
COLOR_ACTIVE = (1.0, 0.85, 0.1)
MIN_MOVE = 1e-6

_state = {"handles": None}
_listener = [None]


def available():
    return coin is not None and FreeCADGui is not None and getattr(FreeCAD, "GuiUp", False)


def _toGlobal(wing, point):
    """``point`` (in the frame of the wing: where the shapes of its ribs are) in the global frame."""
    frame = FF.frameOf(wing)
    return frame.Placement.multVec(point) if frame is not None else point


def _rotationOf(wing):
    frame = FF.frameOf(wing)
    return frame.Placement.Rotation if frame is not None else FreeCAD.Rotation()


def capability(wing):
    """What the handles can edit on ``wing``: ``"full"`` (span, sweep, chords, dihedral), ``"z"`` (the dihedral only: curved edges) or None."""
    if PE.editableGeometry(wing)[0]:
        return "full"
    if PE.dihedralEditable(wing)[0]:
        return "z"
    return None


def _structureSpecs(wing):
    """The balls of the structure: for each spar and each free comb (in the *chord* orientation: a percentage of the chord), one at each end of its
    span, in the section of the first / last rib it crosses, to move along the chord (X)."""
    from freecad.AirPlaneDesign.modules.airPlaneStructure import structure as ST
    from freecad.AirPlaneDesign.modules.airPlaneStructure.spar import ribsOfWing

    out = []
    try:
        elements = ST.elements(wing)
        ribs = sorted(ribsOfWing(wing), key=lambda r: r.Placement.Base.y)
    except Exception:  # noqa: BLE001 - a wing without structure
        return out
    for element in elements:
        fields = CHORD_FIELDS.get(type(element.Proxy).__name__)
        orientation = str(getattr(element, "Orientation", "chord"))
        trailing = orientation == "trailing_edge"  # a comb along the trailing edge: its balls set the distance to it (mm), not a percentage
        if fields is None or getattr(element, "Spar", None) is not None or not (orientation == "chord" or trailing):
            continue
        if trailing:
            fields = ("TrailingOffset", "TrailingOffset")
        covered = [r for r in ribs if element.Proxy.covers(element, r.Placement.Base.y)]
        if len(covered) < 2:
            continue
        for end, rib, field in (("start", covered[0], fields[0]), ("end", covered[-1], fields[1])):
            sections = element.Proxy.ribSection(element, rib)
            if not sections:
                continue
            centre = rib.Placement.multVec(sections[0].CenterOfMass)
            value = float(getattr(element, field))
            if value < 0:  # a comb with ChordPositionEnd = -1 follows its start
                value = float(getattr(element, fields[0]))
            out.append({"kind": "structure", "panel": 0, "element": element.Name, "end": end, "field": field, "value": value, "chord": float(rib.Chord), "point": _toGlobal(wing, centre), "mm": trailing})
    return out


def specs(wing):
    """The handles of ``wing``, in order, each ``{"kind", "point" (global), ...}``: for each panel its leading edge ball and its trailing edge ball
    (``le``, ``te``, at the tip rib, above the wing: in the open, a click on a ball does not pick the wing), then for each panel its twist ball
    (``twist``, behind the tip rib, on its chord line), then two per spar or free comb (``structure``), then the root chord ball (``root``) and the ball that moves the whole wing (``origin``).
    The bounding box is used: a rib with cut-outs is a Compound, which has no ``CenterOfMass``."""
    out = []
    panels = list(wing.WingPanels)
    for i, panel in enumerate(panels):
        box = panel.Ribs[-1].Shape.BoundBox
        y, z = (box.YMin + box.YMax) / 2.0, box.ZMax + max(5.0, 0.15 * box.XLength)
        out.append({"kind": "le", "panel": i, "point": _toGlobal(wing, FreeCAD.Vector(box.XMin, y, z))})
        out.append({"kind": "te", "panel": i, "point": _toGlobal(wing, FreeCAD.Vector(box.XMax, y, z))})
    for i, panel in enumerate(panels):
        rib = panel.Ribs[-1]
        chord = float(rib.Chord)
        out.append({"kind": "twist", "panel": i, "chord": chord, "point": _toGlobal(wing, rib.Placement.multVec(FreeCAD.Vector(TWIST_REACH * chord, 0, 0)))})
    root = panels[0].Ribs[0].Shape.BoundBox
    y, z = (root.YMin + root.YMax) / 2.0, root.ZMax + max(5.0, 0.15 * root.XLength)
    out += _structureSpecs(wing)
    out.append({"kind": "root", "panel": 0, "point": _toGlobal(wing, FreeCAD.Vector(root.XMax, y, z))})
    out.append({"kind": "origin", "panel": 0, "point": _toGlobal(wing, FreeCAD.Vector(root.XMin, y, z))})
    return out


def tips(wing):
    """Where the handles sit, in the global frame (``specs``)."""
    return [spec["point"] for spec in specs(wing)]


def stations(wing):
    """The wing as a list of ``(leading edge point, trailing edge point)``, in the global frame: the root of the first panel, then the tip of each
    panel (from the bounding box of the rib: a ghost does not need the exact outline)."""
    ribs = [list(wing.WingPanels)[0].Ribs[0]] + [p.Ribs[-1] for p in wing.WingPanels]
    out = []
    for rib in ribs:
        box = rib.Shape.BoundBox
        y, z = (box.YMin + box.YMax) / 2.0, (box.ZMin + box.ZMax) / 2.0
        out.append((_toGlobal(wing, FreeCAD.Vector(box.XMin, y, z)), _toGlobal(wing, FreeCAD.Vector(box.XMax, y, z))))
    return out


def planeHit(origin, direction, point, normal):
    """Where the ray ``origin + s * direction`` meets the plane through ``point`` of normal ``normal`` (None if it is parallel to it)."""
    den = direction.dot(normal)
    if abs(den) < 1e-9:
        return None
    return origin + direction * ((point - origin).dot(normal) / den)


class Handles:
    def __init__(self, view, wing):
        self.view = view
        self.viewer = view.getViewer()
        self.sg = view.getSceneGraph()
        self.wing = wing
        self.nodes = []  # (separator, translation, sphere, material) per handle: 2 per panel, leading edge then trailing edge
        self.zOnly = False
        self.specs, self.kinds = [], []
        self.root = coin.SoAnnotation()  # drawn over the wing, never hidden by it
        self.root.pickCulling.setValue(coin.SoSeparator.OFF)  # a ray that misses every ball must still pass the callback that reads the ray
        self.root.setName("APD_wing_handles")
        # the first node of the group: a ray pick passes here, in the world frame, and leaves us the exact ray of the mouse position
        self.ray = None
        grab = coin.SoCallback()
        grab.setCallback(self._grabRay)
        self.root.addChild(grab)
        # the ghost of the wing shown while a handle is dragged: a dashed wire outline, in the group only during a drag
        self.ghost = coin.SoSeparator()
        style, colour = coin.SoDrawStyle(), coin.SoBaseColor()
        style.lineWidth.setValue(2.0)
        style.linePattern.setValue(0xF0F0)
        colour.rgb.setValue(*COLOR_ACTIVE)
        self.ghostCoords, self.ghostLines = coin.SoCoordinate3(), coin.SoLineSet()
        for node in (style, colour, self.ghostCoords, self.ghostLines):
            self.ghost.addChild(node)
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
            self.specs = specs(wing)
            points = [spec["point"] for spec in self.specs]
        except Exception:  # noqa: BLE001 - a wing being rebuilt: keep what is there, but say why when there is nothing to show
            if not self.nodes:
                FreeCAD.Console.PrintWarning("Wing handles: not shown: %s\n" % traceback.format_exc().splitlines()[-1])
            return
        z_only = capability(wing) == "z"
        kinds = [spec["kind"] for spec in self.specs]
        if len(points) != len(self.nodes) or z_only != self.zOnly or kinds != self.kinds:
            self.kinds = kinds
            self.zOnly = z_only
            while self.root.getNumChildren() > 1:  # the first child is the ray grabber
                self.root.removeChild(1)
            self.nodes = []
            for _ in points:
                sep, pos, mat, ball = coin.SoSeparator(), coin.SoTranslation(), coin.SoMaterial(), coin.SoSphere()
                rgb = self._colorOf(len(self.nodes))
                mat.diffuseColor.setValue(*rgb)
                mat.emissiveColor.setValue(*rgb)
                for node in (mat, pos, ball):
                    sep.addChild(node)
                if not (z_only and kinds[len(self.nodes)] == "root"):  # curved edges: no root chord ball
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
        """Radius of every ball: ``RADIUS_FRACTION`` of the height of the view at the ball."""
        camera = self.viewer.getSoRenderManager().getCamera()
        if camera is None:
            return
        for _sep, pos, ball, _mat in self.nodes:
            if camera.isOfType(coin.SoOrthographicCamera.getClassTypeId()):
                seen = camera.height.getValue()
            else:
                distance = (coin.SbVec3f(*pos.translation.getValue().getValue()) - camera.position.getValue()).length()
                seen = 2.0 * distance * math.tan(camera.heightAngle.getValue() / 2.0)
            ball.radius.setValue(RADIUS_FRACTION * seen)

    def remove(self):
        if self.drag is not None:
            self._endDrag(commit=False)
        self._detachCamera()
        try:
            self.widget.removeEventFilter(self.filter)
        except Exception:  # noqa: BLE001 - the view is already closed  # nosec B110
            pass
        try:
            self.sg.removeChild(self.root)
        except Exception:  # noqa: BLE001  # nosec B110
            pass

    # ------------------------------------------------------------------ picking and dragging
    def _grabRay(self, data, action):
        if not action.isOfType(coin.SoRayPickAction.getClassTypeId()):
            return
        try:
            pick = coin.cast(action, "SoRayPickAction")
            pick.setObjectSpace()  # getLine() is in the frame of the last shape traversed: bring it back to ours, the world (no transform here)
            line = pick.getLine()
            self.ray = (FreeCAD.Vector(*line.getPosition().getValue()), FreeCAD.Vector(*line.getDirection().getValue()))
        except Exception:  # noqa: BLE001 - once is enough: the pick itself goes on
            if not getattr(self, "_rayError", False):
                self._rayError = True
                FreeCAD.Console.PrintError("Wing handles: %s\n" % traceback.format_exc())

    def _action(self, position):
        manager = self.viewer.getSoRenderManager()
        action = coin.SoRayPickAction(manager.getViewportRegion())
        action.setPoint(coin.SbVec2s(int(position[0]), int(position[1])))
        action.setRadius(PICK_PIXELS * self.widget.devicePixelRatioF())
        action.setPickAll(True)
        self.ray = None
        action.apply(manager.getSceneGraph())
        return action

    def _pick(self, position):
        """The index of the handle under ``position`` (Coin pixels), or None. The pick is applied to the render manager's own scene graph: it is
        what the screen shows (``view.getSceneGraph()`` and a projection computed from the camera are tens of pixels off). **Every** object under
        the point is picked, not the nearest one: a ball inside the wing (the twist ball, on the chord line) is drawn over it but the wing is
        nearer to the camera."""
        action = self._action(position)  # kept alive while the picked points are read: they belong to the action
        points = action.getPickedPointList()
        for k in range(points.getLength()):
            path = points[k].getPath()
            if path is None:
                continue
            for i, (sep, _pos, _ball, _mat) in enumerate(self.nodes):
                if path.findNode(sep) >= 0:
                    return i
        return None

    def _ray(self, position):
        """The ray ``(origin, direction)`` of a mouse position, in the world frame."""
        self._action(position)
        return self.ray

    def _kind(self, index):
        return self.kinds[index] if 0 <= index < len(self.kinds) else None

    def _isOrigin(self, index):
        return self._kind(index) == "origin"

    def _isRoot(self, index):
        return self._kind(index) == "root"

    def _isLeading(self, index):
        return self._kind(index) == "le"

    def _isTwist(self, index):
        return self._kind(index) == "twist"

    def _isStructure(self, index):
        return self._kind(index) == "structure"

    def _colorOf(self, index):
        return {"le": COLOR_LE, "te": COLOR_TE, "root": COLOR_TE, "origin": COLOR_ORIGIN, "twist": COLOR_TWIST, "structure": COLOR_STRUCTURE}.get(self._kind(index), COLOR_LE)

    def _rotation(self):
        return _rotationOf(self.wing)

    def _hit(self, position):
        """Where the mouse is, in the plane of the view through the handle being dragged (None when the ray is parallel to it)."""
        ray = self._ray(position)
        if ray is None:
            return None
        origin, direction = ray
        return planeHit(origin, direction, self.drag["point0"], self.drag["normal"])

    def _beginDrag(self, index, position):
        panel = list(self.wing.WingPanels)[self.specs[index]["panel"]]
        ray = self._ray(position)
        if ray is None:
            return False
        normal = ray[1] * (1.0 / ray[1].Length)
        self.drag = {"index": index, "panel": panel, "point0": tips(self.wing)[index], "normal": normal, "delta": FreeCAD.Vector(), "local": FreeCAD.Vector()}
        hit = self._hit(position)
        if hit is None:
            self.drag = None
            return False
        from freecad.AirPlaneDesign.undo import Step

        step = Step(self.wing.Document, translate("WingHandles", "Move a handle: %s") % panel.Label) if not self._isOrigin(index) else None
        if step is not None:
            step.begin()
        geo0 = {"dihedral": PE.dihedralOf(self.wing, panel)} if self.zOnly else PE.geometryOf(self.wing, panel)
        geo0["twist"] = float(panel.TipTwist)
        self.drag.update(step=step, hit0=hit, geo0=geo0, stations=stations(self.wing))
        if self._isStructure(index):
            spec = self.specs[index]
            ends = {sp["end"]: sp["point"] for sp in self.specs if sp["kind"] == "structure" and sp["element"] == spec["element"]}
            self.drag["ends"] = (ends.get("start"), ends.get("end"))
        self._color(index, COLOR_ACTIVE)
        self._showGhost()
        return True

    def _depthMove(self, position, hit):
        """A move along the direction of the view (perpendicular to the screen) from the vertical movement of the mouse: up brings the ball
        towards you. Returns the world vector, or None when it cannot be read."""
        above = self._hit((position[0], position[1] + 40.0))  # 40 pixels higher on the screen: which way is up in the plane of the drag
        if above is None or (above - hit).Length < 1e-9:
            return None
        up = (above - hit) * (1.0 / (above - hit).Length)
        amount = (hit - self.drag["hit0"]).dot(up)
        return self.drag["normal"] * (-amount)

    def _move(self, position, lock=False, depth=False):
        """The ball and a ghost of the wing (a wire outline) follow the mouse; the wing itself is not touched until the button is released.
        ``lock`` keeps only the main axis of the move; ``depth`` (the Alt key) moves along the direction of the view instead of in its plane."""
        drag = self.drag
        hit = self._hit(position)
        if hit is None:
            return
        moved = self._depthMove(position, hit) if depth else None
        local = self._rotation().inverted().multVec(moved if moved is not None else hit - drag["hit0"])
        if self._isRoot(drag["index"]):
            local = FreeCAD.Vector(local.x, 0, 0)  # the root chord is the only thing this ball changes
        elif self._isStructure(drag["index"]):
            local = FreeCAD.Vector(local.x, 0, 0)  # a structure ball moves along the chord only
        elif self._isTwist(drag["index"]):
            local = FreeCAD.Vector(0, 0, local.z)  # the twist is read from the rise of the ball, along Z
        elif self.zOnly and not self._isOrigin(drag["index"]):
            local = FreeCAD.Vector(0, 0, local.z)  # curved edges: only the dihedral can be edited
        elif lock:
            axis = max(range(3), key=lambda i: abs(local[i]))
            local = FreeCAD.Vector(*[local[i] if i == axis else 0.0 for i in range(3)])
        drag["local"] = local
        if self._isStructure(drag["index"]):
            spec = self.specs[drag["index"]]
            if spec["mm"]:
                drag["value"] = max(0.0, spec["value"] - local.x)  # towards the trailing edge: closer to it
            else:
                drag["value"] = min(100.0, max(0.0, spec["value"] + 100.0 * local.x / max(spec["chord"], 1e-6)))
        if self._isTwist(drag["index"]):
            drag["twist"] = -math.degrees(math.atan2(local.z, self.specs[drag["index"]]["chord"] * TWIST_REACH))  # a ball that goes up: the trailing edge goes up
        drag["delta"] = self._rotation().multVec(local)
        point = drag["point0"] + drag["delta"]
        self.nodes[drag["index"]][1].translation.setValue(point.x, point.y, point.z)
        self._showGhost()

    def _ghostPoints(self):
        """The outline of the wing (leading edge out, trailing edge back) and one chord per station. What follows a handle: along Y and Z (span,
        dihedral) the tip of the panel and, rigidly, everything after it; along X the sweep (leading edge ball) moves them too, the tip chord
        (trailing edge ball) moves the trailing edge of the tip alone."""
        drag = self.drag
        if self._isOrigin(drag["index"]):  # the whole wing moves by what the mouse moved
            stations_ = [(le + drag["delta"], te + drag["delta"]) for le, te in drag["stations"]]
            return self._outline(stations_)
        rot, local = self._rotation(), drag["local"]
        if self._isStructure(drag["index"]):  # the axis of the element, from its root end to its tip end, with the moved end where the ball is
            start, end = drag["ends"]
            if self.specs[drag["index"]]["end"] == "start":
                start = start + drag["delta"]
            else:
                end = end + drag["delta"]
            return [start, end], [2]
        if self._isTwist(drag["index"]):  # the chord of the tip of the panel turns about its leading edge
            turn = FreeCAD.Rotation(FreeCAD.Vector(0, 1, 0), drag.get("twist", 0.0))
            stations_ = list(drag["stations"])
            le, te = stations_[self.specs[drag["index"]]["panel"] + 1]
            stations_[self.specs[drag["index"]]["panel"] + 1] = (le, le + rot.multVec(turn.multVec(rot.inverted().multVec(te - le))))
            return self._outline(stations_)
        rigid = rot.multVec(FreeCAD.Vector(0, local.y, local.z))
        sweep = rot.multVec(FreeCAD.Vector(local.x, 0, 0))
        root = self._isRoot(drag["index"])
        first = 0 if root else drag["index"] // 2 + 1  # the station of the tip of the dragged panel (the root for the root ball)
        leading_edge = self._isLeading(drag["index"])
        stations_ = []
        for i, (le, te) in enumerate(drag["stations"]):
            if root:
                if i == 0:
                    te = te + sweep  # the root chord: the trailing edge of the root alone
            elif i >= first:
                le, te = le + rigid, te + rigid
                if leading_edge:
                    le, te = le + sweep, te + sweep
                elif i == first:
                    te = te + sweep
            stations_.append((le, te))
        return self._outline(stations_)

    @staticmethod
    def _outline(stations_):
        outline = [le for le, _ in stations_] + [te for _, te in reversed(stations_)] + [stations_[0][0]]
        points, counts = list(outline), [len(outline)]
        for le, te in stations_:
            points += [le, te]
            counts.append(2)
        return points, counts

    def _showGhost(self):
        points, counts = self._ghostPoints()
        self.ghostCoords.point.setValues(0, len(points), [(p.x, p.y, p.z) for p in points])
        self.ghostLines.numVertices.setValues(0, len(counts), counts)
        if self.root.findChild(self.ghost) < 0:
            self.root.addChild(self.ghost)

    def _hideGhost(self):
        if self.root.findChild(self.ghost) >= 0:
            self.root.removeChild(self.ghost)

    def _fields(self):
        """The ``(field, value)`` the drag asks of the panel: span (Y), sweep or tip chord (X), dihedral (Z)."""
        drag = self.drag
        local, geo = drag["local"], drag["geo0"]
        if self._isTwist(drag["index"]):
            return [("twist", geo["twist"] + drag.get("twist", 0.0))] if abs(drag.get("twist", 0.0)) > MIN_MOVE else []
        if self._isRoot(drag["index"]):
            return [("root_chord", geo["root_chord"] + local.x)] if abs(local.x) > MIN_MOVE else []
        if self.zOnly:
            return [("dihedral", geo["dihedral"] + local.z)] if abs(local.z) > MIN_MOVE else []
        x_field = "sweep" if self._isLeading(drag["index"]) else "tip_chord"
        return [(field, geo[field] + value) for field, value in (("span", local.y), (x_field, local.x), ("dihedral", local.z)) if abs(value) > MIN_MOVE]

    def _moveWing(self, drag):
        """The whole wing by ``drag["delta"]`` (global): the placement of its frame, made now if the wing has none. One undo step."""
        delta = drag["delta"]
        frame = FF.frameOf(self.wing)
        if frame is None:
            reason = FF.canWrap(self.wing)
            if reason:
                FreeCAD.Console.PrintMessage("%s\n" % reason)
                return
            FF.wrapWing(self.wing, placement=FreeCAD.Placement(delta, FreeCAD.Rotation()))  # its own undo step: the frame and the move
            return
        from freecad.AirPlaneDesign.undo import Step

        with Step(self.wing.Document, translate("WingHandles", "Move the wing: %s") % self.wing.Label):
            frame.Placement = FreeCAD.Placement(frame.Placement.Base + delta, frame.Placement.Rotation)

    def _endDrag(self, commit):
        drag = self.drag
        if drag is None:
            return
        origin = self._isOrigin(drag["index"])
        fields = self._fields() if commit and not origin else []
        self.drag = None
        self._color(drag["index"], self._colorOf(drag["index"]))
        self._hideGhost()
        step = drag["step"]
        try:
            if origin:
                if commit and drag["delta"].Length > MIN_MOVE:
                    self._moveWing(drag)
            elif self._isStructure(drag["index"]):
                spec = self.specs[drag["index"]] if drag["index"] < len(self.specs) else None
                if commit and spec is not None and abs(drag.get("value", spec["value"]) - spec["value"]) > MIN_MOVE:
                    setattr(self.wing.Document.getObject(spec["element"]), spec["field"], drag["value"])  # the only recompute of the drag
                    step.commit()
                else:
                    step.abort()
            elif fields:
                for field, value in fields:  # the only recompute of the drag
                    PE.setField(self.wing, drag["panel"], field, value)
                step.commit()
            else:
                step.abort()
        except PE.PanelEditError as exc:
            step.abort()
            FreeCAD.Console.PrintMessage("%s\n" % exc)
        except Exception as exc:  # noqa: BLE001 - the step aborted itself
            if step is not None:
                step.abort()
            FreeCAD.Console.PrintError("Wing handles: %s\n" % exc)
        if M.isAlive(self.wing):
            self.rebuild(self.wing)  # the balls stand where the wing really is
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
                self._move(self._coin(event), lock=bool(event.modifiers() & QtCore.Qt.ShiftModifier), depth=bool(event.modifiers() & QtCore.Qt.AltModifier))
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


PARAM_PATH = "User parameter:BaseApp/Preferences/Mod/AirPlaneDesign/WingPanel"


def shown():
    """Whether the user wants the balls in the 3D view (kept between sessions)."""
    return FreeCAD.ParamGet(PARAM_PATH).GetBool("ShowHandles", True)


def setShown(value):
    FreeCAD.ParamGet(PARAM_PATH).SetBool("ShowHandles", bool(value))


def clear():
    handles, _state["handles"] = _state["handles"], None
    if handles is not None:
        handles.remove()


def sync(wing):
    """Show the handles of ``wing`` in its document's 3D view, or none when ``wing`` is None / cannot be edited."""
    if not available():
        return
    try:
        if wing is None or not shown() or not M.isAlive(wing) or not M.isReadable(wing) or capability(wing) is None:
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
