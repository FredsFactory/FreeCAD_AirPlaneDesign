"""Real-GUI scenario (roadmap 8.3.3): read the planform of a wing off the plans with real clicks and fill the wizard table. Run it INSIDE a FreeCAD with
its interface, on a dedicated instance (MCP ``execute_python_file``). Creates and closes the document ``APD_SCN_plan_trace``.

A synthetic top plan is made (a wing of KNOWN dimensions drawn at known pixels), added and calibrated; the 8 points of a 3-panel wing are clicked on the
3D view with real mouse events and the rows the wizard table receives are compared with the known dimensions. The positions of the clicks on the screen
are found by the same chain as the picker (a ray, then the plane of the plan): a first pass over a grid of screen positions gives the plan's pixels."""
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
from airplanedesign.modules.airPlanePlans import planScale as PS
from airplanedesign.modules.airPlanePlans.planPicker import PlanPicker
from airplanedesign.modules.airPlanePlans.planTrace import PlanformTracer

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


# the plan: 2000 x 1000 px = 2000 x 1000 mm once calibrated (1 px = 1 mm); the wing is drawn from pixel (200, 100) with its root chord on the left
KNOWN = [(400, 250, 200, 30), (300, 200, 150, 40), (200, 150, 80, 50)]  # span, root chord, tip chord, sweep
folder = tempfile.mkdtemp(prefix="apd_trace_")
png = os.path.join(folder, "plan.png")
image = QtGui.QImage(2000, 1000, QtGui.QImage.Format_RGB32)
image.fill(QtGui.QColor(240, 240, 240))
image.save(png)

stations = []  # (leading edge pixel, trailing edge pixel) of each station: x to the right (chord), y of the image downwards would be span; the plan has the span along Y (up)
x, y = 300.0, 800.0  # pixel of the root leading edge
stations.append(((x, y), (x + KNOWN[0][1], y)))
for span, root_chord, tip_chord, sweep in KNOWN:
    y -= span  # up in the image = +Y in the model
    x += sweep
    stations.append(((x, y), (x + tip_chord, y)))
wanted = [p for pair in stations for p in pair]  # 8 pixel positions, root first

