"""3D handles on the stations of a fuselage (roadmap 8.7.7): an orange ball on the top and one under the bottom of every section (the height), a
cyan one on its right side (the width), a magenta one on its left side (moves the station along the fuselage and up or down). A point (nose, tail)
has the magenta ball only. While dragging, only the ball and a wire outline move; the fuselage (its seats, its structure) is recomputed once, on
release, in one undo step. A right click on a ball adds or removes a station.

The fuselage window owns them (``sync`` when it shows, ``clear`` when it closes). The mouse, the picking and the drawing are those of the wing
handles (``airPlaneWing.wingHandles``). Without an interface everything is a no-op."""

__title__ = "AirPlaneDesign - 3D handles of the fuselage"

import math
import traceback

import FreeCAD
from PySide import QtCore, QtGui, QtWidgets

from freecad.AirPlaneDesign.core import fuselage as F
from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.modules.airPlaneWing import wingHandles as WH

from freecad.AirPlaneDesign.placement import global_placement

from . import fuselageObject as FO

coin = WH.coin
COLOR_FORMER = (0.2, 0.75, 0.25)
COLORS = {"former": COLOR_FORMER, "top": WH.COLOR_LE, "bottom": WH.COLOR_LE, "side": WH.COLOR_TE, "move": WH.COLOR_ORIGIN}
PARAM_PATH = "User parameter:BaseApp/Preferences/Mod/AirPlaneDesign/Fuselage"
_state = {"handles": None}


def _placement(obj):
    return global_placement(obj)


def specs(obj, stations=None):
    """The handles, in the global frame: ``{"kind", "station", "point"}``."""
    stations = FO.stationsOf(obj) if stations is None else stations
    place, out = _placement(obj), []
    for i, s in enumerate(stations):
        x, z, w, h = s["x"], s["z"], s["width"] / 2.0, s["height"] / 2.0
        found = [("move", (x, -w, z))]
        if not F.isPoint(s):
            found += [("top", (x, 0.0, z + h)), ("bottom", (x, 0.0, z - h)), ("side", (x, w, z))]
        out += [{"kind": kind, "station": i, "point": place.multVec(FreeCAD.Vector(*p))} for kind, p in found]
    return out


