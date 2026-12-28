"""Real-GUI scenario (roadmap 8.1.4, first part): the menu commands that write are ONE undo step, run as the menu runs them.

Run it INSIDE a FreeCAD with its interface, on a dedicated instance (never your working session), for example through the MCP bridge:
``exec(compile(open(path).read(), path, "exec"), {"__name__": "scenario"})`` in ``execute_python``. It cannot run in ``freecadcmd``: it
selects objects in the tree, runs the registered commands with ``Gui.runCommand`` and undoes them with the ``Std_Undo`` / ``Std_Redo``
commands (the buttons).

Commands: Create a Plane, Create/Add a wing (with the plane selected), New elliptic wing, Create/Add a wing panel, Insert a panel (it used to
leave NO undo entry), Rebuild wing path and edges, Convert wing to single sketches (on a copy of HawkerTempest). The commands that open a dialog
(Ribs per section, Planform shape, Create a Rib, Create a nacelle) are covered by ``headless_menu_undo.py`` through their functions.

Only creates and closes documents named ``APD_SCN_*``. Prints ``RESULT {json}`` and ``ALL OK`` / ``FAILED``."""
import json
import os
import sys

import FreeCAD
import FreeCADGui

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

results, failures = [], []


def check(name, ok, detail: object = ""):
    results.append({"check": name, "ok": bool(ok), "detail": str(detail) if not ok else ""})
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
]


def activate(doc):
    FreeCADGui.setActiveDocument(doc.Name)


def run(label, doc, select, command, damaged=False):
    """Select ``select`` in the tree, run ``command`` like the menu, then Undo and Redo with the buttons' commands."""
    activate(doc)
    FreeCADGui.Selection.clearSelection()
    for obj in select:
        FreeCADGui.Selection.addSelection(obj)
    fp0, n0 = UF.fingerprint(doc), doc.UndoCount
    if damaged:
        fp0 = dict(fp0, invalid=[])
    FreeCADGui.runCommand(command, 0)
    fp1 = UF.fingerprint(doc)
    steps = doc.UndoCount - n0
    check("%s: ONE undo entry" % label, steps == 1, steps)
    check("%s: it changed the model" % label, bool(UF.diff(fp0, fp1)), "nothing changed")
    FreeCADGui.Selection.clearSelection()
    activate(doc)
    FreeCADGui.runCommand("Std_Undo", 0)
    undo_diff = UF.diff(fp0, UF.fingerprint(doc))
    check("%s: the Undo button gives the state back" % label, not undo_diff, undo_diff)
    activate(doc)
    FreeCADGui.runCommand("Std_Redo", 0)
    redo_diff = UF.diff(fp1, UF.fingerprint(doc))
    check("%s: the Redo button takes it forward again" % label, not redo_diff, redo_diff)
    check("%s: nothing invalid%s" % (label, " after the command" if damaged else ""), not fp1["invalid"] and (damaged or not UF.fingerprint(doc)["invalid"]), fp1["invalid"])


def new_doc(tag):
    doc = FreeCAD.newDocument("APD_SCN_menu_" + tag)
    doc.UndoMode = 1
    activate(doc)
    return doc


try:
    doc = new_doc("plane")
    run("Create a Plane", doc, [], "airPlaneDesignPlane")
    plane = next(o for o in doc.Objects if o.TypeId == "App::DocumentObjectGroupPython")
    run("Create/Add a wing (plane selected)", doc, [plane], "airPlaneDesignWing")
    run("New elliptic wing (plane selected)", doc, [plane], "airPlaneDesignEllipticWing")
    check("the plane lists both wings", len(list(plane.Wings)) == 2, [w.Name for w in plane.Wings])
    FreeCAD.closeDocument(doc.Name)

    doc = new_doc("wing")
    made = A.create_wing({"rows": ROWS}, document=doc.Name)
    doc.recompute()
    wing = doc.getObject(made["wing"])
    run("Create/Add a wing panel (wing selected)", doc, [wing], "airPlaneDesignWingPanel")
    run("Insert a panel (panel selected)", doc, [list(wing.WingPanels)[1]], "airPlaneDesignSplitPanel")
    wing.PathSketch.deleteAllGeometry()  # damage the wing
    doc.recompute()
    run("Rebuild wing path and edges (wing selected)", doc, [wing], "airPlaneDesignRebuildSketches", damaged=True)
    FreeCAD.closeDocument(doc.Name)

    legacy = FreeCAD.openDocument(os.path.join(ROOT, "examples", "HawkerTempest.FCStd"))
    legacy.UndoMode = 1
    old = next(o for o in legacy.Objects if "WingPanels" in o.PropertiesList and o.Label == "Wing")
    run("Convert wing to single sketches (HawkerTempest wing selected)", legacy, [old], "airPlaneDesignConvertWing")
    FreeCAD.closeDocument(legacy.Name)
except Exception:  # noqa: BLE001
    import traceback

    check("the scenario runs to its end", False, traceback.format_exc())

print("RESULT " + json.dumps(results))
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
