"""Real-GUI scenario (roadmap 8.7.7): the 3D handles of the fuselage. Run it INSIDE a FreeCAD with its interface, on a dedicated instance.
Creates and closes the document ``APD_SCN_fuselage_handles``."""
import os
import sys
import time

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtWidgets
from PySide6 import QtTest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign import automation as A
from airplanedesign.modules.airPlaneFuselage import fuselageHandles as FH
from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO
from airplanedesign.modules.airPlaneFuselage import fuselagePanel as FD

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def logical(handles, widget, index):
    """Widget (logical, top left) position of the handle ``index``, found where the pick hits it (the only reliable reference: the screen
    does not follow a projection computed from the camera). Scans around the centre of the view; None when it is not on the screen."""
    width, height = handles.viewer.getSoRenderManager().getViewportRegion().getViewportSizePixels()
    hits = [(x, y) for x in range(0, int(width), 5) for y in range(0, int(height), 5) if handles._pick((x, y)) == index]
    if not hits:
        return None
    x = sum(p[0] for p in hits) / len(hits)
    y = sum(p[1] for p in hits) / len(hits)
    ratio = widget.devicePixelRatioF()
    return x / ratio, widget.height() - 1 - y / ratio


def pump():
    for _ in range(8):  # the view needs a few real event loops to follow a resize or a fit
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()
        time.sleep(0.02)


def settle(view):
    """Wait until the camera stops moving (FreeCAD animates a change of view): a drag that starts in the middle of it measures the mouse on a
    camera that is gone."""
    camera = view.getViewer().getSoRenderManager().getCamera()
    last, still = None, 0
    for _ in range(80):
        pump()
        state = (tuple(camera.position.getValue().getValue()), float(getattr(camera, "height", None).getValue()) if hasattr(camera, "height") else 0.0)
        still = still + 1 if state == last else 0
        last = state
        if still >= 3:
            return
    print("WARNING: the camera never settled")


def clearCamera(handles):
    """Step the (orthographic) camera back: the planes it cuts at follow the scene at a rendering, which a hidden screen may not do, and
    balls in front of the model would not be picked."""
    camera = handles.viewer.getSoRenderManager().getCamera()
    if camera.nearDistance.getValue() <= 0.0:
        back = camera.orientation.getValue().multVec(FH.coin.SbVec3f(0, 0, -1)) * -1000.0
        camera.position.setValue(camera.position.getValue() + back)
        camera.nearDistance.setValue(1.0)
        camera.farDistance.setValue(5000.0)


def drag_handle(index, dx, dy, steps=6, escape=False):
    handles = FH.current()
    widget = handles.widget
    clearCamera(handles)
    found = logical(handles, widget, index)
    if found is None:
        raise AssertionError("ball %d is not on the screen" % index)
    x, y = found
    QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y)))
    pump()
    for i in range(1, steps + 1):
        QtTest.QTest.mouseMove(widget, QtCore.QPoint(int(x + dx * i / steps), int(y + dy * i / steps)))
        pump()
    if escape:
        QtTest.QTest.keyClick(widget, QtCore.Qt.Key_Escape)
        pump()
    QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x + dx), int(y + dy)))
    pump()


def index_of(kind, station):
    return next(i for i, s in enumerate(FH.current().specs) if s["kind"] == kind and s["station"] == station)


