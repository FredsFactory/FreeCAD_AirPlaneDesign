"""Real-GUI scenario (roadmap 8.1.4): editing a wing panel from the dock in the real interface.

Run it INSIDE a FreeCAD with its interface, on a dedicated instance (never your working session), for example through the MCP bridge:
``exec(compile(open(path).read(), path, "exec"), {"__name__": "scenario"})`` in ``execute_python`` (it can take over 30 s: read the rest with
``get_output_page``). It cannot run in ``freecadcmd``: it uses the registered command, the tree selection, the double click (``setEdit``), the real
widgets of the dock and the ``Std_Undo`` / ``Std_Redo`` commands (the buttons).

* the *Wing panel* command shows the dock; a tree selection of a panel highlights it; a double click on the wing opens it on that wing;
* a field edited in the real widget changes the model; the gesture is committed (Enter): ONE undo entry; the Undo button gives the document back
  and the dock shows the old value; Redo again;
* Escape aborts; *apply to the whole wing*; Insert and Delete; every Undo checked with fingerprints.

Only creates and closes documents named ``APD_SCN_*``. Prints ``RESULT {json}`` and ``ALL OK`` / ``FAILED``."""
import json
import os
import sys

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:  # exec() from the MCP bridge: no __file__
    pass
for path in (ROOT, os.path.join(ROOT, "tests", "freecad")):
    if path not in sys.path:
        sys.path.insert(0, path)

import undo_fingerprint as UF
from airplanedesign import automation as A
from airplanedesign.modules.airPlaneWing import panelEdit as PE

results, failures = [], []


def check(name, ok, detail: object = ""):
    results.append({"check": name, "ok": bool(ok), "detail": str(detail) if not ok else ""})
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def pump():
    for _ in range(4):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()


ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
    {"span": 200, "root_chord": 150, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
]


def button(name):
    FreeCADGui.setActiveDocument(doc.Name)
    FreeCADGui.runCommand(name, 0)
    pump()


def span(i):
    w = doc.getObject(wing_name)
    return PE.geometryOf(w, list(w.WingPanels)[i])["span"]


