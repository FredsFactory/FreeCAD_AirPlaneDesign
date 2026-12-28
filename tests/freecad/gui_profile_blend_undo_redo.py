"""Real-GUI scenario (roadmap 7.5, next to ``gui_panel_delete_undo_redo.py``). Run it INSIDE a FreeCAD
with its interface, on a dedicated instance (never your working session), for example through the MCP
bridge: ``exec(open(path).read())`` in ``execute_python``.

The ribs between the root rib and the tip rib of a panel take a profile blended between theirs. Undo and
Redo replay properties one by one (see 7.4.1); this checks that a profile change survives them with those
links in place:

    wing -> apply NACA 4412 to the tip rib -> Undo -> Redo -> Undo -> Redo

Only creates and closes a document named ``APD_SCN_blend``. Prints a JSON result and ``ALL OK`` / ``FAILED``."""
import json

import FreeCAD
import FreeCADGui
from PySide import QtWidgets

import airplanedesign.modules.airPlaneRib.ribProfile as RP
import airplanedesign.modules.airPlaneWing.wingRepair as WR
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign.core import blend

ROWS = [
    {"span": 600, "root_chord": 250, "tip_chord": 200, "ribs": 3},
    {"span": 400, "tip_chord": 150, "ribs": 1},
]
results = []
failures = []


def check(name, ok, detail: object = ""):
    results.append({"check": name, "ok": bool(ok)})
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def pump():
    for _ in range(8):
        QtWidgets.QApplication.processEvents()


def run_command(name):
    FreeCADGui.runCommand(name, 0)
    pump()


def points(rib):
    return [(v.x, v.z) for v in rib.Coordinates]


def state(doc):
    wing = doc.getObject("Wing")
    panel = wing.WingPanels[0]
    middle = list(panel.Ribs[1:-1])
    return {
        "tip_naca": panel.Ribs[-1].NacaProfil,
        "blended": [r.Blended for r in middle],
        "mid_coordinates": [points(r) for r in middle],
        "root_coordinates": points(panel.Ribs[0]),
        "objects": len(doc.Objects),
        "invalid": [o.Name for o in doc.Objects if "Invalid" in o.State],
        "checkWing": WR.checkWing(wing),
    }


doc = FreeCAD.newDocument("APD_SCN_blend")
FreeCAD.setActiveDocument(doc.Name)
try:
    wing = WB.buildWing(doc, ROWS, profile="NACA 2412")
    doc.recompute()
    doc.UndoMode = 1
    start = state(doc)
    check("the wing starts with the same airfoil everywhere: the ribs between are not blended and have the profile of the panel",
          not any(start["blended"]) and all(blend.same_profile(m, start["root_coordinates"]) for m in start["mid_coordinates"]), start["blended"])

    tip = wing.WingPanels[0].Ribs[-1]
    spec = RP.specOfRib(tip)
    spec["naca"] = "4412"
    RP.apply(tip, spec, "rib", chord=False)
    pump()
    applied = state(doc)
    check("NACA 4412 applied to the tip rib: the ribs between are blended", applied["tip_naca"] == "4412" and all(applied["blended"]) and not applied["invalid"], applied["blended"])

    for cycle in (1, 2):
        run_command("Std_Undo")
        doc.recompute()
        undone = state(doc)
        check("Undo #%d: the tip rib is 2412 again, the ribs between are not blended and have the profile of the panel" % cycle,
              undone["tip_naca"] == "2412" and not any(undone["blended"])
              and all(blend.same_profile(m, undone["root_coordinates"]) for m in undone["mid_coordinates"]) and not undone["invalid"], undone["blended"])
        run_command("Std_Redo")
        doc.recompute()
        redone = state(doc)
        check("Redo #%d: the tip rib is 4412 again and the ribs between are blended exactly as before" % cycle,
              redone["tip_naca"] == "4412" and all(redone["blended"]) and not redone["invalid"]
              and all(blend.same_profile(a, b, 1e-9) for a, b in zip(redone["mid_coordinates"], applied["mid_coordinates"]))
              and redone["objects"] == applied["objects"] and not redone["checkWing"], (redone["blended"], redone["objects"], applied["objects"]))
finally:
    FreeCAD.closeDocument(doc.Name)

print("RESULT " + json.dumps({"checks": len(results), "failures": failures}), flush=True)
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
