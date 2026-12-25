"""Cutting a three-view sheet (roadmap 8.3.6), in ``freecadcmd``: a synthetic sheet with three views at known places and a coloured corner each. The crop
has the size asked and the right pixels, a rotation by 90 degrees swaps its sides and moves the corner where it must go, the plans are added to the aircraft
in ONE undo step (replacing the ones already there), every refusal touches nothing, and the proposal of rectangles finds separate views and says nothing
clever about views that touch.

    freecadcmd tests/freecad/headless_sheet_cut.py        # prints PASS / FAIL lines and ALL OK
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

from airplanedesign.modules.airPlanePlane import planeCommand as PLC
from airplanedesign.modules.airPlanePlans import planImages as PI
from airplanedesign.modules.airPlanePlans import sheetCut as SC

failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


RED, GREEN, BLUE = QtGui.QColor(255, 0, 0), QtGui.QColor(0, 160, 0), QtGui.QColor(0, 0, 255)
VIEWS = {  # the views of the synthetic sheet (x0, y0, x1, y1): a black frame and a coloured square in its top-left corner
    "top": ((40, 40, 540, 380), RED),
    "nose": ((600, 40, 940, 260), GREEN),
    "profile": ((40, 460, 740, 700), BLUE),
}


def makeSheet(path, touching=False):
    image = QtGui.QImage(1000, 760, QtGui.QImage.Format_RGB32)
    image.fill(QtGui.QColor(255, 255, 255))
    painter = QtGui.QPainter(image)
    for name, ((x0, y0, x1, y1), colour) in VIEWS.items():
        if touching and name == "nose":
            x0, y0, x1, y1 = 530, 40, 940, 260  # overlaps the top view
        painter.setPen(QtGui.QPen(QtGui.QColor(0, 0, 0), 5))
        painter.drawRect(x0, y0, x1 - x0, y1 - y0)
        painter.fillRect(x0 + 10, y0 + 10, 40, 40, colour)
    painter.end()
    image.save(path)


def red(image, x, y):
    colour = QtGui.QColor(image.pixel(x, y))
    return colour.red() > 200 and colour.green() < 60 and colour.blue() < 60


folder = tempfile.mkdtemp(prefix="apd_sheet_test_")
sheet = os.path.join(folder, "sheet.png")
makeSheet(sheet)
image = SC.loadSheet(sheet)

# ---- the crop
top_box = VIEWS["top"][0]
crop = SC.cropImage(image, top_box)
check("a crop has the size of the rectangle", (crop.width(), crop.height()) == (500, 340), (crop.width(), crop.height()))
check("... and the pixels of the sheet (the red square is in the top-left corner)", red(crop, 25, 25) and not red(crop, 475, 25))
turned = SC.cropImage(image, top_box, 90)
check("turned by 90 degrees clockwise: the sides swap and the top-left corner goes to the top-right", (turned.width(), turned.height()) == (340, 500) and red(turned, 340 - 25, 25) and not red(turned, 25, 25), (turned.width(), turned.height()))
check("turned by 180 degrees the corner goes bottom-right", red(SC.cropImage(image, top_box, 180), 500 - 25, 340 - 25))
check("turned by 270 degrees the corner goes bottom-left", red(SC.cropImage(image, top_box, 270), 25, 500 - 25))
check("a rectangle drawn from the bottom-right to the top-left is the same crop", SC.cropImage(image, (540, 380, 40, 40)).size() == crop.size())

# ---- a free rotation: any angle, the new corners white, nothing lost
free = SC.cropImage(image, top_box, 45)
expected = int(round((500 + 340) / 2 ** 0.5))
check("turned by 45 degrees the picture holds the turned rectangle (about %d x %d)" % (expected, expected), abs(free.width() - expected) <= 3 and abs(free.height() - expected) <= 3, (free.width(), free.height()))
check("... its new corners are white, not black or transparent", QtGui.QColor(free.pixel(1, 1)).getRgb()[:3] == (255, 255, 255) and QtGui.QColor(free.pixel(free.width() - 2, free.height() - 2)).getRgb()[:3] == (255, 255, 255))
check("... and the red square is still there", any(red(free, x, y) for x in range(0, free.width(), 3) for y in range(0, free.height(), 3)))
small = SC.cropImage(image, top_box, 0.5)
check("a crooked scan is straightened by half a degree: the picture grows by a few pixels only", 500 < small.width() < 520 and 340 < small.height() < 360, (small.width(), small.height()))
check("a negative angle is the same as its complement (-90 is 270)", SC.cropImage(image, top_box, -90).size() == SC.cropImage(image, top_box, 270).size() and red(SC.cropImage(image, top_box, -90), 25, 500 - 25))

# ---- the refusals
for name, box, rotation in (("a rectangle outside the sheet", (900, 600, 1200, 800), 0), ("an empty rectangle", (50, 50, 50, 300), 0), ("a tiny rectangle", (50, 50, 60, 60), 0), ("a rotation beyond a full turn", top_box, 400), ("a rotation that is not a number", top_box, "abc")):
    try:
        SC.cropImage(image, box, rotation)
        check("%s is refused" % name, False, "no error")
    except PI.PlanError as exc:
        check("%s is refused, with the reason" % name, bool(str(exc)))
try:
    SC.loadSheet(os.path.join(folder, "missing.png"))
    check("a missing sheet is refused", False, "no error")
except PI.PlanError:
    check("a missing sheet is refused", True)

# ---- the plans of an aircraft, in one undo step
doc = FreeCAD.newDocument("sheet")
doc.UndoMode = 1
plane = PLC.createPlane(doc)
cuts = {"top": (VIEWS["top"][0], 0), "nose": (VIEWS["nose"][0], 0), "profile": (VIEWS["profile"][0], 0)}
added = SC.addSheetPlans(doc, plane, sheet, cuts)
doc.recompute()
check("the three views are the plans top, side (nose-on) and front (profile) of the aircraft", set(added) == {"top", "nose", "profile"} and set(PI.plans(doc, plane)) == {"top", "side", "front"} and all(p in PI.plansGroup(doc, False, plane).Group for p in added.values()), set(PI.plans(doc, plane)))
check("each plan has the size of its crop in pixels", (added["top"].PixelWidth, added["top"].PixelHeight) == (500, 340) and (added["nose"].PixelWidth, added["nose"].PixelHeight) == (340, 220) and (added["profile"].PixelWidth, added["profile"].PixelHeight) == (700, 240))
check("the plan remembers the sheet, the rectangle and the rotation it was cut with", "sheet.png" in added["top"].SourceFile and "rotation 0" in added["top"].SourceFile and "40, 40, 540, 380" in added["top"].SourceFile, added["top"].SourceFile)
sheet_object = SC.sheetOf(plane)
check("the sheet is kept in the aircraft (hidden, embedded, not a plan) with the cuts it was cut with", sheet_object is not None and set(PI.plans(doc, plane)) == {"top", "side", "front"} and os.path.exists(sheet_object.ImageFile) and set(SC.cutsOf(sheet_object)) == {"top", "nose", "profile"} and SC.cutsOf(sheet_object)["top"] == ((40, 40, 540, 380), 0.0), SC.cutsOf(sheet_object) if sheet_object else None)
doc.undo()
doc.recompute()
check("one undo takes the three plans and their group back", PI.plans(doc, plane) == {} and PI.plansGroup(doc, create=False, plane=plane) is None, PI.plans(doc, plane))
doc.redo()
doc.recompute()
SC.addSheetPlans(doc, plane, sheet, {"top": (VIEWS["top"][0], 90)})
check("cutting a view again replaces its plan (and only that one), now turned", len(PI.plans(doc, plane)) == 3 and (PI.plans(doc, plane)["top"].PixelWidth, PI.plans(doc, plane)["top"].PixelHeight) == (340, 500), {k: (v.PixelWidth, v.PixelHeight) for k, v in PI.plans(doc, plane).items()})
# ---- the cut is reopened and corrected: the sheet and the cuts come back, a new cut replaces the plans and keeps ONE sheet
path = os.path.join(folder, "aircraft.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(path)
plane = next(o for o in doc.Objects if PI.isPlane(o))
sheet_object = SC.sheetOf(plane)
check("reopened: the sheet is still in the aircraft, with its image and its cuts", sheet_object is not None and os.path.exists(sheet_object.ImageFile) and SC.cutsOf(sheet_object)["top"] == ((40, 40, 540, 380), 90.0), SC.cutsOf(sheet_object) if sheet_object else None)
corrected = dict(SC.cutsOf(sheet_object))
corrected["top"] = ((40, 40, 540, 380), 12.5)
SC.addSheetPlans(doc, plane, sheet_object.ImageFile, corrected)
check("cutting again from the kept sheet: still ONE sheet, the new angle is kept, the plan is the turned crop", len([o for o in doc.Objects if "PlanSheet" in o.PropertiesList]) == 1 and SC.cutsOf(SC.sheetOf(plane))["top"] == ((40, 40, 540, 380), 12.5) and PI.plans(doc, plane)["top"].PixelWidth > 500, SC.cutsOf(SC.sheetOf(plane)))
before = {k: v.Name for k, v in PI.plans(doc, plane).items()}
for name, cuts_bad in (("an unknown view", {"back": (top_box, 0)}), ("no view at all", {}), ("one bad rectangle among good ones", {"top": (top_box, 0), "nose": ((900, 600, 1200, 800), 0)})):
    try:
        SC.addSheetPlans(doc, plane, sheet, cuts_bad)
        check("%s is refused" % name, False, "no error")
    except PI.PlanError:
        check("%s is refused and nothing was touched" % name, {k: v.Name for k, v in PI.plans(doc, plane).items()} == before)
FreeCAD.closeDocument(doc.Name)

# ---- the proposal of rectangles
boxes = SC.suggestBoxes(sheet)
found = {name: any(abs(b[0] - v[0][0]) < 25 and abs(b[1] - v[0][1]) < 25 and abs(b[2] - v[0][2]) < 25 and abs(b[3] - v[0][3]) < 25 for b in boxes) for name, v in VIEWS.items()}
check("three separate views are found, each rectangle within 25 pixels of the view", all(found.values()) and len(boxes) == 3, (found, boxes))
check("the biggest block comes first", (boxes[0][2] - boxes[0][0]) * (boxes[0][3] - boxes[0][1]) >= (boxes[-1][2] - boxes[-1][0]) * (boxes[-1][3] - boxes[-1][1]))
touching = os.path.join(folder, "touching.png")
makeSheet(touching, touching=True)
check("two views that touch make ONE block (the user has to correct it)", len(SC.suggestBoxes(touching)) == 2, SC.suggestBoxes(touching))
blank = os.path.join(folder, "blank.png")
white = QtGui.QImage(300, 200, QtGui.QImage.Format_RGB32)
white.fill(QtGui.QColor(255, 255, 255))
white.save(blank)
check("a blank sheet gives no rectangle", SC.suggestBoxes(blank) == [])

print("SHEET CUT DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
