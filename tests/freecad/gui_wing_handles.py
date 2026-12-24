"""Real-GUI scenario (roadmap 8.1.6): the 3D handles of the Wing panel. Run it INSIDE a FreeCAD with its interface, on a dedicated instance
(MCP ``execute_python_file``). Creates and closes the document ``APD_SCN_handles``.

Checks: a handle per panel when the dock shows the wing; a real mouse drag (press, moves, release on the 3D view) changes the span of the
panel and the dock shows it; the whole drag is ONE undo step; Escape takes a drag back; the handles go when the dock hides."""
import os
import sys

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtWidgets
from PySide6 import QtTest

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
for path in (ROOT, os.path.join(ROOT, "tests", "freecad")):
    if path not in sys.path:
        sys.path.insert(0, path)

from airplanedesign import live

live.reload()  # the code on disk, not what this session loaded

from airplanedesign import automation as A
import airplanedesign.modules.airPlaneWing.wingDock as WD
import airplanedesign.modules.airPlaneWing.wingHandles as WH
from airplanedesign.modules.airPlaneWing import panelEdit as PE

failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def logical(view, widget, point):
    """Widget (logical, top left) position of a 3D point: FreeCAD gives Coin pixels (device pixels, origin at the bottom left)."""
    x, y = view.getPointOnViewport(point)
    ratio = widget.devicePixelRatioF()
    return x / ratio, widget.height() - 1 - y / ratio


def pump():
    for _ in range(6):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()


doc = FreeCAD.newDocument("APD_SCN_handles")
doc.UndoMode = 1
try:
    FreeCADGui.setActiveDocument(doc.Name)
    made = A.create_wing({"rows": [
        {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
        {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 0, "twist": 0, "ribs": 1},
    ]}, document=doc.Name)
    doc.recompute()
    wing = doc.getObject(made["wing"])
    panels = list(wing.WingPanels)
    view = FreeCADGui.ActiveDocument.ActiveView
    view.viewTop()
    view.fitAll()
    pump()

    dock = WD.showDock()
    dock.followSelection([wing])
    pump()
    view.viewTop()
    view.fitAll()  # the dock took room from the 3D view: fit again
    pump()
    handles = WH.current()
    check("one handle per panel", handles is not None and len(handles.nodes) == len(panels), handles and len(handles.nodes))

    widget = view.graphicsView().viewport()
    tip = WH.tips(wing)[0]
    x, y = logical(view, widget, tip)
    before = PE.geometryOf(wing, panels[0])["span"]
    undo_before = len(doc.UndoNames)

    # ---- a drag of 40 pixels along the span
    QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y)))
    pump()
    check("press on the handle starts a drag", handles.drag is not None)
    for step in range(1, 9):
        QtTest.QTest.mouseMove(widget, QtCore.QPoint(int(x), int(y) - 5 * step))
        pump()
    QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y) - 40))
    pump()
    after = PE.geometryOf(wing, panels[0])["span"]
    check("the drag changed the span", abs(after - before) > 1.0, (before, after))
    check("the drag ended", handles.drag is None)
    check("the dock shows the new span", abs(dock.edits["span"].value() - after) < 0.06 or dock.currentPanel() is not panels[0], (dock.edits["span"].value(), after))
    check("one undo step for the whole drag", len(doc.UndoNames) == undo_before + 1, (undo_before, list(doc.UndoNames)))
    moved = WH.tips(wing)[0]
    check("the handle follows the junction", abs(handles.nodes[0][1].translation.getValue().getValue()[1] - moved.y) < 1e-3)
    doc.undo()
    doc.recompute()
    pump()
    check("one undo restores the span", abs(PE.geometryOf(wing, panels[0])["span"] - before) < 1e-6)

    # ---- Escape takes a drag back
    x, y = logical(view, widget, WH.tips(wing)[0])
    QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y)))
    started = WH.current().drag is not None
    for step in range(1, 7):
        QtTest.QTest.mouseMove(widget, QtCore.QPoint(int(x), int(y) - 5 * step))
        pump()
    changed = abs(PE.geometryOf(wing, panels[0])["span"] - before) > 1.0
    QtTest.QTest.keyClick(widget, QtCore.Qt.Key_Escape)
    pump()
    QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y) - 30))
    pump()
    check("Escape took the drag back", changed and abs(PE.geometryOf(wing, panels[0])["span"] - before) < 1e-6, (started, changed))

    # ---- the handles go with the dock
    dock.hide()
    pump()
    check("hiding the dock removes the handles", WH.current() is None)
finally:
    WD.shutdown()
    FreeCAD.closeDocument(doc.Name)

print("HANDLES DONE — %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
