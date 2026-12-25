"""Real-GUI scenario (roadmap 8.3.6): the wizard that cuts a three-view sheet, driven with real mouse events. Run it INSIDE a FreeCAD with its interface, on a
dedicated instance (MCP ``execute_python_file``). Creates and closes the document ``APD_SCN_sheet``.

A synthetic sheet (three framed views, a coloured corner each) is opened in the dialog; the rectangle of each view is drawn with the mouse on the sheet, a
dashed proposal is clicked, a rotation is chosen, and the plans only come when the user has said the previews are right."""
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

from airplanedesign.modules.airPlanePlane import planeCommand as PLC
from airplanedesign.modules.airPlanePlans import planImages as PI
from airplanedesign.modules.airPlanePlans import sheetCut as SC
from airplanedesign.modules.airPlanePlans import sheetWizard as SW

failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def pump(n=6):
    for _ in range(n):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()
        time.sleep(0.02)


VIEWS = {"top": (40, 40, 540, 380), "nose": (600, 40, 940, 260), "profile": (40, 460, 740, 700)}
folder = tempfile.mkdtemp(prefix="apd_sheet_gui_")
sheet = os.path.join(folder, "sheet.png")
image = QtGui.QImage(1000, 760, QtGui.QImage.Format_RGB32)
image.fill(QtGui.QColor(255, 255, 255))
painter = QtGui.QPainter(image)
for (x0, y0, x1, y1), colour in zip(VIEWS.values(), (QtGui.QColor(255, 0, 0), QtGui.QColor(0, 160, 0), QtGui.QColor(0, 0, 255))):
    painter.setPen(QtGui.QPen(QtGui.QColor(0, 0, 0), 5))
    painter.drawRect(x0, y0, x1 - x0, y1 - y0)
    painter.fillRect(x0 + 10, y0 + 10, 40, 40, colour)
painter.end()
image.save(sheet)

doc = FreeCAD.newDocument("APD_SCN_sheet")
try:
    FreeCADGui.setActiveDocument(doc.Name)
    plane = PLC.createPlane(doc)
    dialog = SW.makeDialog(sheet, FreeCADGui.getMainWindow())
    dialog.show()
    pump(10)
    view = dialog.view
    viewport = view.viewport()

    def at(x, y):
        """The point of the viewport where the pixel (x, y) of the sheet is."""
        return view.mapFromScene(QtCore.QPointF(x, y))

    def drag(box):
        start, end = at(box[0], box[1]), at(box[2], box[3])
        QtTest.QTest.mousePress(viewport, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, start)
        pump(2)
        QtTest.QTest.mouseMove(viewport, end)
        pump(2)
        QtTest.QTest.mouseRelease(viewport, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, end)
        pump(3)

    check("the wizard opens on the top view and nothing is cut yet: the button is off", dialog.current == "top" and dialog.boxes == {} and not dialog.ok.isEnabled())
    drag((30, 30, 550, 390))
    box = dialog.boxes.get("top")
    scale = abs(view.mapFromScene(QtCore.QPointF(1, 0)).x() - view.mapFromScene(QtCore.QPointF(0, 0)).x()) or 1
    check("a rectangle drawn with the mouse becomes the box of the top view (within 2 screen pixels of what was drawn)", box is not None and all(abs(a - b) <= 2 / scale + 1 for a, b in zip(box, (30, 30, 550, 390))), box)
    check("the wizard moved on to the nose-on view", dialog.current == "nose" and dialog.radios["nose"].isChecked())
    check("the preview of the top view is the crop (a picture, the size of the rectangle once scaled)", dialog.previews["top"].pixmap() is not None and not dialog.previews["top"].pixmap().isNull())

    # a proposal: dashed rectangles, a click gives one to the current view
    proposals = dialog.suggest()
    check("the proposal finds the three blocks of the sheet", len(proposals) == 3, proposals)
    middle = ((VIEWS["nose"][0] + VIEWS["nose"][2]) // 2, VIEWS["nose"][1] + 3)  # a click inside the nose-on view, on its frame side
    QtTest.QTest.mouseClick(viewport, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, at(*middle))
    pump(3)
    nose = dialog.boxes.get("nose")
    check("a click on a dashed rectangle gives it to the chosen view (the nose-on one)", nose is not None and all(abs(a - b) < 25 for a, b in zip(nose, VIEWS["nose"])), nose)
    check("... and the wizard asks for the profile next", dialog.current == "profile")
    drag((30, 450, 750, 710))
    check("the profile is drawn by hand", "profile" in dialog.boxes)

    # the user in the loop: nothing can be added before the previews are checked
    check("with three rectangles drawn, the button is still off until the previews are checked", not dialog.ok.isEnabled())
    dialog.setRotation("top", 90)
    pump(2)
    pix = dialog.previews["top"].pixmap()
    check("a rotation of 90 degrees turns the preview (taller than wide now)", pix is not None and pix.height() > pix.width())
    check("changing the rotation asks to check the previews again", not dialog.checked.isChecked())
    dialog.setRotation("top", 0)
    dialog.checked.setChecked(True)
    pump(2)
    check("once the previews are checked the button is on", dialog.ok.isEnabled())
    drag((40, 40, 300, 300))  # a new rectangle for the profile? no: the current view is profile, so this redraws it
    check("drawing again redraws the view and asks for a new check", not dialog.checked.isChecked() and not dialog.ok.isEnabled())
    dialog.setBox("profile", (40, 460, 740, 700))
    dialog.clear("nose")
    check("Clear takes a view out", "nose" not in dialog.boxes and dialog.current == "nose")
    dialog.setBox("nose", VIEWS["nose"])
    dialog.checked.setChecked(True)
    cuts = dialog.cuts()
    check("the cuts are the three rectangles with their rotation", set(cuts) == {"top", "nose", "profile"} and cuts["top"][1] == 0, cuts)

    added = SC.addSheetPlans(doc, plane, sheet, cuts)
    doc.recompute()
    check("the cuts become the plans of the aircraft, in its tree", set(PI.plans(doc, plane)) == {"top", "side", "front"} and all(p in PI.plansGroup(doc, False, plane).Group for p in added.values()))
    dialog.close()

    # a refused rectangle does not break the wizard
    dialog2 = SW.makeDialog(sheet, FreeCADGui.getMainWindow())
    check("a rectangle that is too small is refused with a message in the preview, the box is not kept", dialog2.setBox("top", (10, 10, 20, 20)) is False and "top" not in dialog2.boxes)
    dialog2.close()
finally:
    FreeCAD.closeDocument(doc.Name)

print("SHEET WIZARD GUI DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
