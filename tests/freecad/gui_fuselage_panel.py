"""Real-GUI scenario (roadmap 8.7.4b): the fuselage panel. Run it INSIDE a FreeCAD with its interface, on a dedicated instance (never your working
session), for example through the MCP bridge: ``exec(compile(open(path).read(), path, "exec"), {"__name__": "scenario", "__file__": path})``.

With real mouse events: the handle of the former chosen in the list is dragged along the fuselage, and the canopy is read on the profile and the
top plan. Also the former toolbar, one undo step per gesture, and the lighter edges of the computed sections, kept after save and reopen.

Only creates and closes documents named ``APD_SCN_*``. Prints ``ALL OK`` / ``FAILED``."""
import os
import shutil
import sys
import tempfile
import time

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets
from PySide6 import QtTest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign import automation as A
from airplanedesign.modules.airPlaneFuselage import canopy as CANOPY
from airplanedesign.modules.airPlaneFuselage import fuselageHandles as FH
from airplanedesign.modules.airPlaneFuselage import fuselagePanel as FD
from airplanedesign.modules.airPlaneFuselage import fuselageStructure as FS
from airplanedesign.modules.airPlaneFuselage.fuselageViewProvider import COMPUTED_EDGE
from airplanedesign.modules.airPlanePlane.planeCommand import createPlane
from airplanedesign.modules.airPlanePlans import planImages as PI
from airplanedesign.modules.airPlaneWing import wingDock as WD

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def pump():
    for _ in range(8):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()
        time.sleep(0.02)


def settle(view):
    """Wait until the camera stops moving (FreeCAD animates a change of view)."""
    last, still = None, 0
    for _ in range(80):
        pump()
        camera = view.getViewer().getSoRenderManager().getCamera()
        state = (tuple(camera.position.getValue().getValue()), float(camera.height.getValue()) if hasattr(camera, "height") else 0.0)
        still = still + 1 if state == last else 0
        last = state
        if still >= 3:
            return
    print("WARNING: the camera never settled")


def ballPosition(handles, index):
    """Widget position of the handle ``index``, found where the pick hits it (step the camera back first: the balls must not be clipped)."""
    camera = handles.viewer.getSoRenderManager().getCamera()
    if camera.nearDistance.getValue() <= 0.0:
        back = camera.orientation.getValue().multVec(FH.coin.SbVec3f(0, 0, -1)) * -1000.0
        camera.position.setValue(camera.position.getValue() + back)
        camera.nearDistance.setValue(1.0)
        camera.farDistance.setValue(5000.0)
    width, height = handles.viewer.getSoRenderManager().getViewportRegion().getViewportSizePixels()
    hits = [(x, y) for x in range(0, int(width), 5) for y in range(0, int(height), 5) if handles._pick((x, y)) == index]
    if not hits:
        return None
    ratio = handles.widget.devicePixelRatioF()
    x = sum(p[0] for p in hits) / len(hits)
    y = sum(p[1] for p in hits) / len(hits)
    return QtCore.QPoint(int(x / ratio), int(handles.widget.height() - 1 - y / ratio))


def screenOf(view, collector, target):
    """Where to click for the world point ``target`` on the plan the collector waits for: three probes give the mapping."""
    widget = view.graphicsView().viewport()
    ratio = widget.devicePixelRatioF()
    height = view.getViewer().getSoRenderManager().getViewportRegion().getViewportSizePixels()[1]

    def world(x, y):
        return collector.picker.worldPoint((x * ratio, height - 1 - y * ratio))

    p0 = world(100, 100)
    ex = (world(500, 100) - p0) * (1.0 / 400.0)
    ey = (world(100, 400) - p0) * (1.0 / 300.0)
    d = target - p0
    return QtCore.QPoint(int(round(100 + d.dot(ex) / ex.dot(ex))), int(round(100 + d.dot(ey) / ey.dot(ey))))


def greyEdges(body):
    colours = body.ViewObject.LineColorArray
    return sum(1 for c in colours if all(abs(a - b) < 0.01 for a, b in zip(c[:3], COMPUTED_EDGE))), len(colours)


BODY_TOP, BODY_BOTTOM = [(100, 200), (200, 150), (500, 145), (900, 190)], [(100, 200), (200, 250), (500, 255), (900, 210)]
folder = tempfile.mkdtemp(prefix="apd_fuselage_panel_")


def drawing(name):
    """A plan of 1000 x 400 px with the two lines of the body."""
    image = QtGui.QImage(1000, 400, QtGui.QImage.Format_RGB32)
    image.fill(QtGui.QColor(255, 255, 255))
    painter = QtGui.QPainter(image)
    painter.setPen(QtGui.QPen(QtGui.QColor(0, 0, 0), 2))
    for line in (BODY_TOP, BODY_BOTTOM):
        for a, b in zip(line, line[1:]):
            painter.drawLine(QtCore.QPoint(*a), QtCore.QPoint(*b))
    painter.end()
    path = os.path.join(folder, name + ".png")
    image.save(path)
    return path