doc = FreeCAD.newDocument("APD_SCN_plan_trace")
try:
    FreeCADGui.setActiveDocument(doc.Name)
    plane = PC.addPlan(doc, "top", png)
    doc.recompute()
    view = FreeCADGui.ActiveDocument.ActiveView
    view.viewTop()
    view.fitAll()
    settle(view)
    widget = view.graphicsView().viewport()
    # calibrate: the whole image width is 2000 mm
    a, b = PS.worldOf(plane, (0, 500)), PS.worldOf(plane, (2000, 500))
    PC.calibrate(doc, plane, a, b, 2000.0)
    doc.recompute()
    pump()
    view.fitAll()
    settle(view)

    # where each wanted pixel is on the screen: scan the plan with a picker that is never completed, to learn the world point of screen positions
    probe = PlanPicker(view, plane, 10 ** 6, lambda pts: None)  # never completed: only used to read where the screen is on the plan
    ratio = widget.devicePixelRatioF()
    coin_height = view.getViewer().getSoRenderManager().getViewportRegion().getViewportSizePixels()[1]

    def world_of_screen(qx, qy):
        return probe.worldPoint((qx * ratio, coin_height - 1 - qy * ratio))

    # the screen position of a world point: two reference points and the (affine, orthographic top view) mapping between screen and plan
    p0, p1, p2 = world_of_screen(100, 100), world_of_screen(500, 100), world_of_screen(100, 400)
    sx = (p1.x - p0.x) / 400.0  # mm per logical pixel in X
    sy = (p0.y - p2.y) / 300.0  # mm per logical pixel in Y (the screen y goes down, the model Y goes up)

    def screen_of(world):
        return QtCore.QPoint(int(round(100 + (world.x - p0.x) / sx)), int(round(100 + (p0.y - world.y) / sy)))

    targets = [PS.worldOf(plane, pixel) for pixel in wanted]
    clicks_at = [screen_of(t) for t in targets]
    probe.close()
    check("the 8 stations are on the screen", all(0 <= c.x() < widget.width() and 0 <= c.y() < widget.height() for c in clicks_at), [(c.x(), c.y()) for c in clicks_at])

    result = {}
    prompts = []
    tracer = PlanformTracer(view, plane, 3, None, done=lambda rows, report: result.update(rows=rows, report=report), prompt=prompts.append)
    check("the first prompt is the 1st of 8 points", prompts and "1" in prompts[0] and "8" in prompts[0], prompts)  # "Point 1 of 8" / "Point 1 sur 8": whatever the language
    guide = tracer.collector.guide
    check("the guide of the planform stays on the screen with the 8 points listed, at the first", guide is not None and guide.isVisible() and len(guide.labels) == 8 and guide.index == 0, None if guide is None else (len(guide.labels), guide.index))
    for count, point in enumerate(clicks_at, 1):
        QtTest.QTest.mouseClick(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, point)
        pump()
        if count == 3 and guide is not None:
            check("after three real clicks the guide is at the fourth point", guide.index == 3 and guide.list.item(3).text().startswith("\u25b6"), guide.index)
    check("after the last click the points are collected but not applied: the guide stays, Validate is on, no rows yet", guide.isVisible() and guide.validateButton.isEnabled() and "rows" not in result and tracer.collector.complete(), list(result))
    # a point entered is dragged with the mouse (real events), the outline follows
    collector = tracer.collector

    def mouse(kind, where, buttons):
        local = QtCore.QPointF(where)
        event = QtGui.QMouseEvent(kind, local, QtCore.QPointF(widget.mapToGlobal(where)), QtCore.Qt.LeftButton, buttons, QtCore.Qt.NoModifier)
        QtWidgets.QApplication.sendEvent(widget, event)
        pump()

    check("the leading and trailing edges and the chords are drawn: 2 + 2 + 3 lines for 2 stations... (3 panels: 3 + 3 + 4)", len(collector.shown[0]) == 10, len(collector.shown[0]))
    kept = collector.points[2]
    there = clicks_at[2] + QtCore.QPoint(20, -15)
    mouse(QtCore.QEvent.MouseButtonPress, clicks_at[2], QtCore.Qt.LeftButton)
    check("a press on the marker of a point takes it", collector.dragging is not None and collector.dragging[0] == 2, collector.dragging)
    mouse(QtCore.QEvent.MouseMove, there, QtCore.Qt.LeftButton)
    mouse(QtCore.QEvent.MouseButtonRelease, there, QtCore.Qt.NoButton)
    moved = collector.points[2]
    check("the drag moved the point by the move of the mouse, and the outline follows", collector.dragging is None and abs(moved.x - kept.x - 20 * sx) < 2 * abs(sx) and abs(moved.y - kept.y - 15 * abs(sy)) < 2 * abs(sy)
          and any(a.distanceToPoint(moved) < 0.01 or b.distanceToPoint(moved) < 0.01 for a, b, _c in collector.shown[0]) and guide.validateButton.isEnabled(), (kept, moved, sx, sy))
    mouse(QtCore.QEvent.MouseButtonPress, there, QtCore.Qt.LeftButton)
    mouse(QtCore.QEvent.MouseMove, clicks_at[2], QtCore.Qt.LeftButton)
    mouse(QtCore.QEvent.MouseButtonRelease, clicks_at[2], QtCore.Qt.NoButton)
    check("dragged back", collector.points[2].distanceToPoint(kept) < 2 * abs(sx), (kept, collector.points[2]))
    guide._select(5)
    QtTest.QTest.mouseClick(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, clicks_at[5])  # redo the sixth point with a real click, at the same place
    pump()
    check("a point redone from the list with a real click replaces it and the panel is back to 'all entered'", tracer.collector.cursor == 8 and tracer.collector.complete(), tracer.collector.cursor)
    tracer.collector.validate()
    pump(3)
    check("when validated the guide is gone", not guide.isVisible())
    check("after 8 clicks the tracer is done and the prompts followed (the last one was the 8th point)", "rows" in result and any("8" in p for p in prompts), (list(result), prompts[-2:]))
    rows = result.get("rows", [])
    tolerance = max(abs(sx), abs(sy)) * 1.5  # one pixel of the screen, in mm
    ok = len(rows) == 3 and all(abs(r["span"] - k[0]) < tolerance and abs(r["root_chord"] - k[1]) < tolerance and abs(r["tip_chord"] - k[2]) < tolerance and abs(r["sweep"] - k[3]) < tolerance for r, k in zip(rows, KNOWN))
    check("the rows read off the plan are the known wing (span, chords, sweep) within a screen pixel (%.2f mm)" % tolerance, ok, [{k: round(v, 1) for k, v in r.items() if k in ("span", "root_chord", "tip_chord", "sweep")} for r in rows])
finally:
    FreeCAD.closeDocument(doc.Name)

print("PLAN TRACE GUI DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
