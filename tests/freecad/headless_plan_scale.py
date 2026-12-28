"""The scale of the plan images (roadmap 8.3.2), in ``freecadcmd``: pixel <-> world conversions, a two-point calibration against a synthetic image of
known size (a bar of known length drawn at known pixels), the first point staying where it is, the factor being cumulative, the refusals, the
cross-check between two views, ``moveTo``.

    freecadcmd tests/freecad/headless_plan_scale.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys
import tempfile

import FreeCAD
from PySide import QtGui

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:
    pass
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign.modules.airPlanePlans import planImages as PI
from airplanedesign.modules.airPlanePlans import planScale as PS

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def near(a, b, tol=1e-6):
    return abs(a - b) < tol


def nearv(a, b, tol=1e-6):
    return (a - b).Length < tol


V = FreeCAD.Vector
folder = tempfile.mkdtemp(prefix="apd_scale_")
png = os.path.join(folder, "plan.png")
# a synthetic plan 1000 x 500 px with a bar from pixel (100, 250) to (900, 250): 800 px, drawn for a model whose bar is 1600 mm long
image = QtGui.QImage(1000, 500, QtGui.QImage.Format_RGB32)
image.fill(QtGui.QColor(255, 255, 255))
painter = QtGui.QPainter(image)
painter.setPen(QtGui.QColor(0, 0, 0))
painter.drawLine(100, 250, 900, 250)
painter.end()
image.save(png)

doc = FreeCAD.newDocument("plan_scale")
top = PI.addPlanImage(doc, "top", png, width=1000.0)
doc.recompute()

# ---- conversions
check("the plan keeps its size in pixels", (top.PixelWidth, top.PixelHeight) == (1000, 500), (top.PixelWidth, top.PixelHeight))
check("1000 mm for 1000 px: 1 mm per pixel", near(PS.mmPerPixel(top), 1.0))
check("the centre of the image is the centre of the plan, the corner pixel (0, 0) is its top left", nearv(PS.worldOf(top, (500, 250)), V(0, 0, 0)) and nearv(PS.worldOf(top, (0, 0)), V(-500, 250, 0)), (PS.worldOf(top, (500, 250)), PS.worldOf(top, (0, 0))))
check("pixelOf is the inverse of worldOf", all(near(PS.pixelOf(top, PS.worldOf(top, p))[0], p[0]) and near(PS.pixelOf(top, PS.worldOf(top, p))[1], p[1]) for p in ((0, 0), (100, 250), (900, 250), (777, 123))))
front = PI.addPlanImage(doc, "front", png, width=1000.0)
check("the same holds on a plan that is turned (the front view): the pixel (0, 0) is at the top left of the XZ plane", nearv(PS.worldOf(front, (0, 0)), V(-500, 0, 250)) and near(PS.pixelOf(front, V(-500, 0, 250))[1], 0.0), PS.worldOf(front, (0, 0)))

# ---- calibration: the bar (800 px) is 1600 mm in the real model
a, b = PS.worldOf(top, (100, 250)), PS.worldOf(top, (900, 250))
check("the bar measures 800 mm at the guessed scale", near(PS.measure(a, b), 800.0), PS.measure(a, b))
factor = PS.calibrate(top, a, b, 1600.0)
doc.recompute()
check("the factor is 2 and the plan is twice as big (2000 x 1000 mm)", near(factor, 2.0) and near(top.XSize.Value, 2000.0) and near(top.YSize.Value, 1000.0), (factor, top.XSize.Value))
check("the bar now measures 1600 mm: the same two pixels are 1600 mm apart", near(PS.measure(PS.worldOf(top, (100, 250)), PS.worldOf(top, (900, 250))), 1600.0), PS.measure(PS.worldOf(top, (100, 250)), PS.worldOf(top, (900, 250))))
check("the first point did not move", nearv(PS.worldOf(top, (100, 250)), a), (PS.worldOf(top, (100, 250)), a))
check("PlanScale and Calibrated are recorded", near(top.PlanScale, 2.0) and top.Calibrated is True, (top.PlanScale, top.Calibrated))
factor = PS.calibrate(top, PS.worldOf(top, (100, 250)), PS.worldOf(top, (900, 250)), 800.0)
check("calibrating again is cumulative (back to 1) and mm per pixel follows (1)", near(factor, 0.5) and near(top.PlanScale, 1.0) and near(PS.mmPerPixel(top), 1.0), (factor, top.PlanScale, PS.mmPerPixel(top)))

# ---- refusals
before = (top.XSize.Value, top.PlanScale, top.Placement.Base)
for name, args in (("two points that are the same", (a, a, 100.0)), ("a length that is zero", (a, b, 0.0)), ("a negative length", (a, b, -5.0))):
    try:
        PS.calibrate(top, *args)
        check("%s is refused" % name, False, "no error")
    except PI.PlanError as exc:
        check("%s is refused with a reason and nothing changes" % name, str(exc) and (top.XSize.Value, top.PlanScale, top.Placement.Base) == before, exc)

# ---- cross-check: a fuselage of 1500 mm along X, read in the top and in the front plan (3 mm off in the front one)
d = PS.crossCheck("top", V(0, 0, 0), V(1500, 10, 0), "front", V(0, 0, 0), V(1503, 0, 40))
check("top and front share X: 1500 against 1503, the difference is -3 mm (-0.2 %)", d["axis"] == "X" and near(d["length_a"], 1500.0) and near(d["length_b"], 1503.0) and near(d["difference_mm"], -3.0) and abs(d["difference_percent"] + 0.2) < 0.001, d)
d = PS.crossCheck("front", V(0, 0, 0), V(0, 0, 300), "side", V(5, 0, 0), V(5, 200, 301))
check("front and side share Z (300 against 301) and top and side share Y", d["axis"] == "Z" and near(d["difference_mm"], -1.0) and PS.crossCheck("top", V(), V(0, 700, 0), "side", V(), V(0, 702, 0))["axis"] == "Y", d)
for name, views in (("the same view twice", ("top", "top")), ("an unknown view", ("top", "back"))):
    try:
        PS.crossCheck(views[0], V(), V(1, 0, 0), views[1], V(), V(1, 0, 0))
        check("%s is refused" % name, False, "no error")
    except PI.PlanError:
        check("%s is refused" % name, True)

# ---- the references kept by a calibration, and the cross-check of a plan with the others
check("the calibration kept its two points and its real length", near(top.RefLength, 800.0) and nearv(top.RefPointA, a) and near(PS.measure(top.RefPointA, top.RefPointB), 800.0), (top.RefLength, top.RefPointA, top.RefPointB))
check("a single calibrated plan has nothing to be checked against", PS.crossCheckWith(doc, top) == [], PS.crossCheckWith(doc, top))
f2 = PS.worldOf(front, (100, 250))
f3 = PS.worldOf(front, (900, 250))
PS.calibrate(front, f2, f3, 803.0)  # the same bar read in the front plan: 803 mm along X instead of 800
checks = PS.crossCheckWith(doc, front)
check("calibrating the front plan checks it against the top one along X: 803 against 800, difference +3 mm", len(checks) == 1 and checks[0]["view"] == "top" and checks[0]["axis"] == "X" and near(checks[0]["difference_mm"], 3.0, 1e-3), checks)

# a calibration that shows no length along the shared axis (a height in the front plan, a span in the top one) is not compared: no false 100 %
PS.rememberReference(front, V(0, 0, 0), V(0, 0, 300), 300.0)
check("a plan calibrated on a height says nothing along X: no comparison with the top plan", PS.crossCheckWith(doc, front) == [], PS.crossCheckWith(doc, front))

# ---- moveTo: a feature of the plan goes where it is in the model
feature = PS.worldOf(top, (100, 250))
PS.moveTo(top, feature, V(0, 0, 0))
check("moveTo puts the picked feature at the target (the origin) and keeps the size", nearv(PS.worldOf(top, (100, 250)), V(0, 0, 0)) and near(top.XSize.Value, 1000.0), PS.worldOf(top, (100, 250)))

# ---- moveTo carries the two points of the calibration with the plan
move_doc = FreeCAD.newDocument("moveto")
moved = PI.addPlanImage(move_doc, "top", png)
move_doc.recompute()
PS.rememberReference(moved, V(10, 20, 0), V(110, 20, 0), 100.0)
PS.moveTo(moved, V(10, 20, 0), V(0, 0, 0))
check("moveTo moves the calibration points with the plan (they are still on the same pixels)", nearv(moved.RefPointA, V(0, 0, 0)) and nearv(moved.RefPointB, V(100, 0, 0)), (moved.RefPointA, moved.RefPointB))
FreeCAD.closeDocument(move_doc.Name)

# ---- turn a plan by any angle about its centre; its calibration turns with it
turn_doc = FreeCAD.newDocument("turn")
turned = PI.addPlanImage(turn_doc, "top", png)
turn_doc.recompute()
corner, centre = PS.worldOf(turned, (0, 0)), PS.worldOf(turned, (turned.PixelWidth / 2.0, turned.PixelHeight / 2.0))
PS.rememberReference(turned, corner, PS.worldOf(turned, (turned.PixelWidth, 0)), 1000.0)
ref_b = turned.RefPointB
PS.turn(turned, 90)
check("turned by 90 degrees clockwise the centre stays and the top-left corner goes to the top-right (seen from above)", nearv(PS.worldOf(turned, (turned.PixelWidth / 2.0, turned.PixelHeight / 2.0)), centre) and (PS.worldOf(turned, (0, 0)) - centre + V(centre.y - corner.y, corner.x - centre.x, 0)).Length < 1e-6)
after_corner = PS.worldOf(turned, (0, 0))
check("... the corner is still the same distance from the centre, 90 degrees further round clockwise", abs((after_corner - centre).Length - (corner - centre).Length) < 1e-6 and abs((after_corner - centre).dot(corner - centre)) < 1e-6 and ((corner - centre).cross(after_corner - centre)).z < 0, (corner, after_corner))
check("the two points of the calibration turned with the plan (they are still on the same pixels)", nearv(turned.RefPointA, PS.worldOf(turned, (0, 0))) and nearv(turned.RefPointB, PS.worldOf(turned, (turned.PixelWidth, 0))), (turned.RefPointA, turned.RefPointB))
PS.turn(turned, -90)
check("turning back by -90 restores the placement", nearv(PS.worldOf(turned, (0, 0)), corner))
PS.turn(turned, 0.5)
check("half a degree is a real rotation (the corner moved, the size did not)", 0.1 < (PS.worldOf(turned, (0, 0)) - corner).Length < 20.0 and near(turned.XSize.Value, 1000.0))
FreeCAD.closeDocument(turn_doc.Name)

# ---- saved and reopened
path = os.path.join(folder, "scaled.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
reopened = FreeCAD.openDocument(path)
saved = PI.plans(reopened)["top"]
check("reopened: the calibration (scale, size in pixels, calibrated) is kept", near(saved.PlanScale, 1.0) and saved.Calibrated is True and saved.PixelWidth == 1000, (saved.PlanScale, saved.Calibrated, saved.PixelWidth))
FreeCAD.closeDocument(reopened.Name)

print("PLAN SCALE DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