wanted, outline = FH.shown(), FH.outlineShown()
names = []
try:
    FH.setShown(True)
    FH.setOutlineShown(False)
    doc = FreeCAD.newDocument("APD_SCN_fuselage_panel")
    names.append(doc.Name)
    doc.UndoMode = 1
    FreeCADGui.setActiveDocument(doc.Name)
    plane = createPlane(doc)
    profile = PI.addPlanImage(doc, "front", drawing("front"), 1000.0, plane=plane)
    PI.addPlanImage(doc, "top", drawing("top"), 1000.0, plane=plane)
    nose = profile.Placement.multVec(FreeCAD.Vector(100 - 500, 0, 0))
    stations = [{"x": 0, "width": 0}, {"x": 100, "width": 90, "height": 100}, {"x": 400, "width": 100, "height": 110}, {"x": 800, "width": 30, "height": 40}]
    made = A.create_fuselage(plane.Name, {"stations": stations, "position": [nose.x, 0, nose.z]}, document=doc.Name)
    check("the fuselage is made on the plane", made["ok"], made)
    body = doc.getObject(made["fuselage"])
    doc.recompute()
    pump()

    # ------------------------------------------------------------ the lighter edges
    grey, total = greyEdges(body)
    check("the computed sections have light grey edges, the others not", 0 < grey < total, (grey, total))

    # ------------------------------------------------------------ the toolbar and the handle of a former
    WD.shutdown()
    pump()
    panel = FD.show(body)
    pump()
    panel.createStructure()
    pump()
    panel.tabs.setCurrentIndex(FD.TABS.index("formers"))
    pump()
    count, undos = len(FS.formersOf(body)), doc.UndoCount
    panel.formerList.setCurrentRow(1)
    panel.formerButtons["add"].click()
    pump()
    check("Add a former: one more, one undo step", len(FS.formersOf(body)) == count + 1 and doc.UndoCount == undos + 1, (count, len(FS.formersOf(body)), doc.UndoCount - undos))
    panel.formerButtons["delete"].click()  # the one just added is the chosen one
    pump()
    check("Delete takes it away", len(FS.formersOf(body)) == count, len(FS.formersOf(body)))

    view = FreeCADGui.ActiveDocument.ActiveView
    view.viewFront()
    view.fitAll()
    settle(view)
    panel.formerList.setCurrentRow(1)
    pump()
    former = doc.getObject(panel.currentFormer)
    handles = FH.current()
    index = next((i for i, s in enumerate(handles.specs) if s["kind"] == "former"), None)
    check("the chosen former has its four balls, and the sections none", handles.kinds == ["former"] * 4, handles.kinds)
    check("the chosen former is selected and has a ball", index is not None and [o.Name for o in FreeCADGui.Selection.getSelection()] == [former.Name], index)
    start = None if index is None else ballPosition(handles, index)
    check("the ball of the former can be picked", start is not None)
    if start is not None:
        before, undos, widget = float(former.X), doc.UndoCount, handles.widget
        end = start + QtCore.QPoint(30, 0)
        QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, start)
        pump()
        for k in range(1, 7):
            QtTest.QTest.mouseMove(widget, start + QtCore.QPoint(5 * k, 0))
            pump()
        QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, end)
        pump()
        check("dragging it slides the former aft, in one undo step", former.X > before + 1 and doc.UndoCount == undos + 1, (before, float(former.X), doc.UndoCount - undos, panel.message.text()))
        doc.undo()
        pump()
        check("undo puts it back", abs(former.X - before) < 1e-6, (before, float(former.X)))

    # ------------------------------------------------------------ the canopy, clicked on the plans
    panel.tabs.setCurrentIndex(FD.TABS.index("structure"))
    pump()
    undos = doc.UndoCount
    panel.canopyButton.click()
    pump()
    check("the button starts the reading on the plans", panel.tracer is not None, panel.message.text())
    if panel.tracer is not None:
        collector = panel.tracer.collector
        base = body.Placement.Base
        targets = [FreeCAD.Vector(base.x + x, 0, base.z + z) for x, z in ((180, 56), (230, 80), (280, 88), (330, 78), (390, 58))]
        targets += [FreeCAD.Vector(base.x + 280, -30, 0), FreeCAD.Vector(base.x + 280, 30, 0)]
        for number, target in enumerate(targets, 1):
            settle(view)
            point = screenOf(view, collector, target)
            widget = view.graphicsView().viewport()
            if not (0 <= point.x() < widget.width() and 0 <= point.y() < widget.height()):
                check("point %d of the canopy is on the screen" % number, False, (point.x(), point.y()))
                break
            QtTest.QTest.mouseClick(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, point)
            pump()
        check("the seven points are entered", collector.complete(), collector.entered())
        collector.guide.validateButton.click()
        pump()
        found = CANOPY.canopyOf(body)
        check("Validate makes the canopy, in one undo step", found is not None and doc.UndoCount == undos + 1, (doc.UndoCount - undos, panel.message.text()))
        if found is not None:
            data = CANOPY.values(found)
            check("with the width and the line that were clicked", abs(data["width"] - 60) < 6 and abs(data["points"][0][0] - 180) < 6 and abs(data["points"][-1][0] - 390) < 6, data)
            check("the panel shows its width", panel.canopyWidth.isEnabled() and panel.canopyWidth.text() != "", panel.canopyWidth.text())
            doc.undo()
            pump()
            check("undo takes the canopy away", CANOPY.canopyOf(body) is None)
        else:
            collector.cancel()

    # ------------------------------------------------------------ the edges after save and reopen
    path = os.path.join(folder, "APD_SCN_fuselage_panel.FCStd")
    before, name = greyEdges(body), body.Name
    doc.saveAs(path)
    WD.shutdown()
    FreeCAD.closeDocument(doc.Name)
    doc = FreeCAD.openDocument(path)
    names.append(doc.Name)
    pump()
    after = greyEdges(doc.getObject(name))
    check("the light edges are kept after save and reopen", after == before, (before, after))
finally:
    FH.setShown(wanted)
    FH.setOutlineShown(outline)
    WD.shutdown()
    FH.clear()
    for name in names:
        if name in FreeCAD.listDocuments():
            FreeCAD.closeDocument(name)
    shutil.rmtree(folder, ignore_errors=True)

print("FUSELAGE PANEL DONE — %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
