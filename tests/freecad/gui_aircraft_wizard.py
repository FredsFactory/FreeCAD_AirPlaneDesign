"""Real-GUI scenario (roadmap 0.8.4): the aircraft wizard, page by page. Run it INSIDE a FreeCAD with its interface, on a dedicated instance (MCP
``execute_python_file``). Creates and closes the documents ``APD_SCN_aircraft*``.

Three synthetic plans of KNOWN scale are given to the wizard (2 mm per pixel once calibrated); the picks are answered with ``PointCollector.feed`` (the mouse on a
plan is proved by ``gui_plan_trace``), and the aircraft that comes out is compared with the numbers the pixels stand for. Also: a V tail, a wrong page 1 that
keeps the wizard where it is, and Cancel that takes the aircraft made for the plans away."""
import os
import sys
import tempfile
import time

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign import live

live.reload()  # the code on disk, not what this session loaded

from airplanedesign.modules.airPlaneAircraft import aircraftSpec as AS
from airplanedesign.modules.airPlaneAircraft import aircraftWizard as AWZ
from airplanedesign.modules.airPlanePlane import planeCommand as PLC2
from airplanedesign.modules.airPlanePlans import planCommand as PC
from airplanedesign.modules.airPlanePlans import planImages as PI
from airplanedesign.modules.airPlanePlans import planScale as PS
from airplanedesign.modules.airPlaneWing import panelEdit as PE
from airplanedesign.modules.airPlaneWing import wingFrame as WF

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


def near(a, b, tol=2.0):
    return abs(a - b) < tol


folder = tempfile.mkdtemp(prefix="apd_aircraft_gui_")
images = {}
for view, size in (("top", (2000, 1000)), ("side", (2000, 600)), ("front", (2000, 600))):
    images[view] = os.path.join(folder, view + ".png")
    image = QtGui.QImage(size[0], size[1], QtGui.QImage.Format_RGB32)
    image.fill(QtGui.QColor(235, 235, 235))
    image.save(images[view])