class Handles(WH.Handles):
    def __init__(self, view, obj, changed=None, refused=None):
        self.changed = changed
        self.refused = refused
        self.selected = None
        self.former = None  # the name of the former that has a handle
        super().__init__(view, obj)
        # the segment chosen in the panel: its two sections, drawn thick
        self.mark = coin.SoSeparator()
        style, colour = coin.SoDrawStyle(), coin.SoBaseColor()
        style.lineWidth.setValue(4.0)
        colour.rgb.setValue(*WH.COLOR_ACTIVE)
        self.markCoords, self.markLines = coin.SoCoordinate3(), coin.SoLineSet()
        for node in (style, colour, self.markCoords, self.markLines):
            self.mark.addChild(node)
        self.sg.addChild(self.mark)

    def remove(self):
        try:
            self.sg.removeChild(self.mark)
        except Exception:  # noqa: BLE001  # nosec B110
            pass
        super().remove()

    def selectFormer(self, name):
        """Balls on the former ``name`` (None: none), to slide it along the fuselage. The balls of the sections are then hidden: on a short
        segment they would cover those of the former."""
        if name != self.former and self.drag is None:
            self.former = name
            self.rebuild(self.wing)

    def _formerSpec(self, obj):
        former = obj.Document.getObject(self.former) if self.former else None
        if former is None or former.Shape.isNull():
            return []
        box = former.Shape.BoundBox
        x, y, z = box.Center.x, box.Center.y, box.Center.z
        around = [(x, y, box.ZMax), (x, y, box.ZMin), (x, box.YMax, z), (x, box.YMin, z)]  # one is in reach from any view
        return [{"kind": "former", "station": None, "name": former.Name, "point": FreeCAD.Vector(*p)} for p in around]

    def select(self, segment):
        """Show the two sections of ``segment`` (None: nothing)."""
        self.selected = segment
        stations = FO.stationsOf(self.wing)
        points, counts = [], []
        if segment is not None and 0 <= segment < len(stations) - 1:
            place = _placement(self.wing)
            for s in stations[segment : segment + 2]:
                line = [place.multVec(FreeCAD.Vector(s["x"], math.cos(a) * s["width"] / 2.0, s["z"] + math.sin(a) * s["height"] / 2.0))
                        for a in (2.0 * math.pi * k / 36 for k in range(37))]
                points += [(p.x, p.y, p.z) for p in line]
                counts.append(len(line))
        self.markLines.numVertices.deleteValues(0)
        self.markCoords.point.deleteValues(0)
        if points:
            self.markCoords.point.setValues(0, len(points), points)
            self.markLines.numVertices.setValues(0, len(counts), counts)

    # ------------------------------------------------------------------ nodes
    def _colorOf(self, index):
        return COLORS.get(self._kind(index), WH.COLOR_LE)

    def rebuild(self, obj):
        self.wing = obj  # the name the base class uses for the edited object
        try:
            self.specs = (self._formerSpec(obj) or specs(obj)) if shown() else []
        except Exception:  # noqa: BLE001
            FreeCAD.Console.PrintError("Fuselage handles: %s\n" % traceback.format_exc())
            return
        kinds = [spec["kind"] for spec in self.specs]
        if kinds != self.kinds:
            self.kinds = kinds
            while self.root.getNumChildren() > 1:  # the first child is the ray grabber
                self.root.removeChild(1)
            self.nodes = []
            for index in range(len(kinds)):
                sep, pos, mat, ball = coin.SoSeparator(), coin.SoTranslation(), coin.SoMaterial(), coin.SoSphere()
                mat.diffuseColor.setValue(*self._colorOf(index))
                mat.emissiveColor.setValue(*self._colorOf(index))
                for node in (mat, pos, ball):
                    sep.addChild(node)
                self.root.addChild(sep)
                self.nodes.append((sep, pos, ball, mat))
        for (_sep, pos, _ball, _mat), spec in zip(self.nodes, self.specs):
            pos.translation.setValue(spec["point"].x, spec["point"].y, spec["point"].z)
        self._attachCamera()
        self.rescale()
        self._restoreGhost()

    def _restoreGhost(self):
        """The outline stays in the view when the user asked for it; otherwise it is there during a drag only."""
        if outlineShown():
            self._showGhost()
        else:
            self._hideGhost()

    # ------------------------------------------------------------------ picking and dragging
    def _pick(self, position):
        """The ball under ``position``, or None. Seen from the side, the two balls of the sides of a section are one over the other: the one that
        moves it wins (a width cannot be dragged from there anyway)."""
        action = self._action(position)  # kept alive while the picked points are read
        points = action.getPickedPointList()
        found = []
        for k in range(points.getLength()):
            path = points[k].getPath()
            if path is not None:
                found += [i for i, (sep, _pos, _ball, _mat) in enumerate(self.nodes) if path.findNode(sep) >= 0]
        return min(found, key=lambda i: ("former", "move", "top", "bottom", "side").index(self.kinds[i])) if found else None

    def _beginDrag(self, index, position):
        ray = self._ray(position)
        if ray is None:
            return False
        stations = FO.stationsOf(self.wing)
        if self.specs[index]["kind"] == "former":
            former = self.wing.Document.getObject(self.specs[index]["name"])
            self.drag = {"index": index, "point0": self.specs[index]["point"], "normal": ray[1] * (1.0 / ray[1].Length), "former": former.Name,
                         "x0": float(former.X), "x": float(former.X), "stations": stations}
            self.drag["hit0"] = self._hit(position)
            if self.drag["hit0"] is None:
                self.drag = None
                return False
            self._color(index, WH.COLOR_ACTIVE)
            self._showGhost()
            return True
        self.drag = {"index": index, "point0": self.specs[index]["point"], "normal": ray[1] * (1.0 / ray[1].Length), "stations": stations,
                     "station": dict(stations[self.specs[index]["station"]])}
        hit = self._hit(position)
        if hit is None:
            self.drag = None
            return False
        self.drag["hit0"] = hit
        self._color(index, WH.COLOR_ACTIVE)
        self._showGhost()
        return True

    def _move(self, position, lock=False, depth=False):
        drag = self.drag
        hit = self._hit(position)
        if hit is None:
            return
        moved = self._depthMove(position, hit) if depth else None
        local = _placement(self.wing).Rotation.inverted().multVec(moved if moved is not None else hit - drag["hit0"])
        if "former" in drag:
            drag["x"] = round(drag["x0"] + local.x, 1)
            slid = _placement(self.wing).Rotation.multVec(FreeCAD.Vector(drag["x"] - drag["x0"], 0, 0))
            for node, spec in zip(self.nodes, self.specs):  # all the balls of the former go with it
                point = spec["point"] + slid
                node[1].translation.setValue(point.x, point.y, point.z)
            self._showGhost()
            return
        if lock:
            axis = max(range(3), key=lambda i: abs(local[i]))
            local = FreeCAD.Vector(*[local[i] if i == axis else 0.0 for i in range(3)])
        kind, i = self.specs[drag["index"]]["kind"], self.specs[drag["index"]]["station"]
        drag["station"] = F.draggedStation(drag["stations"], i, kind, local.x, local.y, local.z)
        point = specs(self.wing, self._edited())[drag["index"]]["point"]
        self.nodes[drag["index"]][1].translation.setValue(point.x, point.y, point.z)
        self._showGhost()

    def _edited(self):
        stations = list(self.drag["stations"])
        stations[self.specs[self.drag["index"]]["station"]] = self.drag["station"]
        return stations

    def _ghostPoints(self):
        """Top, bottom and both sides through all the stations, and as ellipses the sections: all of them when the outline is asked for, else
        that of the dragged station."""
        place = _placement(self.wing)
        if self.drag is not None and "former" in self.drag:
            x, stations = self.drag["x"], self.drag["stations"]
            a, b = next(((a, b) for a, b in zip(stations, stations[1:]) if x <= b["x"]), stations[-2:])
            t = min(max((x - a["x"]) / (b["x"] - a["x"]), 0.0), 1.0)
            w, h, z = (a[k] + (b[k] - a[k]) * t for k in ("width", "height", "z"))
            line = [place.multVec(FreeCAD.Vector(x, math.cos(s) * w / 2.0, z + math.sin(s) * h / 2.0)) for s in (2.0 * math.pi * k / 36 for k in range(37))]
            return line, [len(line)]
        stations = FO.stationsOf(self.wing) if self.drag is None else self._edited()
        sections = [s for s in stations if not F.isPoint(s)] if outlineShown() else [self.drag["station"]]
        lines = [[place.multVec(FreeCAD.Vector(s["x"], fy * s["width"] / 2.0, s["z"] + fz * s["height"] / 2.0)) for s in stations]
                 for fy, fz in ((0, 1), (0, -1), (1, 0), (-1, 0))]
        for s in sections:
            lines.append([place.multVec(FreeCAD.Vector(s["x"], math.cos(a) * s["width"] / 2.0, s["z"] + math.sin(a) * s["height"] / 2.0))
                          for a in (2.0 * math.pi * k / 36 for k in range(37))])
        return [p for line in lines for p in line], [len(line) for line in lines]

    def _showGhost(self):
        self.ghostLines.numVertices.deleteValues(0)  # fewer lines than before must not leave the old ones
        self.ghostCoords.point.deleteValues(0)
        super()._showGhost()

    def _endDrag(self, commit):
        drag = self.drag
        if drag is None:
            return
        if "former" in drag:
            self._endFormerDrag(drag, commit)
            return
        stations = self._edited()
        changed = stations[self.specs[drag["index"]]["station"]] != drag["stations"][self.specs[drag["index"]]["station"]]
        self.drag = None
        self._color(drag["index"], self._colorOf(drag["index"]))
        if commit and changed:
            self.apply(stations)
        else:
            self.rebuild(self.wing)

    def _endFormerDrag(self, drag, commit):
        from . import fuselageStructure as FS

        self.drag = None
        self._color(drag["index"], COLOR_FORMER)
        reason = None
        former = self.wing.Document.getObject(drag["former"])
        if commit and former is not None and drag["x"] != drag["x0"]:
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
            try:
                FS.setFormer(former, x=drag["x"])
            except ValueError as exc:
                reason = str(exc)
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()
        self.rebuild(self.wing)
        if self.changed is not None:
            self.changed()
        if self.refused is not None:
            self.refused(reason or "")

    def apply(self, stations):
        """Write the stations (one undo step) and put the balls where the fuselage really is."""
        reason = None
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)  # the seats and the structure can take seconds
        try:
            FO.setStations(self.wing, stations)
        except ValueError as exc:
            reason = str(exc)
            FreeCAD.Console.PrintWarning("%s\n" % reason)
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.rebuild(self.wing)
        if self.changed is not None:
            self.changed()
        if self.refused is not None:
            self.refused(reason or "")

    # ------------------------------------------------------------------ add and remove
    def addAfter(self, station):
        self.apply(F.insertedStation(FO.stationsOf(self.wing), station))

    def removeStation(self, station):
        stations = FO.stationsOf(self.wing)
        del stations[station]
        self.apply(stations)

    def menu(self, index):
        station = self.specs[index]["station"]
        menu = QtWidgets.QMenu()
        add = menu.addAction(translate("Fuselage", "Add a station after station %d") % (station + 1))
        remove = menu.addAction(translate("Fuselage", "Remove station %d") % (station + 1))
        remove.setEnabled(len(self.specs) > 0 and len(FO.stationsOf(self.wing)) > 2)
        chosen = menu.exec(QtGui.QCursor.pos())
        if chosen is add:
            self.addAfter(station)
        elif chosen is remove:
            self.removeStation(station)

    def handle(self, event):
        if event.type() == QtCore.QEvent.Type.MouseButtonPress and event.button() == QtCore.Qt.RightButton and self.drag is None:
            try:
                index = self._pick(self._coin(event))
                if index is not None and self.kinds[index] != "former":
                    QtCore.QTimer.singleShot(0, lambda: self.menu(index))  # out of the event filter
                    return True
            except Exception:  # noqa: BLE001 - never raise into Qt
                FreeCAD.Console.PrintError("Fuselage handles: %s\n" % traceback.format_exc())
        return super().handle(event)