doc = FreeCAD.newDocument("APD_SCN_fuselage_handles")
doc.UndoMode = 1
wanted, outline = FH.shown(), FH.outlineShown()
try:
    FreeCADGui.setActiveDocument(doc.Name)
    FH.setShown(True)
    FH.setOutlineShown(False)
    made = A.create_fuselage(document=doc.Name)
    body = doc.getObject(made["fuselage"])
    dock = FD.show(body)
    pump()
    from airplanedesign.modules.airPlaneWing import wingDock as WD
    view = FreeCADGui.ActiveDocument.ActiveView
    view.viewFront()
    view.fitAll()
    settle(view)
    stations = FO.stationsOf(body)
    check("the panel shows balls on the stations", FH.current() is not None and len(FH.current().nodes) == len(FH.specs(body)))
    mid = next(i for i in range(1, len(stations) - 1) if stations[i]["width"] > 0)
    undos = doc.UndoCount
    drag_handle(index_of("top", mid), 0, -30)
    after = FO.stationsOf(body)
    bottom = lambda s: s["z"] - s["height"] / 2.0
    check("dragging the top ball up raises the top, the bottom stays, one undo step", after[mid]["height"] > stations[mid]["height"] + 1
          and abs(bottom(after[mid]) - bottom(stations[mid])) < 1e-6 and doc.UndoCount == undos + 1, (stations[mid], after[mid], doc.UndoCount - undos))
    doc.undo()
    pump()
    pump()
    back = FO.stationsOf(body)
    check("undo brings the section and the ball back", abs(back[mid]["height"] - stations[mid]["height"]) < 1e-6
          and abs(FH.current().specs[index_of("top", mid)]["point"].z - FH.specs(body)[index_of("top", mid)]["point"].z) < 1e-6)
    drag_handle(index_of("move", mid), 25, 0)
    check("the magenta ball moves the station along the fuselage", FO.stationsOf(body)[mid]["x"] > stations[mid]["x"] + 1)
    doc.undo()
    pump()
    undos = doc.UndoCount
    drag_handle(index_of("top", mid), 0, -30, escape=True)
    check("Escape takes the drag back", doc.UndoCount == undos and abs(FO.stationsOf(body)[mid]["height"] - stations[mid]["height"]) < 1e-6)
    view.viewTop()
    view.fitAll()
    settle(view)
    drag_handle(index_of("side", mid), 0, -25)
    check("from the top, the cyan ball widens the section", FO.stationsOf(body)[mid]["width"] > stations[mid]["width"] + 1, FO.stationsOf(body)[mid])
    count = len(FO.stationsOf(body))
    FH.current().addAfter(mid)
    pump()
    check("a station added, with its balls", len(FO.stationsOf(body)) == count + 1 and len(FH.current().nodes) == len(FH.specs(body)))
    FH.current().removeStation(mid + 1)
    pump()
    check("and removed", len(FO.stationsOf(body)) == count)
    panel = dock
    ghost = lambda: FH.current().root.findChild(FH.current().ghost) >= 0
    check("no outline until asked for", not ghost())
    panel.outline.setChecked(True)
    pump()
    sections = len([s for s in FO.stationsOf(body) if s["width"] > 0])
    check("the box shows the outline: four lines and every section", ghost() and FH.current().ghostLines.numVertices.getNum() == 4 + sections,
          FH.current().ghostLines.numVertices.getNum())
    view.viewFront()
    view.fitAll()
    settle(view)
    drag_handle(index_of("top", mid), 0, -10)
    check("it stays after a drag", ghost())
    panel.legend.setChecked(False)
    pump()
    check("the outline without the handles", ghost() and not FH.current().nodes)
    panel.outline.setChecked(False)
    pump()
    check("both boxes off: nothing in the view", FH.current() is None)
    panel.legend.setChecked(True)
    pump()
    check("the segment chosen in the list is marked", FH.current().selected == dock.currentSegment() and FH.current().markLines.numVertices.getNum() == 2)
    FreeCADGui.Selection.clearSelection()
    made_wing = A.create_wing({"rows": [{"span": 400, "root_chord": 200, "tip_chord": 150, "sweep": 20, "dihedral": 0, "twist": 0, "ribs": 2}]}, document=doc.Name)
    FreeCADGui.Selection.addSelection(doc.getObject(made_wing["wing"]))
    pump()
    pump()
    check("selecting a wing: its page, the balls of the fuselage gone", WD.current().pages.currentWidget() is WD.current().wingPage and FH.current() is None)
    FreeCADGui.Selection.clearSelection()
    FreeCADGui.Selection.addSelection(body)
    pump()
    pump()
    check("selecting the fuselage: its page and its balls again", WD.current().showingFuselage() and FH.current() is not None)
    WD.current().hide()
    pump()
    check("hiding the panel removes the balls", FH.current() is None)
finally:
    FH.setShown(wanted)
    FH.setOutlineShown(outline)
    WD.shutdown()
    FH.clear()
    FreeCAD.closeDocument(doc.Name)

print("FUSELAGE HANDLES DONE — %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