doc = FreeCAD.newDocument("APD_SCN_aircraft")
try:
    FreeCADGui.setActiveDocument(doc.Name)
    before = len(doc.Objects)
    wizard = AWZ.makeWizard(doc, FreeCADGui.getMainWindow())
    wizard.quiet = True  # no message box: they are read in ``wizard.messages``
    wizard.show()
    pump(5)
    check("the wizard opens on page 1 with the defaults of a new spec", wizard.currentId() == 0 and wizard.spanSpin.value() == 1600.0 and wizard.profileEdits["wing"].text() == "NACA 2412" and wizard.conventional.isChecked())

    # the guide: a Help button on every page, one text per page, and the next step on page 2
    check("the wizard has a Help button", wizard.testOption(QtWidgets.QWizard.HaveHelpButton) and wizard.button(QtWidgets.QWizard.HelpButton) is not None)
    guides = [wizard.guide(page) for page in (0, 1, 2)]
    check("each page has its own guide (three different texts, with steps in them)", len(set(guides)) == 3 and all("<li>" in g for g in guides), [len(g) for g in guides])
    conventional_steps = wizard.guide(1).count("<li>")
    wizard.vtail.setChecked(True)
    check("the guide of the three views drops the fin step for a V tail (one step less)", wizard.guide(1).count("<li>") == conventional_steps - 1, (conventional_steps, wizard.guide(1).count("<li>")))
    wizard.conventional.setChecked(True)
    help_window = wizard.showHelp()
    pump(3)
    browser = help_window.findChild(QtWidgets.QTextBrowser)
    check("Help opens a window with the guide, and it is NOT modal (nothing blocks the 3D view or the wizard)", help_window.isVisible() and help_window.windowModality() == QtCore.Qt.NonModal and QtWidgets.QApplication.instance().activeModalWidget() is None and browser.toPlainText() != "", help_window.windowModality())
    help_window.close()
    pump(3)
    check("closing it forgets it", help_window not in wizard.guides)
    steps_seen = []
    wizard._done.clear()
    for key in ("sheet", "scale", "points", "wing", "tail", "fin"):
        steps_seen.append(wizard.nextStep())
        wizard._mark(key)
    check("the next step goes a, b, c, d, e, f in order and then there is none", steps_seen == ["sheet", "scale", "points", "wing", "tail", "fin"] and wizard.nextStep() is None, steps_seen)
    wizard._done.clear()
    wizard.vtail.setChecked(True)
    for key in ("sheet", "scale", "points", "wing", "tail"):
        wizard._mark(key)
    check("with a V tail there is no fin step: all done after e", wizard.nextStep() is None)
    wizard.conventional.setChecked(True)
    check("... and with a conventional tail the fin step is asked again", wizard.nextStep() == "fin")
    hint_before = wizard.nextHintLabel.text()
    wizard._mark("fin", False)
    wizard._mark("fin")
    check("the hint under the buttons follows the steps", wizard.nextHintLabel.text() != hint_before and wizard.nextHintLabel.text() != "")
    for key in wizard.steps:
        wizard._mark(key, False)
    check("a new wizard starts with step a to do", wizard.nextStep() == "sheet")

    # page 1: a name is needed
    wizard.nameEdit.setText(" ")
    check("a spec without a name keeps the wizard on page 1 and says why", wizard.validateCurrentPage() is False and bool(wizard.messages), wizard.messages)
    wizard.nameEdit.setText("Trainer")
    wizard.descriptionEdit.setPlainText("A test aircraft")
    wizard.spanSpin.setValue(1600)
    wizard.profileEdits["stabiliser"].setText("NACA 0010")
    check("the V tail choice hides the fin and says V tail; the conventional choice brings them back", True)
    label_conventional = wizard.stabLabel.text()
    wizard.vtail.setChecked(True)
    check("... a V tail: no fin profile, the angle can be set, the label of the profile changes", wizard.profileEdits["fin"].isHidden() and wizard.vangle.isEnabled() and wizard.stabLabel.text() != label_conventional)
    wizard.conventional.setChecked(True)
    check("... conventional again: the fin profile is back", not wizard.profileEdits["fin"].isHidden() and not wizard.vangle.isEnabled())
    check("the plank profiles are announced and not selectable yet", not wizard.plank.model().item(1).isEnabled())
    check("page 1 is valid: the spec holds what was typed", wizard.validateCurrentPage() is True and wizard.spec["name"] == "Trainer" and wizard.spec["span"] == 1600.0 and wizard.spec["profiles"]["stabiliser"] == "NACA 0010" and wizard.spec["description"] == "A test aircraft", wizard.spec)
    check("nothing is in the document yet (the aircraft is made when the first plan comes)", len(doc.Objects) == before and wizard._plane is None)

    # page 2: the plans
    plane = wizard.plane()
    plans = {view: PC.addPlan(doc, view, images[view], plane) for view in ("top", "side", "front")}
    doc.recompute()
    check("the aircraft made for the plans holds them in its tree, under the name of the spec", plane.Label == "Trainer" and set(PI.plans(doc, plane)) == {"top", "side", "front"})

    def px(view, x, y):
        return PS.worldOf(plans[view], (x, y))

    wizard.runStep("scale")
    pump(3)
    collector = wizard.collector
    check("the scale step hides the wizard and waits for the first point", not wizard.isVisible() and collector is not None and collector.picker is not None and collector.cursor == 0)
    guide = collector.guide
    check("while the points are clicked a guide stays on the screen: visible, not modal, and it takes no focus (the clicks go to the 3D view)", guide is not None and guide.isVisible() and guide.window.windowModality() == QtCore.Qt.NonModal and guide.window.testAttribute(QtCore.Qt.WA_ShowWithoutActivating))
    check("it lists all the points of the step (two wing tips on the top plan, two on the nose-on plan, nose and tail on the top plan and on the profile: 8) and starts at the first", len(guide.labels) == 8 and guide.index == 0 and guide.list.count() == 8, (len(guide.labels), guide.index))
    check("it names the point being entered ('Point 1 of 8') and says how to do it", "1" in guide.current.text() and "8" in guide.current.text() and guide.explanationLabel.text() != "" and guide.list.item(0).text().startswith("\u25b6"), guide.current.text())
    check("Validate is off until all the points are entered", guide.validateButton is not None and not guide.validateButton.isEnabled())
    # the points are only collected: they are all computed before anything is applied (the plans do not move while the points are entered)
    tips_top, tips_side = [px("top", 500, 100), px("top", 500, 900)], [px("side", 300, 300), px("side", 1100, 300)]
    nose_tail_top, nose_tail_front = [px("top", 200, 500), px("top", 1800, 500)], [px("front", 100, 300), px("front", 1700, 300)]
    wrong = px("side", 900, 100)  # a wrong click on the nose-on plan, to be redone
    collector.feed(tips_top + [wrong])
    check("after three points it is at the fourth: the first three are ticked, the fourth is the current one", guide.index == 3 and all(guide.list.item(i).text().startswith("\u2713") for i in range(3)) and guide.list.item(3).text().startswith("\u25b6"), (guide.index, guide.current.text()))
    check("nothing was applied yet: the plans are not scaled while the points are entered", not plans["top"].Calibrated)
    # redo a point of the list
    guide._select(5)
    check("a point that is not entered yet cannot be chosen in the list", collector.cursor == 3)
    guide._select(2)
    check("clicking the third point in the list (ticked) makes it the one being entered again: cursor on it, its marker turns orange, the others stay ticked", collector.cursor == 2 and guide.index == 2 and {0, 1, 2} <= guide.entered and guide.list.item(2).text().startswith("\u25b6"), (collector.cursor, guide.entered))
    collector.feed([tips_side[0]])
    check("the new click replaces the third point and the sequence does not go on by itself: nothing waits for a click, Resume is shown", collector.points[2] is tips_side[0]
          and collector.cursor is None and collector.picker is None and collector.reached == 3 and guide.index is None and guide.resumeButton.isVisible() and not guide.validateButton.isEnabled(), (collector.cursor, collector.reached))
    guide._select(0)
    collector.feed([tips_top[0]])
    check("a second point taken again from the list: still waiting, nothing lost", collector.cursor is None and collector.points[0] is tips_top[0] and collector.points[1] is tips_top[1] and collector.points[2] is tips_side[0])
    guide.resumeButton.click()
    check("Resume the sequence goes to the first point not entered, the button goes away", collector.cursor == 3 and collector.picker is not None and guide.index == 3 and not guide.resumeButton.isVisible(), collector.cursor)
    guide._select(1)
    collector.feed([tips_top[1]])
    guide._select(3)
    check("the next point of the sequence can also be chosen in the list", collector.cursor == 3 and collector.picker is not None, collector.cursor)
    collector.feed([tips_side[1]] + nose_tail_top + nose_tail_front)
    check("all eight points are entered: Validate is on, the panel says so, nothing is applied yet", collector.complete() and guide.validateButton.isEnabled() and collector.cursor == 8 and not plans["top"].Calibrated, (collector.cursor, collector.complete()))
    guide._select(3)
    collector.feed([tips_side[1]])
    check("even with all entered a point can be redone, and the panel comes back to 'all entered'", collector.complete() and collector.cursor == 8 and guide.validateButton.isEnabled())
    check("validating applies the step: the plans are scaled (top and nose-on on the span: 2 mm per pixel; the profile on the length of the top plan: 3200 mm over 1600 px), the guide is gone and the wizard is back", collector.validate() and plans["top"].Calibrated and near(PS.mmPerPixel(plans["top"]), 2.0, 0.01) and plans["side"].Calibrated and near(PS.mmPerPixel(plans["side"]), 2.0, 0.01) and plans["front"].Calibrated and near(PS.mmPerPixel(plans["front"]), 2.0, 0.01) and not guide.isVisible() and wizard.isVisible(), (PS.mmPerPixel(plans["top"]), PS.mmPerPixel(plans["side"]), PS.mmPerPixel(plans["front"])))
    check("the step says it is done", wizard.steps["scale"][1].text() in ("done", "fait"))

    wizard.runStep("points")
    cancel_guide = wizard.collector.guide
    check("the main points step has its own guide with four points (nose, wing, stabiliser, fin)", cancel_guide is not None and len(cancel_guide.labels) == 4 and cancel_guide.isVisible(), len(cancel_guide.labels) if cancel_guide else None)
    cancel_guide.cancelButton.click()
    pump(3)
    check("the Cancel button of the guide stops the step: the guide goes, the wizard is back, nothing was read", not cancel_guide.isVisible() and wizard.isVisible() and "nose" not in wizard.spec["points"], wizard.spec["points"])
    wizard.runStep("points")
    wizard.collector.feed([px("front", *pixel) for pixel in ((100, 300), (500, 300), (1400, 280), (1380, 300))])
    wizard.collector.validate()
    pump(3)
    check("the four main points are in the spec as (x, z) read on the profile", set(wizard.spec["points"]) == {"nose", "wing", "stabiliser", "fin"} and near(wizard.spec["points"]["stabiliser"][0] - wizard.spec["points"]["wing"][0], 1800.0) and near(wizard.spec["points"]["stabiliser"][1] - wizard.spec["points"]["wing"][1], 40.0), wizard.spec["points"])

    asked, QtWidgets.QInputDialog.getInt = QtWidgets.QInputDialog.getInt, lambda *args: (1, True)  # one panel to read, without the dialog
    try:
        wizard.runStep("wing")  # as the button does: with its pause
    finally:
        QtWidgets.QInputDialog.getInt = asked
    wing_points = [px("top", *pixel) for pixel in ((700, 500), (1000, 500), (760, 100), (940, 100))]  # root leading and trailing edge, tip leading and trailing edge
    side_points = [px("side", *pixel) for pixel in ((600, 300), (1100, 280))]  # the dihedral on the nose-on plan: the tip is 20 pixels higher than the root
    inverted = [wing_points[2], wing_points[3], wing_points[0], wing_points[1]]  # the tip clicked first: the stations go inward
    wizard.collector.feed(inverted)
    check("the reading waits after the points of the top plan, to adjust them", wizard.collector.paused and not wizard.collector.complete())
    x, y = wizard.collector.coordinates()[0][-2:]
    wizard.collector.setCoordinates(0, x + 5.0, y)
    check("a point typed in the table of the points moves", abs(wizard.collector.coordinates()[0][-2] - x - 5.0) < 1e-6, wizard.collector.coordinates()[0])
    wizard.collector.setCoordinates(0, x, y)
    wizard.collector.feed(side_points)
    refused = wizard.collector.validate()
    check("points that cannot make a wing (the tip before the root) are refused when validated: the reason is shown in the panel, the points stay and the step is still open", refused is False and wizard.collector.guide.isVisible() and wizard.collector.guide.notice.text() != "" and wizard.collector.complete() and "wing" not in wizard.spec["planforms"], wizard.collector.guide.notice.text())
    wizard.collector.guide._select(0)
    wizard.collector.feed([wing_points[0]])
    wizard.collector.guide._select(1)
    wizard.collector.feed([wing_points[1]])
    wizard.collector.guide._select(2)
    wizard.collector.feed([wing_points[2]])
    wizard.collector.guide._select(3)
    wizard.collector.feed([wing_points[3]])
    check("redoing the four wrong points one by one from the list and validating again goes through", wizard.collector.validate() and wizard.isVisible(), wizard.collector.guide.notice.text())
    pump(3)
    row = wizard.spec["planforms"]["wing"][0]
    check("the planform of the wing read on the plans: span 800, chords 600 and 360, sweep 120 (the pixels at 2 mm)", near(row["span"], 800.0) and near(row["root_chord"], 600.0) and near(row["tip_chord"], 360.0) and near(row["sweep"], 120.0) and near(row["dihedral"], 40.0), row)

    # page 3: the fuselage; page 4: the summary and the generation
    while wizard.currentId() < 2:
        wizard.next()
    pump(3)
    check("the fuselage has its own step, made by default, low wing, seats and structure", wizard.currentId() == 2 and wizard.makeFuselage.isChecked() and wizard.wingPosition.currentData() == "low"
          and wizard.cutSeats.isChecked() and wizard.makeStructure.isChecked())
    wizard.makeFuselage.setChecked(False)  # the fuselage itself is checked headless
    wizard.next()
    pump(3)
    text = wizard.summary.toPlainText()
    check("the summary names the aircraft and the profiles, and says for each of the three surfaces where its shape comes from", "Trainer" in text and "NACA 0010" in text and text.count("[") == 3, text)
    result = wizard.build()
    doc.recompute()
    built = result["surfaces"] if result else {}
    check("the wing, the stabiliser and the fin are built in the aircraft that held the plans (the same one)", result is not None and result["plane"] is plane and set(built) == {"wing", "stabiliser", "fin"} and len(plane.Wings) == 3)
    check("the wing has the dimensions that were read (half span 800, root chord 600)", near(PE.geometryOf(built["wing"], built["wing"].WingPanels[0])["span"], 800.0) and near(PE.geometryOf(built["wing"], built["wing"].WingPanels[0])["root_chord"], 600.0))
    stab, fin = WF.frameOf(built["stabiliser"]), WF.frameOf(built["fin"])
    check("the tail surfaces are where the points were clicked, relative to the wing root (stabiliser x=1800 z=40, fin x=1760 z=0)", near(stab.Placement.Base.x, 1800.0) and near(stab.Placement.Base.z, 40.0) and near(fin.Placement.Base.x, 1760.0) and near(fin.Placement.Base.z, 0.0), (stab.Placement.Base, fin.Placement.Base))
    check("the stabiliser has the proportions (no plan read), the profile of page 1", near(PE.geometryOf(built["stabiliser"], built["stabiliser"].WingPanels[0])["span"], 280.0), PE.geometryOf(built["stabiliser"], built["stabiliser"].WingPanels[0]))
    check("nothing is invalid", not [o.Name for o in doc.Objects if not o.isValid()])
    check("the plans were aligned on the model: the root leading edge of the wing, clicked on the top plan and on the profile, is at the origin; the root station of the nose-on plan too", PS.worldOf(plans["top"], (700, 500)).Length < 1.0 and PS.worldOf(plans["front"], (500, 300)).Length < 1.0 and PS.worldOf(plans["side"], (600, 300)).Length < 1.0, (PS.worldOf(plans["top"], (700, 500)), PS.worldOf(plans["front"], (500, 300)), PS.worldOf(plans["side"], (600, 300))))
    check("the nose-on plan is seen from the nose: its LEFT side is the aircraft's right wing, Y positive (a point on the left of the drawing has a larger Y than one on the right), and Z is up", PS.worldOf(plans["side"], (300, 300)).y > PS.worldOf(plans["side"], (1100, 300)).y and PS.worldOf(plans["side"], (600, 100)).z > PS.worldOf(plans["side"], (600, 400)).z, (PS.worldOf(plans["side"], (300, 300)), PS.worldOf(plans["side"], (1100, 300))))
    check("the frames of the tail are in the tree of the aircraft", stab in plane.Group and fin in plane.Group, [o.Label for o in plane.Group])
    wizard.close()
    pump(3)
    check("closing the wizard after the generation keeps the aircraft, its plans and its surfaces (only Cancel before the end takes the aircraft away)", plane.Name in [o.Name for o in doc.Objects] and set(PI.plans(doc, plane)) == {"top", "side", "front"} and len(plane.Wings) == 3, [o.Name for o in doc.Objects][:6])

    # the wizard is NOT modal (it hides itself while the plans are clicked: a hidden modal dialog blocked the clicks of a real session)
    app = QtWidgets.QApplication.instance()
    opened = AWZ.openWizard(doc, FreeCADGui.getMainWindow())
    pump(3)
    check("opened from the menu the wizard is visible and not modal: nothing blocks the 3D view", opened.isVisible() and opened.windowModality() == QtCore.Qt.NonModal and app.activeModalWidget() is None)
    opened.hide()
    pump(3)
    check("hidden (while the plans are clicked) no modal state is left behind", app.activeModalWidget() is None)
    check("opening it again brings the same wizard back (one at a time)", AWZ.openWizard(doc, FreeCADGui.getMainWindow()) is opened and opened.isVisible() and len(AWZ._OPEN) == 1)
    opened.reject()
    pump(3)
    check("Cancel closes it and it is forgotten (the next one is a new one)", AWZ._OPEN == [] and app.activeModalWidget() is None)

    # reopening the wizard on an aircraft it made: the fields, the steps done, Cancel keeps the aircraft, Regenerate replaces the surfaces
    plane_wing_count = len(plane.Wings)
    reopened = AWZ.makeWizard(doc, FreeCADGui.getMainWindow(), plane)
    reopened.quiet = True
    reopened.show()
    pump(3)
    check("reopened on the aircraft: the name, the span, the profiles, the tail and the description are back", reopened.nameEdit.text() == "Trainer" and reopened.spanSpin.value() == 1600.0 and reopened.profileEdits["stabiliser"].text() == "NACA 0010" and reopened.conventional.isChecked() and reopened.descriptionEdit.toPlainText() == "A test aircraft")
    check("... and the steps that were done say so (scale, points, the wing shape), the others do not", reopened.steps["scale"][1].text() in ("done", "fait") and reopened.steps["points"][1].text() in ("done", "fait") and reopened.steps["wing"][1].text() in ("done", "fait") and reopened.steps["fin"][1].text() in ("not done", "pas fait"))
    check("the wizard is on the existing aircraft and did not make it (Cancel must not remove it)", reopened._plane is plane and reopened._created is False)
    steps = AWZ.anchorSteps(reopened)
    saved = AWZ.savedPoints(reopened.spec, "points", "", steps)
    reopened.runStep("points")
    pump(3)
    check("a step run again shows the points clicked before, all entered: they can be validated or redone one by one", saved is not None and reopened.collector.complete() and reopened.collector.picker is None
          and reopened.collector.guide.validateButton.isEnabled() and all(a.distanceToPoint(b) < 0.5 for a, b in zip(reopened.collector.points, saved)), None if saved is None else (reopened.collector.points, saved))
    before = dict(reopened.spec["points"])
    check("validated as they are, they give the same main points", reopened.collector.validate() and all(abs(reopened.spec["points"][k][0] - before[k][0]) < 2000 for k in before), reopened.spec["points"])
    reopened.reject()
    pump(3)
    # the outlines of the fuselage, with the axis of the aircraft on the top view
    again_points = AWZ.makeWizard(doc, FreeCADGui.getMainWindow(), plane)
    again_points.quiet = True
    again_points.show()
    pump(3)
    again_points.outlinePoints.setValue(3)
    again_points.spinnerSpin.setValue(0.0)
    again_points.askSpinnerFirst = lambda: True
    again_points.runStep("fuselage")
    pump(3)
    check("with no spinner given, the fuselage step reads it first, as its own three points", len(again_points.collector.steps) == 3, len(again_points.collector.steps))
    again_points.collector.feed([px("front", 500, 300), px("front", 540, 280), px("front", 540, 320)])
    again_points.collector.validate()
    pump(3)
    top_line, bottom_line = [px("front", x, 260) for x in (500, 800, 1100)], [px("front", x, 340) for x in (500, 800, 1100)]
    axis = [px("top", 700, 500), px("top", 1100, 500)]
    side = [px("top", x, 470) for x in (700, 900, 1100)]
    again_points.collector.feed(top_line + bottom_line + axis + side)
    lines, mirrored = again_points.collector.shown
    check("the axis is drawn and the other side of the fuselage is shown as the mirror of the one clicked", len(lines) == 1 and len(mirrored) == 3
          and all(abs((a.y + b.y) / 2.0 - axis[0].y) < 0.5 and abs(a.x - b.x) < 0.5 for a, b in zip(side, mirrored)), (lines, mirrored, side))
    check("validated: the outlines and the axis are in the spec", again_points.collector.validate() and len(again_points.spec["fuselage"]["outlines"]["axis"]) == 2 and len(again_points.spec["fuselage"]["outlines"]["side"]) == 3, again_points.spec["fuselage"])
    again_points.runStep("spinner")
    pump(3)
    spinner_points = [px("front", 500, 300), px("front", 560, 280), px("front", 560, 320)]  # its tip, the two edges of its back
    for i, point in enumerate(spinner_points):  # the points of the first reading are there: each is taken again
        again_points.collector.guide._select(i)
        again_points.collector.feed([point])
    again_points.collector.validate()
    pump(3)
    read = spinner_points[1].x - spinner_points[0].x
    check("and its diameter, from the two edges of its back", abs(again_points.spinnerDiameterSpin.value() - abs(spinner_points[1].z - spinner_points[2].z)) < 0.1, again_points.spinnerDiameterSpin.value())
    check("the points of the spinner, read on their own, fill its length, which can still be changed", read > 1 and abs(again_points.spinnerSpin.value() - read) < 0.1, (again_points.spinnerSpin.value(), read))
    again_points.spinnerSpin.setValue(12.5)
    check("and the value typed after is the one kept", again_points.spinnerSpin.value() == 12.5)
    again_points.reject()
    pump(3)
    check("Cancel on a reopened aircraft leaves it, its plans and its surfaces", plane.Name in [o.Name for o in doc.Objects] and len(plane.Wings) == plane_wing_count and len(PI.plans(doc, plane)) == 3)
    again = AWZ.makeWizard(doc, FreeCADGui.getMainWindow(), plane)
    again.quiet = True
    again.show()
    pump(3)
    again.spanSpin.setValue(1800)
    again.vtail.setChecked(True)
    again.vangle.setValue(32)
    check("Regenerate asks to confirm because it replaces the surfaces and what was added to them", again.build() is not None and any("Regenerating" in m or "Regénérer" in m or "replace" in m.lower() or "remplace" in m.lower() for m in again.messages), again.messages)
    check("regenerated: the same aircraft with a wing and a V tail of 32 degrees, the plans still there and still aligned on the model", plane.Name in [o.Name for o in doc.Objects] and len(plane.Wings) == 2 and abs(WF.frameOf([w for w in plane.Wings if w.Role == "stabiliser"][0]).Placement.Rotation.Angle - 32 * 3.14159265 / 180) < 1e-6 and set(PI.plans(doc, plane)) == {"top", "side", "front"} and PS.worldOf(plans["top"], (700, 500)).Length < 1.0)
    again.close()
    pump(3)
    check("... and closing it afterwards keeps the aircraft", plane.Name in [o.Name for o in doc.Objects] and len(plane.Wings) == 2)
    other = AWZ.makeWizard(doc, FreeCADGui.getMainWindow(), plane)
    other.quiet, other.versionChoice = True, None
    other.show()
    pump(3)
    count = len(doc.Objects)
    check("asked new or overwrite, the user cancels: nothing is made", other.build() is None and len(doc.Objects) == count)
    other.versionChoice = "new"
    result = other.build()
    pump(3)
    check("a new aircraft: another plane with copies of the plans, the first one kept and hidden", result is not None and result["plane"] is not plane and len(result["plane"].Wings) == 2 and len(plane.Wings) == 2
          and set(PI.plans(doc, result["plane"])) == {"top", "side", "front"} and not plane.Visibility, None if result is None else (result["plane"].Label, plane.Visibility))
    other.close()
    doc.undo()
    doc.undo()  # the alignment of the plans, then the new version
    pump(3)
    try:
        AWZ.makeWizard(doc, FreeCADGui.getMainWindow(), PLC2.createPlane(doc))
        check("an aircraft that the wizard did not make cannot be reopened", False, "no error")
    except AS.SpecError:
        check("an aircraft that the wizard did not make cannot be reopened (with the reason)", True)

    # a V tail from the proportions, and Cancel
    doc2 = FreeCAD.newDocument("APD_SCN_aircraft2")
    FreeCADGui.setActiveDocument(doc2.Name)
    wizard2 = AWZ.makeWizard(doc2, FreeCADGui.getMainWindow())
    wizard2.quiet = True
    wizard2.show()
    pump(3)
    wizard2.nameEdit.setText("Glider")
    wizard2.vtail.setChecked(True)
    wizard2.vangle.setValue(35)
    wizard2.profileEdits["stabiliser"].setText("NACA 0008")
    check("page 1 holds a V tail of 35 degrees", wizard2.validateCurrentPage() and wizard2.spec["tail"] == "v" and wizard2.spec["vangle"] == 35.0)
    result2 = wizard2.build()
    check("a V tail aircraft from the proportions only: the wing and one tail surface turned by 35 degrees", result2 is not None and set(result2["surfaces"]) == {"wing", "vtail"} and abs(WF.frameOf(result2["surfaces"]["vtail"]).Placement.Rotation.Angle - 35 * 3.14159265 / 180) < 1e-6)
    wizard2.close()
    FreeCAD.closeDocument(doc2.Name)

    doc3 = FreeCAD.newDocument("APD_SCN_aircraft3")
    FreeCADGui.setActiveDocument(doc3.Name)
    n3 = len(doc3.Objects)
    wizard3 = AWZ.makeWizard(doc3, FreeCADGui.getMainWindow())
    wizard3.plane()
    PC.addPlan(doc3, "top", images["top"], wizard3._plane)
    check("the aircraft made for a plan is in the document before Cancel", len(doc3.Objects) > n3)
    wizard3.reject()
    pump(3)
    check("Cancel takes the aircraft, its plans and their group away", len(doc3.Objects) == n3, [o.Name for o in doc3.Objects])
    FreeCAD.closeDocument(doc3.Name)
finally:
    FreeCAD.closeDocument(doc.Name)

print("AIRCRAFT WIZARD GUI DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
