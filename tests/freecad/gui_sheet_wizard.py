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


def check(name, ok, detail: object = ""):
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

    # the guide of the dialog: a Help button, a window that does not block it
    check("the dialog has a Help button", dialog.helpButton is not None and dialog.buttons.button(QtWidgets.QDialogButtonBox.Help) is not None)
    help_window = dialog.showHelp()
    pump(3)
    check("Help opens the guide in a window that is not modal", help_window.isVisible() and help_window.windowModality() == QtCore.Qt.NonModal and help_window.findChild(QtWidgets.QTextBrowser).toPlainText() != "")
    help_window.close()
    pump(2)

    # choosing a proposal in the list of a view, without any click on the sheet; numbers on the sheet; hover
    chooser = SW.makeDialog(sheet, FreeCADGui.getMainWindow())
    chooser.show()
    pump(5)
    check("before the proposal the lists of the views are empty and off", all(not c.isEnabled() for c in chooser.proposalCombos.values()))
    props = chooser.suggest()
    pump(3)
    check("after the proposal each view has a list: none + one entry per rectangle, with its size", all(c.isEnabled() and c.count() == 1 + len(props) for c in chooser.proposalCombos.values()))
    check("the rectangles are numbered on the sheet (one number per dashed rectangle)", all(item.childItems() and item.childItems()[0].text() == str(i + 1) for i, (_b, item) in enumerate(chooser.view.proposals)))
    biggest = max(range(len(props)), key=lambda i: (props[i][2] - props[i][0]) * (props[i][3] - props[i][1]))
    smallest = min(range(len(props)), key=lambda i: (props[i][2] - props[i][0]) * (props[i][3] - props[i][1]))
    chooser.proposalCombos["profile"].setCurrentIndex(smallest + 1)
    chooser.useProposal("profile", smallest + 1)
    check("choosing rectangle N in the list of the profile gives it to the profile (no click on the sheet)", chooser.boxes.get("profile") == tuple(props[smallest]) and chooser.radios["profile"].isChecked(), chooser.boxes)
    chooser.useProposal("top", biggest + 1)
    check("... and to the top view, whatever the order of the proposals", chooser.boxes.get("top") == tuple(props[biggest]), chooser.boxes)
    check("the list of each view shows the rectangle it has", chooser.proposalCombos["top"].currentIndex() == biggest + 1 and chooser.proposalCombos["profile"].currentIndex() == smallest + 1)
    chooser.setBox("top", (props[biggest][0] + 30, props[biggest][1], props[biggest][2], props[biggest][3]))
    check("a rectangle changed by hand is no longer a proposal: its list goes back to none", chooser.proposalCombos["top"].currentIndex() == 0)
    chooser.useProposal("top", 0)
    check("choosing none in the list clears the view", "top" not in chooser.boxes)
    view = chooser.view
    viewport = view.viewport()
    centre = QtCore.QPointF((props[smallest][0] + props[smallest][2]) / 2.0, (props[smallest][1] + props[smallest][3]) / 2.0)
    hover = QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(at(centre.x(), centre.y())), QtCore.Qt.NoButton, QtCore.Qt.NoButton, QtCore.Qt.NoModifier)
    QtWidgets.QApplication.sendEvent(viewport, hover)  # a mouse move with no button: what the user does before a click
    pump(3)
    check("the proposal under the mouse is highlighted and the cursor says it can be taken", view.hovered is not None and viewport.cursor().shape() == QtCore.Qt.PointingHandCursor, (view.hovered, viewport.cursor().shape()))
    QtWidgets.QApplication.sendEvent(viewport, QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(-5, -5), QtCore.Qt.NoButton, QtCore.Qt.NoButton, QtCore.Qt.NoModifier))
    pump(2)
    check("off every proposal the highlight goes away", view.hovered is None)
    chooser.close()
    view, viewport = dialog.view, dialog.view.viewport()  # back to the first dialog for what follows

    # the user in the loop: nothing can be added before the previews are checked
    check("with three rectangles drawn, the button is still off until the previews are checked", not dialog.ok.isEnabled())
    dialog.setRotation("top", 90)
    pump(2)
    pix = dialog.previews["top"].pixmap()
    check("a rotation of 90 degrees turns the preview (taller than wide now)", pix is not None and pix.height() > pix.width())
    check("changing the rotation asks to check the previews again", not dialog.checked.isChecked())
    dialog.setRotation("top", 0)
    # the mirror: two check boxes per view, the preview follows, the cut carries it
    check("each view has a left-right and a top-bottom mirror check box, off at the start", all(not dialog.mirrors[(v, c)].isChecked() for v in ("top", "nose", "profile") for c in "hv") and dialog.mirror("top") == "")
    flat = dialog.previews["top"].pixmap().toImage()
    dialog.checked.setChecked(True)
    dialog.mirrors[("top", "h")].setChecked(True)
    pump(2)
    mirrored_preview = dialog.previews["top"].pixmap().toImage()
    check("ticking Mirror left-right changes the preview and asks to check the previews again", dialog.mirror("top") == "h" and mirrored_preview != flat and not dialog.checked.isChecked())
    dialog.setMirror("top", "hv")
    check("both mirrors give 'hv', and the cut carries (rectangle, rotation, mirror)", dialog.mirror("top") == "hv" and dialog.cuts()["top"] == (dialog.boxes["top"], 0.0, "hv"), dialog.cuts()["top"])
    dialog.setMirror("top", "")
    check("clearing the mirror brings the plain preview back", dialog.mirror("top") == "" and dialog.previews["top"].pixmap().toImage() == flat)
    dialog.checked.setChecked(True)
    pump(2)
    check("once the previews are checked the button is on", dialog.ok.isEnabled())
    drag((560, 300, 600, 340))  # on the empty sheet: the current view is the profile, so this redraws its rectangle (small but allowed)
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

    # resizing with the mouse: an edge, a corner, the inside, the click that chooses a view, and the rules behind them
    resize = SW.makeDialog(sheet, FreeCADGui.getMainWindow())
    resize.show()
    pump(5)
    resize.setBox("top", (30, 30, 550, 390))
    resize.setBox("nose", (600, 40, 940, 260))
    view = resize.view
    viewport = view.viewport()
    check("the mouse takes the right edge of a rectangle, a corner, its inside, and nothing on the empty sheet", view.hit(QtCore.QPointF(550, 200)) == ("top", "r") and view.hit(QtCore.QPointF(550, 390)) == ("top", "br") and view.hit(QtCore.QPointF(30, 30)) == ("top", "tl") and view.hit(QtCore.QPointF(300, 200)) == ("top", "move") and view.hit(QtCore.QPointF(570, 600)) is None, [view.hit(QtCore.QPointF(*p)) for p in ((550, 200), (550, 390), (30, 30), (300, 200), (570, 600))])
    check("an edge wins over an inside, and the nearest one wins when two rectangles meet", view.hit(QtCore.QPointF(940, 150)) == ("nose", "r"))
    check("the rule of the drag: the box is kept inside the sheet and at least %d pixels (left edge pushed too far, a move pushed out)" % SW.MIN_BOX, SW.reshaped_for_test([100, 100, 200, 200], "l", 500, 0, (1000, 800)) == [180, 100, 200, 200] and SW.reshaped_for_test([100, 100, 200, 200], "move", 5000, -5000, (1000, 800)) == [900, 0, 1000, 100])

    def sheet_drag(start, end):
        QtTest.QTest.mousePress(viewport, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, at(*start))
        pump(2)
        QtTest.QTest.mouseMove(viewport, at(*end))
        pump(2)
        QtTest.QTest.mouseRelease(viewport, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, at(*end))
        pump(3)

    resize.checked.setChecked(True)
    sheet_drag((550, 200), (500, 200))
    top = resize.boxes["top"]
    check("dragging the right edge of the top rectangle 50 pixels in resizes it (right edge at 500, the others as they were) and asks to check again", abs(top[2] - 500) <= 3 and top[:2] == (30, 30) and abs(top[3] - 390) <= 1 and not resize.checked.isChecked(), top)
    sheet_drag((30, 30), (50, 60))
    top = resize.boxes["top"]
    check("dragging the top-left corner moves both edges (left 50, top 60)", abs(top[0] - 50) <= 3 and abs(top[1] - 60) <= 3 and abs(top[2] - 500) <= 3, top)
    size_before = (top[2] - top[0], top[3] - top[1])
    sheet_drag((250, 250), (270, 235))
    top = resize.boxes["top"]
    check("dragging the inside moves the rectangle (20 right, 15 up) without changing its size", abs((top[2] - top[0]) - size_before[0]) <= 1 and abs((top[3] - top[1]) - size_before[1]) <= 1 and abs(top[0] - 70) <= 3 and abs(top[1] - 45) <= 3, top)
    check("the preview follows the new rectangle and the item on the sheet too", resize.previews["top"].pixmap() is not None and [round(v) for v in resize.view.coords["top"]] == list(top), (resize.view.coords["top"], top))
    resize.radios["nose"].setChecked(True)
    QtTest.QTest.mouseClick(viewport, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, at(300, 200))
    pump(3)
    check("a click inside the top rectangle (no proposal there) chooses the top view", resize.current == "top" and resize.radios["top"].isChecked())
    sheet_drag((560, 400), (580, 410))  # a drag of the empty sheet gives a rectangle that is too small: refused, nothing moved
    check("a rectangle drawn too small is refused and leaves the others alone", resize.boxes["top"] == top, resize.boxes)
    sheet_drag((940, 150), (2000, 150))  # the right edge of the nose rectangle dragged far outside the sheet: kept inside
    check("an edge dragged beyond the sheet stops at the sheet (1000 pixels wide)", resize.boxes["nose"][2] <= 1000, resize.boxes["nose"])
    resize.close()

    # a free rotation, the quarter-turn buttons, and reopening the wizard on the cuts that were kept
    reopened = SW.makeDialog(sheet, FreeCADGui.getMainWindow(), initial={"top": (VIEWS["top"], 3.5), "profile": (VIEWS["profile"], 270)})
    reopened.show()
    pump(5)
    mirror_reopened = SW.makeDialog(sheet, FreeCADGui.getMainWindow(), initial={"top": (VIEWS["top"], 0, "h"), "profile": (VIEWS["profile"], 90, "v")})
    check("reopened with a mirror: the check boxes are ticked as they were kept (top: left-right, profile: top-bottom)", mirror_reopened.mirror("top") == "h" and mirror_reopened.mirror("profile") == "v" and mirror_reopened.mirror("nose") == "", (mirror_reopened.mirror("top"), mirror_reopened.mirror("profile")))
    mirror_reopened.close()
    check("reopened on the kept cuts: the boxes and the angles are back, the previews are to be checked again", reopened.boxes.get("top") == VIEWS["top"] and abs(reopened.rotation("top") - 3.5) < 1e-6 and abs(reopened.rotation("profile") - (-90)) < 1e-6 and not reopened.checked.isChecked() and not reopened.ok.isEnabled(), (reopened.boxes, reopened.rotation("top")))
    check("a free angle of 3.5 degrees makes a preview (the crooked picture)", reopened.previews["top"].pixmap() is not None and not reopened.previews["top"].pixmap().isNull())
    reopened.checked.setChecked(True)
    cuts_back = reopened.cuts()
    check("the cuts hold the free angle as typed (3.5) and the quarter turn (-90, which is 270)", abs(cuts_back["top"][1] - 3.5) < 1e-6 and abs(cuts_back["profile"][1] - (-90)) < 1e-6, cuts_back)
    buttons = [b for b in reopened.findChildren(QtWidgets.QPushButton) if b.text() == "+90°"]
    before = reopened.rotation("top")
    buttons[0].click()
    pump(2)
    check("the +90 button turns the view a quarter more (and keeps the angle between -180 and 180)", abs(reopened.rotation("top") - (before + 90)) < 1e-6 and not reopened.checked.isChecked(), reopened.rotation("top"))
    added_free = SC.addSheetPlans(doc2 := FreeCAD.newDocument("APD_SCN_sheet2"), PLC.createPlane(doc2), sheet, cuts_back)
    check("the free angle becomes the plan (a turned picture, a little bigger than the crop)", added_free["top"].PixelWidth > 500, (added_free["top"].PixelWidth, added_free["top"].PixelHeight))
    FreeCAD.closeDocument(doc2.Name)
    reopened.close()

    # a refused rectangle does not break the wizard
    dialog2 = SW.makeDialog(sheet, FreeCADGui.getMainWindow())
    check("a rectangle that is too small is refused with a message in the preview, the box is not kept", dialog2.setBox("top", (10, 10, 20, 20)) is False and "top" not in dialog2.boxes)
    dialog2.close()
finally:
    FreeCAD.closeDocument(doc.Name)

print("SHEET WIZARD GUI DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
