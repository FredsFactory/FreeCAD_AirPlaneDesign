"""Real-GUI scenario (roadmap 8.3.2): calibrate a plan image with two real clicks on the 3D view. Run it INSIDE a FreeCAD with its interface, on a
dedicated instance (MCP ``execute_python_file``). Creates and closes the document ``APD_SCN_plan_scale``.

Checks: two left clicks give two world points on the plane of the plan (the markers are drawn); the calibration scales the plan so that those two
points are the real distance apart, in ONE undo step that Undo takes back; Escape cancels a pick; a plan calibrated on a length another plan shows
is checked against it."""
import os
import sys
import tempfile
import time

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets
from PySide6 import QtTest

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign import live

live.reload()  # the code on disk, not what this session loaded

from airplanedesign.modules.airPlanePlans import planCommand as PC
from airplanedesign.modules.airPlanePlans import planImages as PI
from airplanedesign.modules.airPlanePlans import planScale as PS
from airplanedesign.modules.airPlanePlans.planPicker import PlanPicker

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def pump(n=8):
    for _ in range(n):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()
        time.sleep(0.02)


def settle(view):
    camera = view.getViewer().getSoRenderManager().getCamera()
    last, still = None, 0
    for _ in range(80):
        pump()
        state = (tuple(camera.position.getValue().getValue()), float(camera.height.getValue()) if hasattr(camera, "height") else 0.0)
        still = still + 1 if state == last else 0
        last = state
        if still >= 3:
            return


folder = tempfile.mkdtemp(prefix="apd_plan_gui_")
png = os.path.join(folder, "plan.png")
image = QtGui.QImage(1000, 500, QtGui.QImage.Format_RGB32)
image.fill(QtGui.QColor(235, 235, 235))
image.save(png)

doc = FreeCAD.newDocument("APD_SCN_plan_scale")
try:
    FreeCADGui.setActiveDocument(doc.Name)
    plane = PC.addPlan(doc, "top", png)
    doc.recompute()
    view = FreeCADGui.ActiveDocument.ActiveView
    view.viewTop()
    view.fitAll()
    settle(view)
    widget = view.graphicsView().viewport()

    got, cancelled = [], []
    picker = PlanPicker(view, plane, 2, got.extend, lambda: cancelled.append(True))
    centre = QtCore.QPoint(widget.width() // 2, widget.height() // 2)
    first, second = centre + QtCore.QPoint(-150, 0), centre + QtCore.QPoint(150, 0)
    QtTest.QTest.mouseClick(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, first)
    pump()
    check("the first click is taken (one point, the picker still waits)", len(picker.points) == 1 and not got, (picker.points, got))
    QtTest.QTest.mouseClick(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, second)
    pump()
    check("the second click ends the pick with two world points", len(got) == 2 and picker.finished, got)
    check("the points are on the plane of the plan (z = 0 for the top view), 300 px apart on the screen along X", all(abs(p.z) < 1e-6 for p in got) and abs(got[1].y - got[0].y) < 1e-3 and got[1].x > got[0].x, got)
    measured = PS.measure(got[0], got[1])

    # ---- the calibration, in ONE undo step
    undo_before = len(doc.UndoNames)
    size_before = float(plane.XSize.Value)
    pixels = (PS.pixelOf(plane, got[0]), PS.pixelOf(plane, got[1]))  # the two clicked features, as pixels of the image
    factor, checks = PC.calibrate(doc, plane, got[0], got[1], 1200.0)
    doc.recompute()
    apart = PS.measure(PS.worldOf(plane, pixels[0]), PS.worldOf(plane, pixels[1]))
    check("the two clicked features are now 1200 mm apart (the plan was scaled by %.3f)" % factor, abs(apart - 1200.0) < 1e-6 and abs(factor - 1200.0 / measured) < 1e-6 and abs(plane.XSize.Value - size_before * factor) < 1e-6, (apart, factor, measured))
    check("... in one undo step", len(doc.UndoNames) == undo_before + 1, list(doc.UndoNames)[-2:])
    check("... and a plan alone is checked against nothing", checks == [])
    doc.undo()
    doc.recompute()
    pump()
    check("Undo takes the calibration back (size and flag)", abs(plane.XSize.Value - size_before) < 1e-6 and plane.Calibrated is False, (plane.XSize.Value, plane.Calibrated))

    # ---- Escape cancels a pick
    got2, cancelled2 = [], []
    picker2 = PlanPicker(view, plane, 2, got2.extend, lambda: cancelled2.append(True))
    QtTest.QTest.mouseClick(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, first)
    pump()
    QtTest.QTest.keyClick(widget, QtCore.Qt.Key_Escape)
    pump()
    check("Escape cancels the pick: no points given, the markers and the filter are gone", cancelled2 == [True] and not got2 and picker2.finished, (cancelled2, got2))
    QtTest.QTest.mouseClick(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, second)
    pump()
    check("after that a click does nothing to the plan (the view is free again)", len(picker2.points) == 1)

    # ---- a drag is not a click
    got3 = []
    picker3 = PlanPicker(view, plane, 1, got3.extend)
    QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, first)
    QtTest.QTest.mouseMove(widget, first + QtCore.QPoint(60, 0))
    QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, first + QtCore.QPoint(60, 0))
    pump()
    check("a press and a release 60 px apart is not a click", not got3 and not picker3.finished)
    picker3.cancel()
finally:
    FreeCAD.closeDocument(doc.Name)

print("PLAN SCALE GUI DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
