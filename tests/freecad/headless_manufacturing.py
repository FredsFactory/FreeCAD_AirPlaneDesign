"""Run with ``freecadcmd``. Roadmap step 8.6.4: the manufacturing method of a lifting surface and its tab.

Prints ``ALL OK``."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

import airplanedesign.modules.airPlaneManufacturing.manufacturing as MF
import airplanedesign.modules.airPlaneWing.wingDock as WD
from airplanedesign import automation as A

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def refused(call):
    try:
        call()
    except ValueError:
        return True
    return False


doc = FreeCAD.newDocument("made")
doc.UndoMode = 1
wing = doc.getObject(A.create_wing({"rows": [{"span": 300, "root_chord": 150, "tip_chord": 100, "ribs": 3}], "profile": "NACA 0012"}, document="made")["wing"])
wing.Label = "Aile gauche é"
doc.recompute()
before = set(wing.PropertiesList)

check("nothing chosen: no property, no export folder before the document is saved", MF.method(wing) == "none" and refused(lambda: MF.exportFolder(wing)))
check("part names are plain and the same for every method", MF.partName(wing, "rib", 3, panel=1) == "Aile_gauche_e_P1_rib03" and MF.partName(wing, "spar") == "Aile_gauche_e_spar",
      (MF.partName(wing, "rib", 3, panel=1), MF.partName(wing, "spar")))

MF.setMethod(wing, "print3d")
check("a method brings its settings, with their defaults, and asks for no recompute", MF.method(wing) == "print3d" and float(wing.PrinterZ) == 250.0 and "CutWidth" not in wing.PropertiesList
      and "Touched" not in wing.State, (MF.method(wing), wing.State, sorted(set(wing.PropertiesList) - before)))
doc.undo()
check("one undo takes the choice back", MF.method(wing) == "none", MF.method(wing))
doc.redo()
wing.PrinterZ = 180.0
MF.setMethod(wing, "traditional")
MF.setMethod(wing, "print3d")
check("changing the method and coming back keeps the settings", float(wing.PrinterZ) == 180.0 and float(wing.CutWidth) == 0.15)
check("an unknown method is refused", refused(lambda: MF.setMethod(wing, "casting")))

# ---- the tab
dock = WD.WingDock()
dock.setWing(wing)
count = doc.UndoCount
dock.tabs.setCurrentWidget(dock.manufacturingTab)
panel = dock.manufacturingPanel
check("showing the tab writes nothing in the document", panel is not None and doc.UndoCount == count and panel.method.currentData() == "print3d")
check("it shows the settings of the method", list(panel.form.widgets) == ["PrinterX", "PrinterY", "PrinterZ", "WallThickness"] and abs(panel.form.widgets["PrinterZ"].value() - 180.0) < 1e-9)
panel.method.setCurrentIndex(panel.method.findData("hotwire"))
panel.method.activated.emit(panel.method.currentIndex())
check("choosing in the tab sets the method and shows its fields", MF.method(wing) == "hotwire" and list(panel.form.widgets) == ["WireKerf", "MaxBlockLength"], (MF.method(wing), list(panel.form.widgets)))
folder = tempfile.mkdtemp()
panel.folder.setText(folder)
panel.folder.editingFinished.emit()
check("the export folder typed in the tab is kept", MF.exportFolder(wing) == folder)
MF.setExportFolder(wing, "")
path = os.path.join(folder, "made.FCStd")
doc.saveAs(path)
check("without a folder: <document>_parts beside the document", MF.exportFolder(wing) == os.path.join(folder, "made_parts"), MF.exportFolder(wing))
name = wing.Name
dock.hide()
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(path)
wing = doc.getObject(name)
check("the method and its settings survive a save and reload", MF.method(wing) == "hotwire" and float(wing.PrinterZ) == 180.0 and not [o.Name for o in doc.Objects if "Invalid" in o.State])
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
os._exit(0 if not failures else 1)
