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

import Part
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

# ---- building tabs (8.6.5): two panels with dihedral and twist
import FreeCAD as App

import airplanedesign.modules.airPlaneManufacturing.buildingTabs as BT
from airplanedesign.modules.airPlaneStructure.spar import distinctRibs

doc = FreeCAD.newDocument("tabs")
doc.UndoMode = 1
wing = doc.getObject(A.create_wing({"rows": [{"span": 300, "root_chord": 180, "tip_chord": 150, "ribs": 4, "dihedral": 0, "twist": -1},
                                             {"span": 200, "root_chord": 150, "tip_chord": 90, "ribs": 3, "dihedral": 40, "twist": -3}], "profile": "NACA 2412"}, document="tabs")["wing"])
doc.recompute()
check("no tabs without the traditional build", refused(lambda: BT.makeTabs(wing)))
MF.setMethod(wing, "traditional")
check("the traditional build has its tab settings", int(wing.TabCount) == 2 and BT.positions(wing) == [20.0, 60.0] and float(wing.TabHeight) == 5.0)


def shapes():
    return {r.Name: (r.Shape.Area, r.Placement.Base, r.Placement.Rotation.Q) for r in BT.distinctRibs(wing.WingPanels[0].Ribs)}


before = shapes()
tabs = BT.makeTabs(wing)
check("made: one compound per panel, valid, and the ribs are unchanged", len(tabs.Shape.SubShapes) == 2 and tabs.Shape.isValid() and shapes() == before and "Invalid" not in tabs.State)


def feet(panel_index):
    """``(normal, level, lowest value of normal . p per tab, vertices in the board per tab)``."""
    normal, level, solids, _marks, _board = BT.panelTabs(wing, wing.WingPanels[panel_index])
    values = [[normal.dot(v.Point) for v in s.Vertexes] for s in solids]
    return normal, level, [min(v) for v in values], [sum(1 for x in v if x - level < 1e-6) for v in values], solids, values


for index in (0, 1):
    normal, level, lows, counts, solids, values = feet(index)
    ribs = distinctRibs(wing.WingPanels[index].Ribs)
    check("panel %d: every foot of its 2 tabs per rib is in one plane, the board" % (index + 1), len(solids) == 2 * len(ribs) and all(abs(low - level) < 1e-6 for low in lows) and all(c == 4 for c in counts)
          and all(s.isValid() and s.Volume > 0 for s in solids), (len(solids), len(ribs), [round(v - level, 6) for v in lows], counts))
    shortest = min(sorted(v)[4] - level for v in values)
    check("panel %d: the lowest tab is 5 mm high and the board follows the dihedral of the panel" % (index + 1), abs(shortest - 5.0) < 1e-6 and (abs(normal.y) < 1e-9 if index == 0 else normal.y < -0.05), (shortest, normal))
mark = BT.panelTabs(wing, wing.WingPanels[0])[3][0]
rib = distinctRibs(wing.WingPanels[0].Ribs)[0]
check("the cut mark follows the lower surface of the rib", all(rib.Shape.distToShape(Part.Vertex(v.Point))[0] < 0.2 for v in mark.Vertexes), max(rib.Shape.distToShape(Part.Vertex(v.Point))[0] for v in mark.Vertexes))

dock = WD.WingDock()
dock.setWing(wing)
dock.tabs.setCurrentWidget(dock.manufacturingTab)
panel = dock.manufacturingPanel
box = panel.form.widgets["TabHeight"]
box.setValue(12.0)
box.editingFinished.emit()
check("a setting changed in the tab remakes the tabs", float(wing.TabHeight) == 12.0 and abs(min(sorted(v)[4] - feet(0)[1] for v in feet(0)[5]) - 12.0) < 1e-6)
low = tabs.Shape.optimalBoundingBox(False).ZMin
doc.undo()
doc.recompute()
check("one undo brings back the height and the tabs", float(wing.TabHeight) == 5.0 and tabs.Shape.optimalBoundingBox(False).ZMin > low + 5.0, (float(wing.TabHeight), low, tabs.Shape.optimalBoundingBox(False).ZMin))
A.set_panel(wing.Name, 0, {"root_chord": 200}, document="tabs") if hasattr(A, "set_panel") else setattr(wing.WingPanels[0], "RootChord", 200)
doc.recompute()
check("the wing changed: the tabs follow and their feet stay in the board", all(abs(v - feet(0)[1]) < 1e-6 for v in feet(0)[2]) and tabs.Shape.isValid() and not [o.Name for o in doc.Objects if "Invalid" in o.State])
panel.removeTabs.click()
check("removed", BT.tabsOf(wing) is None and not [o.Name for o in doc.Objects if "Invalid" in o.State])
dock.hide()
FreeCAD.closeDocument(doc.Name)

# ---- the DXF files of the traditional build (8.6.6)
import airplanedesign.modules.airPlaneManufacturing.exportParts as EX
import airplanedesign.modules.airPlaneStructure.structure as ST


