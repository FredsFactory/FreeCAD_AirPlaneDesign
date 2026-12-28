"""Run with ``freecadcmd`` (separate process). Roadmap step 8.1.4 (first part): every menu command that writes is ONE undo step.

The spike (``docs/SPIKE_8.1.4_UNDO.md``) found that *Insert a panel* left no undo entry, and the other command modules had no transaction
either. Each command now does its work in a function that runs inside ``undoStep`` (``airplanedesign/undo.py``); this test calls those
functions on real documents and checks, with fingerprints of the whole document:

* exactly ONE undo entry, the model really changed;
* ONE Undo gives the state back (objects, ribs, panels, sketches, links, shapes) and ONE Redo takes it forward again, nothing invalid;
* a command that fails (a refused count, a wing that cannot take a panel) leaves no entry and changes nothing;
* a command made of two (*New elliptic wing* = create a wing + planform) is still one entry (steps do not nest in FreeCAD, ours join).

The dialogs and the selection of the commands (``Activated``) need an interface; the real-GUI check runs them. Prints ``ALL OK``."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import undo_fingerprint as UF
from airplanedesign import automation as A
from airplanedesign.modules.airPlaneNacelle import nacelleCommand  # noqa: F401  (imports cleanly without an interface)
from airplanedesign.modules.airPlanePlane import planeCommand as PC
from airplanedesign.modules.airPlaneWing import panelRibs as PR
from airplanedesign.modules.airPlaneWing import panelSplit as PS
from airplanedesign.modules.airPlaneWing import planform as PF
from airplanedesign.modules.airPlaneWing import wingCommand as WC
from airplanedesign.modules.airPlaneWing import wingConvert as CV
from airplanedesign.modules.airPlaneWing import wingRepair as WR
from airplanedesign.modules.airPlaneWing import wpanelCommand as WPC

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
    {"span": 200, "root_chord": 150, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
]


def fresh(tag, wing=True):
    doc = FreeCAD.newDocument("APD_MU_" + tag)
    doc.UndoMode = 1
    FreeCAD.setActiveDocument(doc.Name)
    made = A.create_wing({"rows": ROWS}, document=doc.Name) if wing else None
    doc.recompute()
    return doc, (doc.getObject(made["wing"]) if made else None)


def one_step(label, doc, action, expect_change=True, damaged=False):
    """Run ``action`` and check: one undo entry, a real change, one Undo and one Redo restore the states. ``damaged``: the state before is a
    deliberately broken wing, whose panel is flagged Invalid (a transient flag, not model data): it is left out of the comparison with the state
    before, and the state AFTER the command must be valid."""
    fp0, n0 = UF.fingerprint(doc), doc.UndoCount
    if damaged:
        fp0 = dict(fp0, invalid=[])
    result = action()
    fp1 = UF.fingerprint(doc)
    steps = doc.UndoCount - n0
    check("%s: ONE undo entry" % label, steps == 1, steps)
    check("%s: it changed the model" % label, bool(UF.diff(fp0, fp1)) or not expect_change, "nothing changed")
    doc.undo()
    undo_diff = UF.diff(fp0, UF.fingerprint(doc))
    check("%s: one Undo gives the state back" % label, not undo_diff, undo_diff)
    doc.redo()
    redo_diff = UF.diff(fp1, UF.fingerprint(doc))
    check("%s: one Redo takes it forward again" % label, not redo_diff, redo_diff)
    check("%s: nothing invalid%s" % (label, " after the command" if damaged else ""), not fp1["invalid"] and (damaged or not UF.fingerprint(doc)["invalid"]), fp1["invalid"])
    return result


def panels_of(doc, wing):
    return list(doc.getObject(wing.Name).WingPanels)


# ------------------------------------------------------------------------------------------------ commands on a wing
doc, wing = fresh("insert")
new = one_step("Insert a panel", doc, lambda: PS.insertPanel(panels_of(doc, wing)[1]))
check("Insert a panel: the wing has 4 panels", len(panels_of(doc, wing)) == 4)
FreeCAD.closeDocument(doc.Name)

doc, wing = fresh("ribs")
one_step("Ribs per section (3 on every panel)", doc, lambda: PR.applyRibsPerSection(panels_of(doc, wing), 3))
FreeCAD.closeDocument(doc.Name)

doc, wing = fresh("planform")
one_step("Planform shape (elliptic, 2 ribs)", doc, lambda: PF.changePlanform(doc.getObject(wing.Name), "elliptic", 2))
FreeCAD.closeDocument(doc.Name)

doc, wing = fresh("addpanel")
one_step("Add a wing panel", doc, lambda: WPC.addPanel(doc.getObject(wing.Name)))
check("Add a wing panel: the wing has 4 panels", len(panels_of(doc, wing)) == 4)
FreeCAD.closeDocument(doc.Name)

doc, wing = fresh("repair")
doc.getObject(wing.Name).PathSketch.deleteAllGeometry()  # damage the wing, the way the repair tests do
doc.recompute()
one_step("Rebuild wing path and edges", doc, lambda: WR.repairWing(doc.getObject(wing.Name)), damaged=True)
FreeCAD.closeDocument(doc.Name)

# ------------------------------------------------------------------------------------------------ an older wing: convert
legacy = FreeCAD.openDocument(os.path.join(ROOT, "examples", "HawkerTempest.FCStd"))
legacy.UndoMode = 1
old = next(o for o in legacy.Objects if "WingPanels" in o.PropertiesList and o.Label == "Wing")
FreeCAD.setActiveDocument(legacy.Name)
one_step("Convert wing to single sketches (HawkerTempest)", legacy, lambda: CV.convertWing(legacy.getObject(old.Name)))
FreeCAD.closeDocument(legacy.Name)

# ------------------------------------------------------------------------------------------------ creation commands
doc, _none = fresh("create", wing=False)
plane = one_step("Create a plane", doc, lambda: PC.createPlane(doc))
check("Create a plane: it is an object of the document", doc.getObject(plane.Name) is not None)
base = doc.getObject(plane.Name)
wing = one_step("Create a wing on the plane", doc, lambda: WC.createWing(base))
from airplanedesign.modules.airPlaneWing import wingFrame as WFR

check("Create a wing: the plane lists it and its group holds its FRAME (the wing is in a container of its own, at the identity)", [w.Name for w in doc.getObject(plane.Name).Wings] == [wing.Name] and WFR.frameOf(wing) is not None and WFR.frameOf(wing).Name in [g.Name for g in doc.getObject(plane.Name).Group] and wing.Name not in [g.Name for g in doc.getObject(plane.Name).Group] and WFR.frameOf(wing).Placement.Base.Length < 1e-9,
      ([w.Name for w in doc.getObject(plane.Name).Wings], [g.Name for g in doc.getObject(plane.Name).Group]))
lone = one_step("Create a wing on no plane", doc, lambda: WC.createWing(None))
check("a wing made by the menu or the toolbar is in a frame of its own whatever it hangs on (here nothing): a container at the identity, the wing did not move", WFR.frameOf(lone) is not None and WFR.frameOf(lone).Placement.Base.Length < 1e-9 and WFR.frameOf(lone).Placement.Rotation.Angle < 1e-9 and WFR.frameOf(lone).Label.endswith(lone.Label) or "frame" in WFR.frameOf(lone).Label.lower(), WFR.frameOf(lone))
bare = WC.createWing(None, frame=False)
check("createWing(frame=False) still gives a wing without a frame (the API for scripts)", WFR.frameOf(bare) is None)
check("Create a wing: it has a panel and ribs", len(list(wing.WingPanels)) == 1 and len(list(wing.WingPanels)[0].Ribs) >= 2)
elliptic = one_step("New elliptic wing (a wing + a planform = still one step)", doc, lambda: PF.newEllipticWing(doc.getObject(plane.Name)))
check("New elliptic wing: two wings on the plane now", len(list(doc.getObject(plane.Name).Wings)) == 2)
FreeCAD.closeDocument(doc.Name)

doc, _none = fresh("bare", wing=False)
one_step("Create a wing with nothing selected", doc, lambda: WC.createWing(None))
FreeCAD.closeDocument(doc.Name)

# ------------------------------------------------------------------------------------------------ a failing command leaves nothing
doc, wing = fresh("fail")
fp0, n0 = UF.fingerprint(doc), doc.UndoCount
try:
    PR.applyRibsPerSection(panels_of(doc, wing), 10 ** 6)  # over the maximum: refused
    raised = None
except PR.RibsError as exc:
    raised = exc
check("a refused count raises RibsError", raised is not None)
check("and leaves no undo entry and no change", doc.UndoCount == n0 and not UF.diff(fp0, UF.fingerprint(doc)), (doc.UndoCount - n0, UF.diff(fp0, UF.fingerprint(doc))))
try:
    PR.applyRibsPerSection([], 2)
    raised = None
except PR.RibsError as exc:
    raised = exc
check("no panel selected: refused, no entry", raised is not None and doc.UndoCount == n0)

# an error inside the step takes back the first writes
n1 = doc.UndoCount
fp1 = UF.fingerprint(doc)
try:
    from airplanedesign.undo import undoStep

    with undoStep(doc, "will fail"):
        panels_of(doc, wing)[1].IntermediateRibs = 4
        raise RuntimeError("the command failed after its first write")
except RuntimeError:
    pass
check("a failure after a first write: aborted, no entry, the write is taken back", doc.UndoCount == n1 and not UF.diff(fp1, UF.fingerprint(doc)), (doc.UndoCount - n1, UF.diff(fp1, UF.fingerprint(doc))))

# a wing that cannot take a panel: refused before anything is written
legacy = FreeCAD.openDocument(os.path.join(ROOT, "examples", "HawkerTempest.FCStd"))
legacy.UndoMode = 1
old = next(o for o in legacy.Objects if "WingPanels" in o.PropertiesList and o.Label == "Wing")
n2 = legacy.UndoCount
try:
    WPC.addPanel(old)
    raised = None
except WPC.PanelError as exc:
    raised = exc
check("an older wing cannot take a panel: PanelError, no entry", raised is not None and legacy.UndoCount == n2, raised)
FreeCAD.closeDocument(legacy.Name)
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