def current():
    return _state["handles"]


def shown():
    return FreeCAD.ParamGet(PARAM_PATH).GetBool("ShowHandles", True)


def setShown(value):
    FreeCAD.ParamGet(PARAM_PATH).SetBool("ShowHandles", bool(value))


def outlineShown():
    return FreeCAD.ParamGet(PARAM_PATH).GetBool("ShowOutline", False)


def setOutlineShown(value):
    FreeCAD.ParamGet(PARAM_PATH).SetBool("ShowOutline", bool(value))


def clear():
    handles, _state["handles"] = _state["handles"], None
    if handles is not None:
        handles.remove()


def sync(obj, changed=None, refused=None):
    """Show the handles and the outline of the fuselage ``obj`` in its document's 3D view, as the user asked for them."""
    if not WH.available():
        return
    try:
        if obj is None or not (shown() or outlineShown()):
            clear()
            return
        import FreeCADGui

        view = FreeCADGui.getDocument(obj.Document.Name).ActiveView
        if not hasattr(view, "getSceneGraph"):
            clear()
            return
        handles = _state["handles"]
        if handles is not None and handles.drag is not None:
            return
        if handles is None or handles.view is not view or handles.wing != obj:
            clear()
            _state["handles"] = Handles(view, obj, changed, refused)
        else:
            handles.rebuild(obj)
    except Exception:  # noqa: BLE001 - a convenience: never break the window
        FreeCAD.Console.PrintError("Fuselage handles: %s\n" % traceback.format_exc())
        clear()