try:
    import airplanedesign.modules.airPlaneWing.wingDock as WD

    doc = FreeCAD.newDocument("APD_SCN_dock_edit")
    doc.UndoMode = 1
    FreeCADGui.setActiveDocument(doc.Name)
    made = A.create_wing({"rows": ROWS}, document=doc.Name)
    doc.recompute()
    wing_name = made["wing"]
    wing = doc.getObject(wing_name)

    # ------------------------------------------------------------ show, select
    WD.shutdown()  # start from no dock: the command toggles, and a reload may have left one open
    pump()
    FreeCADGui.runCommand("airPlaneDesignWingDock", 0)
    pump()
    dock = WD.current()
    check("the Wing panel command shows the dock", dock is not None and dock.isVisible())
    dock.tabs.setCurrentWidget(dock.panelTab)  # the panel opens on Quantities: the checks below use the fields
    FreeCADGui.Selection.clearSelection()
    FreeCADGui.Selection.addSelection(list(wing.WingPanels)[1])
    pump()
    check("a tree selection of panel 2 highlights it and fills the fields", dock.list.currentRow() == 1 and abs(dock.edits["span"].value() - 300) < 1e-6, (dock.list.currentRow(), dock.edits["span"].value()))

    # ------------------------------------------------------------ an edit in the real widget
    fp0, n0 = UF.fingerprint(doc), doc.UndoCount
    dock.edits["span"].setValue(350)
    for v in range(351, 356):  # an arrow held
        dock.edits["span"].setValue(v)
    dock.edits["span"].editingFinished.emit()
    pump()
    check("six changes of the span, one Enter: ONE undo entry and the span is 355", doc.UndoCount - n0 == 1 and abs(span(1) - 355) < 1e-3, (doc.UndoCount - n0, span(1)))
    fp1 = UF.fingerprint(doc)
    check("nothing is invalid", not fp1["invalid"], fp1["invalid"])
    FreeCADGui.setActiveDocument(doc.Name)
    FreeCADGui.runCommand("Std_Undo", 0)
    pump()
    check("the Undo button gives the document back", not UF.diff(fp0, UF.fingerprint(doc)), UF.diff(fp0, UF.fingerprint(doc)))
    check("and the dock shows 300 again", abs(dock.edits["span"].value() - 300) < 1e-6, dock.edits["span"].value())
    FreeCADGui.setActiveDocument(doc.Name)
    FreeCADGui.runCommand("Std_Redo", 0)
    pump()
    check("the Redo button takes it forward again; the dock shows 355", not UF.diff(fp1, UF.fingerprint(doc)) and abs(dock.edits["span"].value() - 355) < 1e-6, dock.edits["span"].value())

    # ------------------------------------------------------------ Escape aborts
    fp2, n2 = UF.fingerprint(doc), doc.UndoCount
    dock.edits["tip_chord"].setValue(120)
    dock.keyPressEvent(QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Escape, QtCore.Qt.NoModifier))
    pump()
    check("Escape aborts the gesture: nothing changed, no entry", doc.UndoCount == n2 and not UF.diff(fp2, UF.fingerprint(doc)), (doc.UndoCount - n2, UF.diff(fp2, UF.fingerprint(doc))))

    # ------------------------------------------------------------ the whole wing, the profile
    n3 = doc.UndoCount
    dock.whole.setChecked(True)
    dock.edits["twist"].setValue(-3.0)
    dock.edits["twist"].editingFinished.emit()
    dock.whole.setChecked(False)
    pump()
    twists = [round(float(p.TipTwist), 3) for p in doc.getObject(wing_name).WingPanels]
    check("apply to the whole wing: the twist is -3 on every panel, ONE entry", twists == [-3.0, -3.0, -3.0] and doc.UndoCount - n3 == 1, (twists, doc.UndoCount - n3))
    dock.edits["profile"].setText("4415")
    dock.edits["profile"].editingFinished.emit()
    pump()
    p2 = list(doc.getObject(wing_name).WingPanels)[1]
    check("a NACA code gives every rib of the panel that profile", all(r.NacaProfil == "4415" for r in p2.Ribs), [r.NacaProfil for r in p2.Ribs])

    # ------------------------------------------------------------ insert, delete
    for key, count in (("insert", 4), ("delete", 3)):
        fpb, nb = UF.fingerprint(doc), doc.UndoCount
        dock.buttons[key].click()
        pump()
        check("%s: ONE entry, %d panels, nothing invalid" % (key, count), doc.UndoCount - nb == 1 and len(list(doc.getObject(wing_name).WingPanels)) == count and not UF.fingerprint(doc)["invalid"], (doc.UndoCount - nb, len(list(doc.getObject(wing_name).WingPanels))))
        fpa = UF.fingerprint(doc)
        FreeCADGui.setActiveDocument(doc.Name)
        FreeCADGui.runCommand("Std_Undo", 0)
        pump()
        check("%s: the Undo button restores the document" % key, not UF.diff(fpb, UF.fingerprint(doc)), UF.diff(fpb, UF.fingerprint(doc)))
        FreeCADGui.setActiveDocument(doc.Name)
        FreeCADGui.runCommand("Std_Redo", 0)
        pump()
        check("%s: the Redo button takes it forward again" % key, not UF.diff(fpa, UF.fingerprint(doc)), UF.diff(fpa, UF.fingerprint(doc)))

    # ------------------------------------------------------------ the Ribs tab (8.1.5): a double click on a rib, a profile applied, Undo
    import airplanedesign.modules.airPlaneStructure.structure as ST

    rib = list(doc.getObject(wing_name).WingPanels)[1].Ribs[1]
    FreeCADGui.getDocument(doc.Name).setEdit(rib.Name)
    pump()
    shown = WD.current()
    check("a double click on a rib of a wing opens the dock on the Ribs tab, on that rib", shown is not None and shown.isVisible() and shown.tabs.currentWidget() is shown.ribsTab and shown.ribForm is not None and shown.ribForm.rib.Name == rib.Name,
          (shown.tabs.currentIndex() if shown else None, shown.ribForm.rib.Name if shown and shown.ribForm else None))
    FreeCADGui.getDocument(doc.Name).resetEdit()
    pump()
    dock = shown
    check("each rib of the panel has a thumbnail", dock.ribList.count() >= 2 and all(not dock.ribList.item(i).icon().isNull() for i in range(dock.ribList.count())),
          [(dock.ribList.item(i).text(), dock.ribList.item(i).icon().isNull()) for i in range(dock.ribList.count())])
    before = rib.NacaProfil
    fpr, nr = UF.fingerprint(doc), doc.UndoCount
    dock.ribForm.panel.nacaRadio.setChecked(True)
    dock.ribForm.panel.nacaEdit.setText("4412")
    dock.ribForm.scopeButtons["rib"].setChecked(True)
    dock.ribForm.applyButton.click()
    pump()
    check("Apply in the Ribs tab: that rib is NACA 4412, ONE undo entry", doc.getObject(rib.Name).NacaProfil == "4412" and doc.UndoCount - nr == 1, (doc.getObject(rib.Name).NacaProfil, doc.UndoCount - nr))
    FreeCADGui.setActiveDocument(doc.Name)
    FreeCADGui.runCommand("Std_Undo", 0)
    pump()
    check("the Undo button gives the profile back", doc.getObject(rib.Name).NacaProfil == before and not UF.diff(fpr, UF.fingerprint(doc)), (doc.getObject(rib.Name).NacaProfil, UF.diff(fpr, UF.fingerprint(doc))))

    # ------------------------------------------------------------ the Structure tab: a spar in one step, undone by the button
    dock.tabs.setCurrentWidget(dock.structureTab)
    pump()
    wing_now = doc.getObject(wing_name)
    count0, fps, ns = len(ST.elements(wing_now)), UF.fingerprint(doc), doc.UndoCount
    dock.structurePanel.buttons["strip"].click()
    pump()
    check("Add a strip spar in the Structure tab: one more element, ONE undo entry, nothing invalid", len(ST.elements(doc.getObject(wing_name))) == count0 + 1 and doc.UndoCount - ns == 1 and not UF.fingerprint(doc)["invalid"],
          (count0, len(ST.elements(doc.getObject(wing_name))), doc.UndoCount - ns))
    FreeCADGui.setActiveDocument(doc.Name)
    FreeCADGui.runCommand("Std_Undo", 0)
    pump()
    check("the Undo button takes the spar away and the structure list follows", not UF.diff(fps, UF.fingerprint(doc)) and dock.structurePanel.list.count() == count0, (UF.diff(fps, UF.fingerprint(doc)), dock.structurePanel.list.count()))
    dock.tabs.setCurrentWidget(dock.panelTab)
    pump()

    # ------------------------------------------------------------ a double click on the wing
    dock.hide()
    pump()
    FreeCADGui.getDocument(doc.Name).setEdit(wing_name)
    pump()
    shown = WD.current()
    check("a double click on the wing (setEdit) opens the dock on that wing", shown is not None and shown.isVisible() and shown.wing is not None and shown.wing.Name == wing_name, shown.wing if shown else None)
    FreeCADGui.getDocument(doc.Name).resetEdit()
    pump()
    FreeCAD.closeDocument(doc.Name)
    pump()
except Exception:  # noqa: BLE001
    import traceback

    check("the scenario runs to its end", False, traceback.format_exc())

print("RESULT " + json.dumps(results))
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
