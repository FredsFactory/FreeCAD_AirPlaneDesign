"""Real-GUI scenario (roadmap 7.4.1, first brick of 7.10). Run it INSIDE a FreeCAD with its
interface, on a dedicated instance (never your working session), for example through the MCP
bridge: ``exec(open(path).read())`` in ``execute_python``. It cannot run in ``freecadcmd``:

    Delete a wing panel -> Undo -> Redo -> Undo -> Redo -> Undo

crashed FreeCAD (SIGSEGV in ``App::Transaction::~Transaction()``) after a panel in the middle was
merged into the next one, a crash that never showed headless: during Undo / Redo FreeCAD replays
the properties one by one, and ``WingPanel.onChanged`` rebuilt the ribs in the middle of the replay
(a stray rib after Redo, then a crash). It now ignores changes while ``Document.Transacting``.

Cases: the middle panel, the first panel, the tip panel, the middle panel of a wing with a spar.
Only creates and closes documents named ``APD_SCN_*``. Prints a JSON result and ``ALL OK`` / ``FAILED``."""
import json
import os

os.environ["AIRPLANEDESIGN_NO_CONFIRM"] = "1"  # our own confirmation is not what this scenario tests

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtWidgets

import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wingRepair as WR
import airplanedesign.modules.airPlaneWing.wizardBuild as WB

ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 1},
    {"span": 300, "tip_chord": 150, "ribs": 1},
    {"span": 200, "tip_chord": 100, "ribs": 0},
]
results = []
failures = []


def check(name, ok, detail: object = ""):
    results.append({"check": name, "ok": bool(ok), "detail": str(detail) if not ok else ""})
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def pump():
    for _ in range(8):
        QtWidgets.QApplication.processEvents()


def say_yes():
    """FreeCAD asks to confirm when other objects reference the one being deleted: click Yes."""
    box = QtWidgets.QApplication.activeModalWidget()
    if isinstance(box, QtWidgets.QMessageBox):
        for button in box.buttons():
            if box.buttonRole(button) == QtWidgets.QMessageBox.YesRole:
                button.click()
                return
        box.accept()


def run_command(name):
    timer = QtCore.QTimer()
    timer.setInterval(100)
    timer.timeout.connect(say_yes)
    timer.start()
    try:
        FreeCADGui.runCommand(name, 0)
    finally:
        timer.stop()
    pump()


def snapshot(doc):
    wing = doc.getObject("Wing")
    ribs = [o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib"]
    owned = {wing.RootRib.Name}
    for panel in wing.WingPanels:
        owned.update(r.Name for r in panel.Ribs)
    return {
        "panels": [(p.Name, int(p.Segment)) for p in wing.WingPanels],
        "segments": [len(s.Geometry) for s in (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch)],
        "objects": len(doc.Objects),
        "orphans": sorted(r.Name for r in ribs if r.Name not in owned),
        "invalid": [o.Name for o in doc.Objects if "Invalid" in o.State],
        "checkWing": WR.checkWing(wing),
    }


def scenario(label, victim, with_spar=False):
    doc = FreeCAD.newDocument("APD_SCN_" + label)
    FreeCAD.setActiveDocument(doc.Name)
    try:
        wing = WB.buildWing(doc, ROWS, profile="NACA 2412")
        if with_spar:
            ST.addSpar(wing, "strip", start_chord=30.0, end_chord=25.0, width=6.0, height=4.0, orientation="chord")
        doc.recompute()
        doc.UndoMode = 1
        start = snapshot(doc)
        check("%s: the wing starts valid" % label, not start["invalid"] and not start["checkWing"] and not start["orphans"], start)

        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(doc.Name, victim)
        run_command("Std_Delete")
        deleted = snapshot(doc)
        check("%s: %s is deleted, nothing invalid, no orphan rib, sketches and panels agree" % (label, victim),
              doc.getObject(victim) is None and not deleted["invalid"] and not deleted["orphans"] and not deleted["checkWing"], deleted)

        for cycle in (1, 2):
            run_command("Std_Undo")
            undone = snapshot(doc)
            check("%s: Undo #%d restores the whole wing" % (label, cycle),
                  undone["panels"] == start["panels"] and undone["segments"] == start["segments"] and undone["objects"] == start["objects"]
                  and not undone["invalid"] and not undone["orphans"], undone)
            if cycle == 1:
                run_command("Std_Redo")
                redone = snapshot(doc)
                check("%s: Redo gives the deleted state again, with no stray rib (it used to crash FreeCAD)" % label,
                      redone["panels"] == deleted["panels"] and redone["segments"] == deleted["segments"] and redone["objects"] == deleted["objects"]
                      and not redone["orphans"], redone)
    finally:
        FreeCAD.closeDocument(doc.Name)


try:
    scenario("middle", "WingPanel1")
    scenario("first", "WingPanel0")
    scenario("tip", "WingPanel2")
    scenario("spar", "WingPanel1", with_spar=True)
except Exception as exc:  # noqa: BLE001
    import traceback

    traceback.print_exc()
    failures.append("exception: %s" % exc)

print("RESULT " + json.dumps({"checks": len(results), "failures": failures}), flush=True)
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
