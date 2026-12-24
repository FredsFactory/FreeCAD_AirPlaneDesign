"""Frames of the README animation, from the example wing ``test.fcstd`` (three panels, a tube spar, two strip spars, two combs): the file
is opened, everything is hidden, then the panels and the structure elements are shown one after the other (a wing built by code with the
same elements has its ribs cut wrongly when a panel has a dihedral: the recording does not rebuild them), then the 3D handles are used with
real mouse events and every drag is undone.

Run it INSIDE a FreeCAD with its interface, on a dedicated instance, through the MCP bridge (``execute_python_file``). It creates and closes
the document ``APD_README_DEMO`` and writes ``frame_0000.png`` ... and ``frames.json`` (file, caption, seconds) in ``OUT``. Then
``python3 scripts/readme_demo_gif.py OUT docs/images/wing-demo.gif`` makes the animation (Pillow only). The frames are grabs of the whole main
window (Qt ``QWidget.grab``: the 3D view, the tree and the Wing panel are in them).
"""
import json
import os
import sys
import time

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtWidgets
from PySide6 import QtTest

OUT = os.environ.get("APD_DEMO_OUT", "/tmp/apd_demo_frames")
ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign import live

live.reload()

import airplanedesign.modules.airPlaneWing.wingDock as WD
import airplanedesign.modules.airPlaneWing.wingHandles as WH

os.makedirs(OUT, exist_ok=True)
for name in os.listdir(OUT):
    if name.startswith("frame_") or name == "frames.json":
        os.remove(os.path.join(OUT, name))
frames = []
main = FreeCADGui.getMainWindow()


def pump(n=6, pause=0.03):
    for _ in range(n):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()
        time.sleep(pause)


def settle(view):
    """Wait until the camera stops moving (FreeCAD animates a change of view)."""
    camera = view.getViewer().getSoRenderManager().getCamera()
    last, still = None, 0
    for _ in range(80):
        pump(2)
        state = (tuple(camera.position.getValue().getValue()), float(camera.height.getValue()) if hasattr(camera, "height") else 0.0)
        still = still + 1 if state == last else 0
        last = state
        if still >= 3:
            return


def snap(caption, seconds=0.6):
    pump(4)
    name = "frame_%04d.png" % len(frames)
    main.grab().save(os.path.join(OUT, name))
    frames.append({"file": name, "caption": caption, "seconds": seconds})


SOURCE = os.environ.get("APD_DEMO_SOURCE", "/Users/frederic.nivoix/Downloads/test.fcstd")
doc = None
try:
    doc = FreeCAD.openDocument(SOURCE)
    doc.UndoMode = 1
    FreeCADGui.setActiveDocument(doc.Name)
    pump(20)
    view = FreeCADGui.ActiveDocument.ActiveView
    wing = doc.getObject("Wing")
    panels = list(wing.WingPanels)
    structure = {o.Name: o for o in wing.StructureElements}
    shown = lambda objs, flag: [setattr(o, "Visibility", flag) for o in objs]
    ribs_of = lambda panel: list(panel.Ribs)
    every = [o for o in doc.Objects if hasattr(o, "Visibility")]
    shown(every, False)
    dock = WD.showDock()
    view.viewTop()
    settle(view)
    pump(20)
    snap("The AirPlaneDesign workbench: an empty document and the Wing panel", 1.6)

    # ---- 1. the wing, panel by panel
    captions = [
        "1 - Create the wing: first panel (400 mm, chord 250 -> 200)",
        "1 - Add panel 2 (300 mm, chord 200 -> 150, dihedral 60 mm)",
        "1 - Add panel 3 (200 mm, chord 150 -> 80, dihedral 80 mm)",
    ]
    for n, panel in enumerate(panels):
        shown([panel] + ribs_of(panel), True)
        dock.followSelection([wing])
        view.fitAll()
        settle(view)
        snap(captions[n], 1.6)
    view.viewIsometric()
    view.fitAll()
    settle(view)
    snap("The wing: three panels with their ribs", 1.8)

    # ---- 2. the structure
    def reveal(name, caption):
        element = structure[name]
        body = doc.getObject(name + "Body")
        shown([element] + ([body] if body is not None else []), True)
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(body if body is not None else element)  # highlighted: it is the one that was just added
        pump(10)
        settle(view)
        snap(caption, 1.6)
        FreeCADGui.Selection.clearSelection()
        pump(5)

    reveal("WingSpar", "2 - A strip spar on the top surface")
    reveal("WingSpar001", "2 - A tube spar on the mean line (the wing key)")
    reveal("WingSpar002", "2 - A second strip spar on the bottom surface")
    reveal("WingCombRear", "2 - A comb behind the bottom spar")
    reveal("WingCombFront", "2 - A comb in front of the top spar")
    dock.followSelection([wing])
    snap("The structure is done: three spars and two combs, cut into every rib", 2.0)

    # ---- 3. the handles
    view.viewTop()
    view.fitAll()
    settle(view)
    dock.followSelection([wing])
    pump(10)
    snap("3 - The 3D handles: orange = leading edge, cyan = trailing edge, magenta = the whole wing", 2.2)

    def drag(index, dx, dy, caption, steps_=10, every=2):
        handles = WH.current()
        widget = handles.widget
        width, height = handles.viewer.getSoRenderManager().getViewportRegion().getViewportSizePixels()
        ratio = widget.devicePixelRatioF()
        # the camera's projection is only roughly where a ball is drawn (tens of pixels off): look around it, not over the whole view (a pick
        # costs a traversal of the whole scene, structure included)
        guess = handles.view.getPointOnViewport(WH.tips(handles.wing)[index])
        hits = [(x, y) for x in range(int(guess[0]) - 240, int(guess[0]) + 241, 16) for y in range(int(guess[1]) - 240, int(guess[1]) + 241, 16)
                if 0 <= x < width and 0 <= y < height and handles._pick((x, y)) == index]
        x = sum(p[0] for p in hits) / len(hits) / ratio
        y = widget.height() - 1 - sum(p[1] for p in hits) / len(hits) / ratio
        QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y)))
        pump(5)
        snap(caption, 0.5)
        for i in range(1, steps_ + 1):
            QtTest.QTest.mouseMove(widget, QtCore.QPoint(int(x + dx * i / steps_), int(y + dy * i / steps_)))
            pump(5)
            if i % every == 0:
                snap(caption, 0.25)
        QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x + dx), int(y + dy)))
        pump(20)
        settle(view)
        snap(caption + " - released: the wing is recomputed once", 1.4)
        doc.undo()
        doc.recompute()
        pump(20)
        snap("Ctrl+Z: one undo step takes the whole drag back", 0.9)

    n = len(WH.current().nodes)
    drag(0, 0, -30, "Drag an orange ball up: the span of the panel grows")
    drag(3, 25, 0, "Drag a cyan ball sideways: the tip chord changes")
    drag(0, 30, 0, "Drag an orange ball sideways: the sweep changes")
    drag(n - 1, 50, 30, "The magenta ball moves the whole wing (to place it against a fuselage)")
    snap("Every change is one undo step; the wing is back as it was", 2.0)
finally:
    json.dump(frames, open(os.path.join(OUT, "frames.json"), "w"), indent=1)
    WD.shutdown()
    if doc is not None and doc.Name in FreeCAD.listDocuments():
        FreeCAD.closeDocument(doc.Name)  # never saved: the example file stays as it is

print("FRAMES DONE:", len(frames), "in", OUT)