def read(path):
    """``[(layer, [(x, y)], closed)]`` and the texts of a DXF written by the workbench."""
    lines = open(path).read().split("\n")
    pairs = [(int(lines[i]), lines[i + 1]) for i in range(0, len(lines) - 1, 2)]
    polylines, texts, current, kind = [], [], None, None
    entity = {}
    for code, value in pairs + [(0, "END")]:
        if code == 0:
            if kind == "VERTEX":
                current[1].append((float(entity[10]), float(entity[20])))
            elif kind == "TEXT":
                texts.append(entity[1])
            kind, entity = value, {}
            if value == "POLYLINE":
                current = [None, [], False]
                polylines.append(current)
        else:
            entity[code] = value
            if kind == "POLYLINE" and code == 8:
                current[0] = value
            if kind == "POLYLINE" and code == 70:
                current[2] = value == "1"
    return polylines, texts


def size(points):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return max(xs) - min(xs), max(ys) - min(ys)


doc = FreeCAD.newDocument("cut")
wing = doc.getObject(A.create_wing({"rows": [{"span": 400, "root_chord": 200, "tip_chord": 160, "ribs": 5, "thickness": 2}], "profile": "NACA 0012"}, document="cut")["wing"])
doc.recompute()
spar_ = ST.addSpar(wing)
ST.addKey(wing)
ST.addComb(wing, chord=60.0, orientation="chord")
flap = ST.addControlSurface(wing, "flap")
doc.recompute()
check("no file without the traditional build", refused(lambda: EX.exportParts(wing)))
MF.setMethod(wing, "traditional")
check("no file without a folder before the document is saved", refused(lambda: EX.exportParts(wing)))
out = tempfile.mkdtemp()
MF.setExportFolder(wing, out)
written = EX.exportParts(wing)
names = sorted(os.path.basename(p) for p in written)
label = MF.partName(wing, "x")[:-2]
check("ribs, ribs of the flap, combs, spars and the list are written", names == sorted(label + s for s in ("_ribs.dxf", "_surface_ribs.dxf", "_combs.dxf", "_spars.dxf", "_parts.txt")), names)
polylines, texts = read(os.path.join(out, label + "_ribs.dxf"))
outlines = [p for layer, p, closed in polylines if layer == "CUT" and closed]
ribs = ST.spar.distinctRibs(ST.spar.ribsOfWing(wing))
widest = max(size(p)[0] for p in outlines)
check("one labelled outline per rib at least, the root one 200 mm long plus the width of the cut, at 1:1", len(texts) == len(ribs) and len(outlines) >= len(ribs) and 200.1 < widest < 201.0 and len(set(texts)) == len(texts),
      (len(texts), len(ribs), len(outlines), widest))
wing.CutWidth = 0.0
EX.exportParts(wing)
polylines, texts = read(os.path.join(out, label + "_ribs.dxf"))
bare = max(size(p)[1] for layer, p, closed in polylines if layer == "CUT")
count = len([1 for layer, p, closed in polylines if layer == "CUT"])
BT.makeTabs(wing)
EX.exportParts(wing)
polylines, texts = read(os.path.join(out, label + "_ribs.dxf"))
tall = max(size(p)[1] for layer, p, closed in polylines if layer == "CUT")
marks = [p for layer, p, closed in polylines if layer == "MARK"]
check("with the building tabs the outlines go down to the board, and the cut lines of the tabs are marked", tall > bare + 3.0 and len(marks) == 2 * len(ribs) and len([1 for layer, p, closed in polylines if layer == "CUT"]) == count, (bare, tall, len(marks), count))
polylines, texts = read(os.path.join(out, label + "_spars.dxf"))
length, height = size(next(p for layer, p, closed in polylines if layer == "CUT"))
check("the strip spar, unrolled: its length and its height", abs(length - 400) < 3 and abs(height - float(spar_.Height)) < 3, (length, height, float(spar_.Height)))
polylines, texts = read(os.path.join(out, label + "_combs.dxf"))
length = max(size(p)[0] for layer, p, closed in polylines if layer == "CUT")
check("the comb, unrolled, is as long as the wing", texts and 395 < length < 410, (length, texts))
listing = open(os.path.join(out, label + "_parts.txt")).read()
check("the list asks for two of each and names the rod", "quantity of each: 2" in listing and "rod 5.0 mm" in listing and not [o.Name for o in doc.Objects if "Invalid" in o.State], listing)
dock = WD.WingDock()
dock.setWing(wing)
dock.tabs.setCurrentWidget(dock.manufacturingTab)
panel = dock.manufacturingPanel
for path in written:
    os.remove(path)
panel.export.click()
check("the button of the tab writes the files", all(os.path.exists(p) for p in written) and out in panel.exported.text(), panel.exported.text())
dock.hide()
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
os._exit(0 if not failures else 1)
