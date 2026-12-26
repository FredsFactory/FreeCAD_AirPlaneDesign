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


def check(name, ok, detail=""):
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
check("the shape field is a choice of the four shapes", panel.form.widgets["HoleShape"].count() == 4)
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

# the preview draws the holes
before = len(panel.scene.items())
panel._draw()
check("the preview draws the holes in the section of the root rib", len(panel.scene.items()) >= before and any(item.pen().color().name() == "#c0392b" for item in panel.scene.items() if hasattr(item, "pen")))

# remove
panel.list.setCurrentRow(row)
panel.removeSelected()
settle()
check("Remove gives the material back and drops the line", abs(sum(r.Shape.Area for r in ribs) - plain) < 1e-3 and panel.remaining.isHidden() and not [e for e in ST.elements(wing) if type(e.Proxy).__name__ == "WingLightening"])

FreeCAD.closeDocument(doc.Name)
print("LIGHTENING PANEL DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
os._exit(0 if not failures else 1)  # ``freecadcmd`` aborts in sys.exit once a Qt widget was deleted offscreen: the verdict is printed
