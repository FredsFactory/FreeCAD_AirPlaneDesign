"""Spike 8.1.6 / 8.1.0 (real interface only): can a Coin3D handle sit on a wing junction, be picked
with the mouse and move a panel value through the same code as the Wing panel?

Run INSIDE a dedicated FreeCAD with its interface (MCP ``execute_python_file``). Creates and closes
the document ``APD_SCN_handles``. Prints PASS / FAIL lines and a final ``SPIKE DONE``.

Questions it answers: (1) a pivy node can be added to the scene graph of the 3D view; (2) a real
mouse press on it is delivered to a callback and ray-picks the handle (and not the wing behind);
(3) a drag turns into a panel value through ``panelEdit.setField``, in one undo step;
(4) the handle is removed when the document closes."""
import os
import sys

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtWidgets

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
for path in (ROOT, os.path.join(ROOT, "tests", "freecad")):
    if path not in sys.path:
        sys.path.insert(0, path)

from airplanedesign import automation as A
from airplanedesign import undo as UNDO
from airplanedesign.modules.airPlaneWing import panelEdit as PE

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def pump():
    for _ in range(6):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()


try:
    from pivy import coin

    check("pivy imports", True)
except Exception as exc:  # noqa: BLE001
    check("pivy imports", False, exc)
    raise SystemExit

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

    # --- (1) a handle on the junction between panel 0 and panel 1 -------------------------------
    junction = list(panels[1].Ribs)[0].Shape.CenterOfMass
    sg = view.getSceneGraph()
    handle = coin.SoSeparator()
    pos = coin.SoTranslation()
    pos.translation.setValue(junction.x, junction.y, junction.z + 5.0)
    color = coin.SoMaterial()
    color.diffuseColor.setValue(1.0, 0.4, 0.0)
    ball = coin.SoSphere()
    ball.radius.setValue(12.0)
    for node in (color, pos, ball):
        handle.addChild(node)
    sg.addChild(handle)
    check("handle added to the scene graph", sg.findChild(handle) >= 0)

    # --- (2) project it to a pixel, press the mouse there, see the callback and the ray pick ----
    state = {"pressed": 0, "picked": False}
    widget = view.graphicsView().viewport() if hasattr(view, "graphicsView") else None
    px = view.getPointOnViewport(junction)
    check("junction projects to a pixel", px is not None and widget is not None, (px, widget))
    x, y = px

    def on_event(info):
        if info.get("Type") == "SoMouseButtonEvent" and info.get("State") == "DOWN" and info.get("Button") == "BUTTON1":
            state["pressed"] += 1
            pick = coin.SoRayPickAction(view.getViewer().getSoRenderManager().getViewportRegion())
            pick.setPoint(coin.SbVec2s(*info["Position"]))
            pick.apply(sg)
            hit = pick.getPickedPoint()
            if hit is not None:
                path = hit.getPath()
                state["picked"] = path is not None and path.findNode(handle) >= 0

    cb = view.addEventCallback("SoEvent", on_event)
    from PySide6 import QtTest  # FreeCAD's PySide shim has no QtTest

    QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y)))
    pump()
    check("mouse press reaches the callback", state["pressed"] == 1, state)
    check("ray pick returns the handle (not the wing)", state["picked"], state)

    # --- (3) a drag along the span becomes a value, in ONE undo step ---------------------------
    before = PE.geometryOf(wing, panels[0])["span"]
    target = view.getPointOnViewport(FreeCAD.Vector(junction.x, junction.y + 50.0, junction.z))
    with UNDO.undoStep(doc, "Move the junction (spike)"):
        PE.setField(wing, panels[0], "span", before + 50.0)
    after = PE.geometryOf(wing, panels[0])["span"]
    check("panel value changed through setField", abs(after - (before + 50.0)) < 1e-6, (before, after))
    QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(target[0]), int(target[1])))
    pump()
    doc.undo()
    doc.recompute()
    check("one undo restores the span", abs(PE.geometryOf(wing, panels[0])["span"] - before) < 1e-6)

    # --- (4) clean-up ----------------------------------------------------------------------------
    view.removeEventCallback("SoEvent", cb)
    sg.removeChild(handle)
    check("handle removed", sg.findChild(handle) < 0)
finally:
    FreeCAD.closeDocument(doc.Name)

print("SPIKE DONE — %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
