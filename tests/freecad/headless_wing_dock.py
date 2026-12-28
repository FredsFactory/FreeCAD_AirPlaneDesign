"""Run with ``freecadcmd`` (separate process). Roadmap step 8.1.3: the dockable wing panel (skeleton), on real objects, offscreen Qt.

* what it shows is what the geometry says: per panel the root and tip chords (analytic, from the wizard rows), the span, the
  intermediate ribs, the rib thickness, the profile; the numbers also agree with the facade (``list_panels``);
* the selection, both ways: a wing, a panel, a rib (a shared junction rib too) or a spar selects the wing and highlights the
  panel; a click in the list selects that panel in the tree (and does not come back as a new selection);
* the document observer: a recompute (more ribs) redraws the values; deleting the wing, closing the document, or another document
  becoming the active one clears or follows; nothing raises into FreeCAD;
* an older wing (a panel without a rib list) shows a message and no rows, never a crash;
* ``shutdown()`` removes the dock and its observers (what ``live.reload()`` relies on) and an object deleted afterwards does not
  reach a dead widget.

The real interface (the tree, the dock beside the 3D view, ``live.reload()``) is checked with the GUI scenario. Prints ``ALL OK``."""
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

import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wingDock as WD
import airplanedesign.modules.airPlaneWing.wingDockModel as M
import airplanedesign.modules.airPlaneWing.wingFrame as WF
import airplanedesign.modules.airPlaneWing.panelEdit as PE
from airplanedesign import automation as A

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def settle():
    """Let the Qt event loop run the work the observers scheduled."""
    for _ in range(3):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        app.processEvents()


ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
    {"span": 200, "root_chord": 150, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
]

doc = FreeCAD.newDocument("APD_DOCK_a")
made = A.create_wing({"rows": ROWS}, document=doc.Name)
doc.recompute()
wing = doc.getObject(made["wing"])
panels = list(wing.WingPanels)

dock = WD.WingDock()
selected = []
dock.selectInTree = lambda obj: selected.append(obj.Name)
watcher = WD._Watcher(dock)
FreeCAD.addDocumentObserver(watcher)
dock.show()
check("the dock starts empty with a hint", not dock.rows and dock.message.text() != "" and not dock.detailBox.isEnabled())

# ---------------------------------------------------------------- what it shows
dock.followSelection([wing])
check("a selected wing shows its %d panels, the first highlighted" % len(ROWS), len(dock.rows) == len(ROWS) and dock.list.currentRow() == 0, [r["label"] for r in dock.rows])
check("the root and tip chords of every panel are the ones of the wizard rows", all(abs(r["root_chord"] - w["root_chord"]) < 1e-3 and abs(r["tip_chord"] - w["tip_chord"]) < 1e-3 for r, w in zip(dock.rows, ROWS)),
      [(r["root_chord"], r["tip_chord"]) for r in dock.rows])
listing = A.list_panels(wing.Name, document=doc.Name)["panels"]
spans = [abs(p["ribs"][-1]["position"][1] - p["ribs"][0]["position"][1]) for p in listing]
check("the span of each panel is the distance between its root and tip rib along Y (as the facade reports them)", all(abs(r["span"] - s) < 1e-3 for r, s in zip(dock.rows, spans)), (spans, [r["span"] for r in dock.rows]))
check("the intermediate ribs are the wizard's (%s)" % [w["ribs"] for w in ROWS], [r["ribs"] for r in dock.rows] == [w["ribs"] for w in ROWS], [r["ribs"] for r in dock.rows])
check("the profile is a readable name, not a file path", [r["profile"] for r in dock.rows] == ["NACA 2412"] * len(ROWS), [r["profile"] for r in dock.rows])
check("profile names: a NACA code, a .dat path, a free text", (M.profileName("/a/b/naca4415.dat"), M.profileName("NACA2412"), M.profileName("naca 23012"), M.profileName("/x/clarky.dat"), M.profileName("MyFoil"), M.profileName(""), M.profileName("4415")) == ("NACA 4415", "NACA 2412", "NACA 23012", "clarky", "MyFoil", "", "NACA 4415"))
check("the panel detail shows the numbers (root chord, sweep, dihedral from the sketches)", abs(dock.edits["root_chord"].value() - ROWS[0]["root_chord"]) < 1e-6 and abs(dock.edits["sweep"].value() - ROWS[0]["sweep"]) < 1e-6 and dock.detailBox.isEnabled(), dock.edits["root_chord"].value())

# ---------------------------------------------------------------- the selection, tree -> dock
p2 = panels[1]
dock.followSelection([p2])
check("a selected panel highlights its row", dock.currentPanel() is p2 and dock.list.currentRow() == 1, dock.list.currentRow())
junction = p2.Ribs[0]  # shared with the previous panel
dock.followSelection([junction])
check("a selected rib highlights the first panel that holds it", dock.currentPanel() in (panels[0], p2) and dock.currentPanel() is M.panelOf([junction], wing))
dock.followSelection([panels[2].Ribs[-1]])
check("the tip rib of the last panel highlights the last row", dock.currentPanel() is panels[2])
spar = ST.addSpar(wing)
doc.recompute()
dock.followSelection([spar])
check("a selected spar shows the same wing", dock.wing is wing)
dock.followSelection([doc.addObject("Sketcher::SketchObject", "APD_Stranger")])
check("something that is no part of a wing changes nothing", dock.wing is wing)
dock.followSelection([])
check("nothing selected keeps the wing", dock.wing is wing)

