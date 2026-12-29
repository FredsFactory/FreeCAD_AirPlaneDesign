"""The lightening in the Structure panel (roadmap 8.4b.4), in ``freecadcmd`` with an offscreen Qt: the *Lightening* button adds a ``WingLightening`` as ONE undo step, the list
describes it, its fields are shown (shape, number, chord range, margin), a change of the margin is one undo step and updates the line that says how much material is left, the
preview draws its holes, a rib that is too thin is counted as left out, and *Remove* gives the material back.

    freecadcmd tests/freecad/headless_lightening_panel.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtCore, QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
import locale

locale.setlocale(locale.LC_NUMERIC, "C")

import airplanedesign.modules.airPlaneStructure.ribLightening as RL
import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneStructure.structureEditor as SE
import airplanedesign.modules.airPlaneWing.wizardBuild as WB

failures = []

# these checks are about the geometry of FLAT ribs: the default thickness of 3 mm of a new panel (0.8.4b) is not what they measure
import airplanedesign.modules.airPlaneWing.wizardBuild as _WB_flat
import airplanedesign.modules.airPlaneWing.wpanelObject as _PO_flat

_WB_flat.DEFAULT_RIB_THICKNESS = _PO_flat.DEFAULT_RIB_THICKNESS = 0.0


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def settle():
    for _ in range(4):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        app.processEvents()


def ribs_of(wing):
    return list(dict.fromkeys(r for p in wing.WingPanels for r in p.Ribs))


doc = FreeCAD.newDocument("APD_LIGHT_PANEL")
doc.UndoMode = 1
FreeCAD.setActiveDocument(doc.Name)
wing = WB.buildWing(doc, [{"span": 600, "root_chord": 250, "tip_chord": 200, "ribs": 4}], profile="NACA 2412")
doc.recompute()
ST.addSpar(wing, kind="strip", start_chord=30.0, end_chord=30.0, width=3.0, height=20.0)
doc.recompute()
ribs = ribs_of(wing)
plain = sum(r.Shape.Area for r in ribs)

panel = SE.StructurePanel(wing)
panel.show()
settle()
check("there is a Lightening button, with a short text and a longer tooltip", "lightening" in panel.buttons and len(panel.buttons["lightening"].text()) <= 16 and len(panel.buttons["lightening"].toolTip()) > 20)
check("a plain wing shows no remaining-material line", panel.remaining.isHidden())

n0 = doc.UndoCount
panel.add("lightening")
settle()
elements = [e for e in ST.elements(wing) if type(e.Proxy).__name__ == "WingLightening"]
check("the button adds a lightening as ONE undo step", len(elements) == 1 and doc.UndoCount - n0 == 1, (len(elements), doc.UndoCount - n0))
light = elements[0]
lighter = sum(r.Shape.Area for r in ribs)
check("the ribs are lighter at once", lighter < plain - 1e-6, (plain, lighter))
texts = [panel.list.item(i).text() for i in range(panel.list.count())]
check("the list describes it (holes, shape, chord range, material around)", any("holes between" in t and "material around" in t for t in texts), texts)
check("... and does not break on it (the other elements are still described)", len(texts) == 2, texts)

row = next(i for i in range(panel.list.count()) if panel.list.item(i).data(QtCore.Qt.UserRole) == light.Name)
panel.list.setCurrentRow(row)
settle()
check("selecting it shows its fields", {"ChordFrom", "ChordTo", "Count", "HoleShape", "HeightFraction", "CornerRadius", "MinMaterial"} <= set(panel.form.widgets), list(panel.form.widgets))
check("the shape field is a choice of the five shapes (the profile too)", panel.form.widgets["HoleShape"].count() == 5 and panel.form.widgets["HoleShape"].findData("profile") >= 0)
check("the remaining-material line is shown, with a percentage and the number of holes", not panel.remaining.isHidden() and "%" in panel.remaining.text() and "holes" in panel.remaining.text(), panel.remaining.text())
first = RL.remainingFraction(light)
check("the line agrees with the report", abs(first - (1.0 - sum(r["removed"] for r in RL.report(light)) / sum(r["area"] for r in RL.report(light)))) < 1e-9 and ("%.0f %%" % (100 * first)) in panel.remaining.text(), (first, panel.remaining.text()))

# a bigger margin through the field: one undo step, more material left, the line follows
n1 = doc.UndoCount
panel.form.commit("MinMaterial", 9.0)
settle()
check("changing the margin is ONE undo step", doc.UndoCount - n1 == 1, doc.UndoCount - n1)
second = RL.remainingFraction(light)
check("a bigger margin leaves more material, and the line says it", second > first and ("%.0f %%" % (100 * second)) in panel.remaining.text(), (first, second, panel.remaining.text()))
check("the list description shows the new margin", "9.0 mm of material around" in panel.list.item(row).text(), panel.list.item(row).text())
doc.undo()
doc.recompute()
settle()
panel.refresh()
check("Undo gives the margin back and the line follows", abs(float(light.MinMaterial) - 3.0) < 1e-9 and abs(RL.remainingFraction(light) - first) < 1e-9)

# holes that cannot be made: said in the line
panel.form.commit("MinMaterial", 12.0)
panel.form.commit("Count", 6)
settle()
check("holes reduced or left out to keep the material are counted in the line", "left out" in panel.remaining.text() or "reduced" in panel.remaining.text(), panel.remaining.text())
panel.form.commit("Count", 3)
panel.form.commit("MinMaterial", 3.0)
panel.form.commit("HoleShape", "circle")
settle()
check("another shape through the field lightens too, nothing invalid", RL.remainingFraction(light) < 1.0 and not [o.Name for o in doc.Objects if "Invalid" in o.State])

# the element selected in the list is drawn in another colour in the preview
import airplanedesign.modules.airPlaneStructure.structureEditor as SEd

spar_row = next(i for i in range(panel.list.count()) if type(doc.getObject(panel.list.item(i).data(QtCore.Qt.UserRole)).Proxy).__name__ == "WingSpar")
light_row = next(i for i in range(panel.list.count()) if panel.list.item(i).data(QtCore.Qt.UserRole) == light.Name)


def colours():
    out = {}
    for item in panel.scene.items():
        name = item.data(0) if hasattr(item, "data") else None
        if name and hasattr(item, "pen"):
            out.setdefault(name, set()).add(item.pen().color().name())
    return out


panel.list.setCurrentRow(light_row)
settle()
c1 = colours()
spar_name = panel.list.item(spar_row).data(QtCore.Qt.UserRole)
check("the selected lightening is drawn in the highlight colour, the spar in the normal one", c1.get(light.Name) == {SEd.HIGHLIGHT} and c1.get(spar_name) == {"#c0392b"}, c1)
panel.list.setCurrentRow(spar_row)
settle()
c2 = colours()
check("selecting the spar swaps them", c2.get(spar_name) == {SEd.HIGHLIGHT} and c2.get(light.Name) == {"#c0392b"}, c2)
filled = [i for i in panel.scene.items() if hasattr(i, "brush") and i.data(0) == spar_name and i.brush().style() != 0]
check("the selected one is filled too, so that it reads at a glance", bool(filled))
panel.list.setCurrentRow(light_row)
settle()
check("the colour changes with a click in the list, one change per selection", colours().get(light.Name) == {SEd.HIGHLIGHT})
check("a lightening added by the button starts at 0 % of the chord", abs(float(light.ChordFrom)) < 1e-9, light.ChordFrom)

# the preview draws the holes
before = len(panel.scene.items())
panel._draw()
check("the preview draws the holes in the section of the root rib", len(panel.scene.items()) >= before and any(item.pen().color().name() == "#c0392b" for item in panel.scene.items() if hasattr(item, "pen")))

# remove
panel.list.setCurrentRow(row)
panel.removeSelected()
settle()
check("Remove gives the material back and drops the line", abs(sum(r.Shape.Area for r in ribs) - plain) < 1e-3 and panel.remaining.isHidden() and not [e for e in ST.elements(wing) if type(e.Proxy).__name__ == "WingLightening"])

# an element made while another panel is selected must show up (the bug of the key that was not in the list)
doc2 = FreeCAD.newDocument("APD_KEY_PANEL")
wing2 = WB.buildWing(doc2, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2, "rib_thickness": 3}, {"span": 300, "tip_chord": 150, "ribs": 1, "rib_thickness": 3}], profile="NACA 2412")
doc2.recompute()
panel2 = SE.StructurePanel(wing2)
panel2.show()
panel2.setPanel(list(wing2.WingPanels)[1])  # the outer panel: a key made at the root is not on it
settle()
check("the filter Only the selected panel is on", panel2.onlyPanel.isChecked() and panel2.list.count() == 0)
panel2.add("key")
settle()
keys = [e for e in ST.elements(wing2) if type(e.Proxy).__name__ == "WingKey"]
texts2 = [panel2.list.item(i).text() for i in range(panel2.list.count())]
check("a key made while another panel is selected is in the list", len(keys) == 1 and len(texts2) == 1 and texts2[0].startswith(keys[0].Label), texts2)
check("... the filter was lifted for it, and the key is selected with its fields shown", not panel2.onlyPanel.isChecked() and panel2.selected() is keys[0] and bool(panel2.form.widgets))
panel2.onlyPanel.setChecked(True)
settle()
check("the key is on the first panel only: ticking the filter again hides it for the outer panel", panel2.list.count() == 0)
panel2.setPanel(list(wing2.WingPanels)[0])
settle()
check("... and shows it for the first panel (a key has a length, no end)", panel2.list.count() == 1 and panel2.onlyPanel.isChecked())
panel2.add("strip")
settle()
check("an element on the selected panel keeps the filter on", panel2.onlyPanel.isChecked() and panel2.list.count() == 2 and panel2.selected() is not None and type(panel2.selected().Proxy).__name__ == "WingSpar")

# the holes of a comb: the fields, and the line of remaining material
import airplanedesign.modules.airPlaneStructure.combLightening as CLm

panel2.setPanel(None)
panel2.add("comb")
settle()
combs = [e for e in ST.elements(wing2) if type(e.Proxy).__name__ == "WingComb"]
check("a comb is added and selected, its lightening fields are shown", len(combs) == 1 and panel2.selected() is combs[0] and {"HoleShape", "HolesPerBay", "HoleHeightFraction", "HoleCornerRadius", "MinMaterial"} <= set(panel2.form.widgets), list(panel2.form.widgets))
check("a comb has no hole and no line about material until a shape is chosen", panel2.remaining.isHidden() and panel2.form.widgets["HoleShape"].currentData() == "none" and panel2.form.widgets["HoleShape"].count() == 6)
n0 = doc2.UndoCount
panel2.form.commit("HoleShape", "profile")
settle()
check("choosing a shape is ONE undo step and shows how much of the web is left", doc2.UndoCount - n0 == 1 and not panel2.remaining.isHidden() and "web of the comb" in panel2.remaining.text() and "%" in panel2.remaining.text(), (doc2.UndoCount - n0, panel2.remaining.text()))
fraction_comb = CLm.remainingFraction(combs[0])
check("the line agrees with the report", fraction_comb is not None and 0 < fraction_comb < 1 and ("%.0f %%" % (100 * fraction_comb)) in panel2.remaining.text(), (fraction_comb, panel2.remaining.text()))
panel2.form.commit("MinMaterial", 10.0)
settle()
check("a bigger margin: more material left, the line follows", CLm.remainingFraction(combs[0]) > fraction_comb and ("%.0f %%" % (100 * CLm.remainingFraction(combs[0]))) in panel2.remaining.text())
panel2.form.commit("HoleShape", "none")
settle()
check("back to no hole: the line goes", panel2.remaining.isHidden())
FreeCAD.closeDocument(doc2.Name)

# ---- the help of the selected element, one guide for each type (roadmap 8.6.11)
from airplanedesign.modules.airPlaneStructure import cutout, structureHelp

wing3 = doc.getObject(wing.Name)
panel3 = SE.StructurePanel(wing3)
guides = {}
spar3 = ST.addSpar(wing3, "strip", start_chord=60.0, end_chord=60.0)
others = (spar3, ST.addKey(wing3), ST.addCombBesideSpar(wing3, spar3, "front"), ST.addLightening(wing3),
          cutout.makeCutout(doc, ST.spar.ribsOfWing(wing3)[:2]))
for element in others:
    guides[type(element.Proxy).__name__] = structureHelp.elementGuide(element)
aileron = ST.addControlSurface(wing3, "aileron")
doc.recompute()
guides["ControlSurface"] = structureHelp.elementGuide(aileron)
check("each type of element has its own guide", len(guides) == 6 and all(guides.values()) and len(set(guides.values())) == len(guides), sorted(guides))
check("only the rudder explains the part beyond the fin", "40 0 78" not in guides["ControlSurface"])
aileron.Kind = "rudder"
check("the guide of the rudder gives the example", "40 0 78; 90 0 68; 122 0 30" in structureHelp.elementGuide(aileron))
panel3.refresh()
inTree = []
panel3.selectInTree = inTree.append  # no tree without the interface
panel3.list.setCurrentRow(panel3.list.count() - 1)
settle()
check("the element picked in the list is selected in the tree", inTree and inTree[-1].Name == panel3.selected().Name, inTree)
panel3.helpButton.click()
settle()
shown = panel3.guides[0].findChild(QtWidgets.QTextBrowser).toPlainText() if panel3.guides else ""
check("the help button opens the guide of the selected element", "40 0 78" in shown, shown[:100])
bar = panel3.removeButton.parentWidget().layout()
check("the help button is left of the cross, with a separation", bar is not None and panel3.helpButton.x() < panel3.removeButton.x())

FreeCAD.closeDocument(doc.Name)
print("LIGHTENING PANEL DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
os._exit(0 if not failures else 1)  # ``freecadcmd`` aborts in sys.exit once a Qt widget was deleted offscreen: the verdict is printed