# ---------------------------------------------------------------- the selection, dock -> tree
selected.clear()
target = (dock.list.currentRow() + 1) % len(panels)  # a row that is not the current one: a click on it changes the row
dock.list.setCurrentRow(target)
check("a click in the list selects that panel in the tree, once", selected == [panels[target].Name], (selected, target))
check("and the dock is still on the same wing and row", dock.wing is wing and dock.list.currentRow() == target)
selected.clear()
dock.followSelection([panels[0]])
check("following the tree does not select anything back", selected == [])

# ---------------------------------------------------------------- the document observer
panels[1].IntermediateRibs = 3
doc.recompute()
settle()
check("a recompute redraws the values (ribs of panel 2: 3)", dock.rows[1]["ribs"] == 3, [r["ribs"] for r in dock.rows])
check("the observer keeps the highlighted row", dock.list.currentRow() == 0)

doc_b = FreeCAD.newDocument("APD_DOCK_b")
made_b = A.create_wing({"rows": ROWS[:1]}, document=doc_b.Name)
doc_b.recompute()
wing_b = doc_b.getObject(made_b["wing"])
FreeCAD.setActiveDocument(doc_b.Name)
settle()
check("another document becoming active: the dock follows its only wing", dock.wing is wing_b and len(dock.rows) == 1, (dock.wing.Label if dock.wing else None))
FreeCAD.setActiveDocument(doc.Name)
settle()
check("and back", dock.wing is wing, dock.wing.Label if dock.wing else None)

doc.removeObject(wing.Name)
settle()
check("deleting the wing leaves no dead object in the dock", dock.wing is None or (M.isAlive(dock.wing) and dock.wing is not wing), dock.wing)

FreeCAD.closeDocument(doc_b.Name)
settle()
check("closing the document of the shown wing clears the dock", dock.wing is None, dock.wing)

# ---------------------------------------------------------------- the Quantities tab (roadmap 8.6.0)
doc_q = FreeCAD.newDocument("APD_DOCK_q")
made_q = A.create_wing({"rows": ROWS[:2], "profile": "NACA 2412"}, document=doc_q.Name)
doc_q.recompute()
wing_q = doc_q.getObject(made_q["wing"])
dock.setWing(wing_q, wing_q.WingPanels[1])
view = dock.quantities
check("the Quantities tab is the first one", dock.tabs.indexOf(view) == 0 and dock.tabs.indexOf(dock.panelTab) == 1)


def cell(row, column):
    return view.table.item(row, column).text()


check("the tab shows the whole wing: span of both sides and area in dm2", view.values["span"].text() == "1400 mm"
      and view.values["area"].text() == "%.2f dm\u00b2" % (2 * (400 * 225 + 300 * 175) / 1e4), (view.values["span"].text(), view.values["area"].text()))
check("one line per panel with its span, area and share, the current panel highlighted", view.table.rowCount() == 2 and cell(0, 1) == "400 mm"
      and cell(1, 2) == "%.2f dm\u00b2" % (2 * 300 * 175 / 1e4) and view.table.currentRow() == 1, (view.table.rowCount(), view.table.currentRow()))
dock.list.setCurrentRow(0)
check("a click on a panel in the list highlights its line", view.table.currentRow() == 0, view.table.currentRow())
before = view.values["area"].text()
PE.setField(wing_q, wing_q.WingPanels[1], "tip_chord", 100.0)
doc_q.recompute()
dock.refresh()
check("a chord changed: the values follow", view.values["area"].text() != before
      and view.values["area"].text() == "%.2f dm\u00b2" % (2 * (400 * 225 + 300 * 150) / 1e4), (before, view.values["area"].text()))
dock.showNothing()
check("without a wing the tab is empty", view.table.rowCount() == 0 and view.values["area"].text() == "")
FreeCAD.closeDocument(doc_q.Name)
settle()

# ---------------------------------------------------------------- an older wing
legacy_doc = FreeCAD.openDocument(os.path.join(ROOT, "examples", "Plane-example.FCStd"))  # panels of the older format: no rib list
old = next(o for o in legacy_doc.Objects if WF.isWing(o) and o.Label == "Wing")
dock.setWing(old)
check("an older wing shows a message with the way to convert it and no rows", not dock.rows and "older release" in dock.message.text() and "Convert" in dock.message.text() and not dock.detailBox.isEnabled(), dock.message.text())
check("(and the model agrees: it is not readable)", not M.isReadable(old))
FreeCAD.closeDocument(legacy_doc.Name)
settle()

# ---------------------------------------------------------------- shutdown, as live.reload() does it
dock2 = WD.showDock()
check("showDock creates the one dock, visible", dock2 is WD.current() and dock2.isVisible())
check("showDock twice gives the same dock", WD.showDock() is dock2)
doc_c = FreeCAD.newDocument("APD_DOCK_c")
made_c = A.create_wing({"rows": ROWS[:1]}, document=doc_c.Name)
doc_c.recompute()
check("shutdown says the dock was visible (reload opens it again)", WD.shutdown() is True)
check("after shutdown there is no dock and shutdown is harmless", WD.current() is None and WD.shutdown() is False)
try:
    doc_c.removeObject(made_c["wing"])
    settle()
    raised = None
except Exception as exc:  # noqa: BLE001
    raised = exc
check("an object deleted after shutdown reaches no dead widget", raised is None, raised)

FreeCAD.removeDocumentObserver(watcher)
dock.close()
dock.deleteLater()  # a widget alive at exit aborts the process (exit 134) after the verdict
dock = None
settle()
for name in list(FreeCAD.listDocuments()):
    if name.startswith("APD_DOCK") or name == "Plane_example":
        FreeCAD.closeDocument(name)
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
# ``freecadcmd`` aborts (exit 134, "recursive_mutex lock failed") in ``sys.exit`` once ANY Qt widget was deleted offscreen, even a bare
# QWidget: the verdict is printed, so leave without the interpreter teardown
os._exit(0 if not failures else 1)
