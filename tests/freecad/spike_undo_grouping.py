"""Spike 8.1.4 — can one edit of a wing panel be ONE undo step? (throw-away measurement, not part of the test suite)

Run it in ``freecadcmd`` (``freecadcmd tests/freecad/spike_undo_grouping.py``) or inside a FreeCAD with its interface through the MCP
bridge (``exec(compile(open(path).read(), path, "exec"), {"__name__": "spike"})``): it only creates and closes documents named
``APD_SPK*``. Prints ``SPK`` lines (the measurements) and ``ALL OK`` / ``FAILED`` for the expectations it states.

The question: the per-panel editor of 8.1.4 changes a panel by its properties (``IntermediateRibs``, ``TipTwist``, ``RibThickness``) or by
the geometry (the segments of the path, leading-edge and trailing-edge sketches), and the ribs are then **deleted and recreated during the
recompute**. Does ``openTransaction`` ... ``commitTransaction`` around the edit make a single Undo give back *everything* (objects, links,
placements, sketch points, shapes), and a single Redo take it forward again? Also: many steps of a live preview in ONE transaction, an
abort (cancel of the preview), a chain of edits, a panel inserted and a panel deleted, and what happens WITHOUT a transaction.

Every state is compared as a *fingerprint* (names of all objects, per rib chord / placement / thickness, per panel its rib list and
parameters, sketch points, bounding boxes and areas of the shapes), never by eye; after an Undo the objects are fetched again by name
because Undo may recreate them (a Python handle to a deleted object is dead)."""
import json
import os
import sys
import time

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:  # exec() from the MCP bridge: no __file__
    pass
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from airplanedesign import automation as A
from airplanedesign.modules.airPlaneWing import panelSplit as PS

V = FreeCAD.Vector
ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
    {"span": 200, "root_chord": 150, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
]
results, failures = [], []


def measure(case, **values):
    results.append(dict(case=case, **values))
    print("SPK " + json.dumps(dict(case=case, **values), default=str), flush=True)


def expect(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def r3(v):
    return round(float(v), 3)


def fingerprint(doc):
    """Everything an Undo must give back, as plain data comparable with ``==``."""
    fp = {"objects": sorted(o.Name for o in doc.Objects), "invalid": sorted(o.Name for o in doc.Objects if "Invalid" in o.State), "ribs": {}, "panels": {}, "sketches": {}, "shapes": {}}
    for o in doc.Objects:
        props = o.PropertiesList
        if "Chord" in props and "Placement" in props and "Thickness" in props:
            fp["ribs"][o.Name] = [r3(o.Chord), [r3(v) for v in o.Placement.Base], r3(o.Placement.Rotation.Angle), r3(o.Thickness)]
        elif "Hullcurves" in props and "Ribs" in props:
            prev = getattr(o, "PreviousPanel", None)
            fp["panels"][o.Name] = [[r.Name for r in o.Ribs], int(o.IntermediateRibs), r3(o.TipTwist), r3(o.RibThickness), int(getattr(o, "Segment", -1)), prev.Name if prev else None]
        if o.TypeId == "Sketcher::SketchObject":
            fp["sketches"][o.Name] = [[r3(v) for v in (g.StartPoint.x, g.StartPoint.y, g.EndPoint.x, g.EndPoint.y)] for g in o.Geometry if hasattr(g, "StartPoint")]
        if o.isDerivedFrom("Part::Feature") and getattr(o, "Shape", None) is not None and not o.Shape.isNull() and ("Hullcurves" in props or "WingPanels" in props):
            b = o.Shape.BoundBox
            fp["shapes"][o.Name] = [float(v) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax, o.Shape.Area)]
    return fp


def diff(a, b):
    """The parts / keys whose content differs, readable."""
    out = []
    for part in a:
        if part == "shapes":
            # A shape read back by Undo / Redo in the interface comes from its stored BREP: its bounding box moves by up to ~0.03 mm (the box of
            # a surface is taken from its poles), its AREA does not. So the area is the strict signal (1e-5 relative), the box a loose one (0.1 mm).
            keys = sorted(set(a[part]) | set(b[part]))
            out += ["shapes.%s" % k for k in keys if k not in a[part] or k not in b[part]
                    or any(abs(u - v) > 0.1 for u, v in zip(a[part][k][:6], b[part][k][:6])) or abs(a[part][k][6] - b[part][k][6]) > 1e-5 * max(a[part][k][6], 1.0)]
        elif a[part] != b[part]:
            if isinstance(a[part], dict):
                keys = sorted(set(a[part]) | set(b[part]))
                out += ["%s.%s" % (part, k) for k in keys if a[part].get(k) != b[part].get(k)]
            else:
                out.append("%s: %s vs %s" % (part, [x for x in a[part] if x not in b[part]][:4], [x for x in b[part] if x not in a[part]][:4]))
    return out[:8]


def undo(doc):
    """What the Undo button does. With an interface: the ``Std_Undo`` command on the active document (view providers replay too);
    without: the App document."""
    if FreeCAD.GuiUp:
        FreeCADGui.setActiveDocument(doc.Name)
        FreeCADGui.runCommand("Std_Undo", 0)
    else:
        doc.undo()


def redo(doc):
    if FreeCAD.GuiUp:
        FreeCADGui.setActiveDocument(doc.Name)
        FreeCADGui.runCommand("Std_Redo", 0)
    else:
        doc.redo()


def build(tag):
    doc = FreeCAD.newDocument("APD_SPK_" + tag)
    doc.UndoMode = 1
    made = A.create_wing({"rows": ROWS}, document=doc.Name)
    doc.recompute()
    return doc, made["wing"]


def wingOf(doc, name):
    return doc.getObject(name)


def panelAt(doc, name, i):
    return list(doc.getObject(name).WingPanels)[i]


# ------------------------------------------------------------------------------------------------ the edits
def e_ribs(doc, w):
    panelAt(doc, w, 1).IntermediateRibs = 3


def e_twist(doc, w):
    panelAt(doc, w, 1).TipTwist = -5.0


def e_thickness(doc, w):
    panelAt(doc, w, 1).RibThickness = 2.5


def _move(sketch, index, dx, dy):
    g = sketch.Geometry[index]
    sketch.moveGeometry(index, 2, V(g.EndPoint.x + dx, g.EndPoint.y + dy, 0))


def e_tip_chord(doc, w, dx=20):
    _move(wingOf(doc, w).TrailingEdgeSketch, 1, dx, 0)


def e_span(doc, w):
    wing = wingOf(doc, w)
    _move(wing.PathSketch, 1, 50, 0)  # the path runs along X: its X is the span
    _move(wing.LeadingEdgeSketch, 1, 0, 50)  # the edges run along Y
    _move(wing.TrailingEdgeSketch, 1, 0, 50)


def e_dihedral(doc, w):
    _move(wingOf(doc, w).PathSketch, 1, 0, 20)


def e_combined(doc, w):
    e_tip_chord(doc, w)
    e_twist(doc, w)
    e_ribs(doc, w)


# ------------------------------------------------------------------------------------------------ measuring one edit
def one_step(case, tag, edit):
    """Edit inside ONE transaction, then Undo once and Redo once, comparing fingerprints."""
    doc, w = build(tag)
    fp0 = fingerprint(doc)
    n0 = doc.UndoCount
    t = time.time()
    doc.openTransaction(case)
    edit(doc, w)
    doc.recompute()
    doc.commitTransaction()
    dt = round(time.time() - t, 3)
    fp1 = fingerprint(doc)
    steps = doc.UndoCount - n0
    changed = diff(fp0, fp1)
    undo(doc)
    fpu = fingerprint(doc)
    undo_diff = diff(fp0, fpu)
    redo(doc)
    fpr = fingerprint(doc)
    redo_diff = diff(fp1, fpr)
    measure(case, undo_entries=steps, edit_changed=len(changed), edit_seconds=dt, undo_restores=not undo_diff, undo_diff=undo_diff, redo_restores=not redo_diff, redo_diff=redo_diff, invalid_after=fp1["invalid"], invalid_after_undo=fpu["invalid"], invalid_after_redo=fpr["invalid"])
    expect("%s: the edit changed something" % case, bool(changed), "nothing changed: the edit did not reach the model")
    expect("%s: ONE undo entry" % case, steps == 1, steps)
    expect("%s: one Undo gives the state back (objects, ribs, panels, sketches, shapes)" % case, not undo_diff, undo_diff)
    expect("%s: one Redo takes it forward again" % case, not redo_diff, redo_diff)
    expect("%s: nothing invalid at any point" % case, not fp1["invalid"] and not fpu["invalid"] and not fpr["invalid"], (fp1["invalid"], fpu["invalid"], fpr["invalid"]))
    FreeCAD.closeDocument(doc.Name)
    return steps


for case, tag, edit in (
    ("intermediate ribs 1 -> 3", "ribs", e_ribs),
    ("tip twist -2 -> -5", "twist", e_twist),
    ("rib thickness 0 -> 2.5", "thick", e_thickness),
    ("tip chord +20 (trailing-edge point)", "chord", e_tip_chord),
    ("span +50 (path, leading and trailing edge)", "span", e_span),
    ("dihedral +20 (path point)", "dih", e_dihedral),
    ("three edits in one transaction", "combo", e_combined),
):
    one_step(case, tag, edit)

# ------------------------------------------------------------------------------------------------ a live preview: many steps, ONE entry
doc, w = build("preview")
fp0 = fingerprint(doc)
n0 = doc.UndoCount
doc.openTransaction("preview")
times = []
for i in range(1, 9):
    t = time.time()
    _move(wingOf(doc, w).TrailingEdgeSketch, 1, 5 if i % 2 else -3, 0)
    doc.recompute()
    times.append(round(time.time() - t, 3))
doc.commitTransaction()
steps = doc.UndoCount - n0
undo(doc)
undo_diff = diff(fp0, fingerprint(doc))
measure("live preview: 8 changes + recomputes in one transaction", undo_entries=steps, seconds_per_step=times, undo_restores=not undo_diff, undo_diff=undo_diff)
expect("preview: 8 recomputes inside one transaction are ONE undo entry", steps == 1, steps)
expect("preview: that one Undo gives back the state from before the first step", not undo_diff, undo_diff)
expect("preview: a recompute is fast enough to follow a drag (< 0.5 s per step on a 3-panel wing)", max(times) < 0.5, times)
FreeCAD.closeDocument(doc.Name)

# ------------------------------------------------------------------------------------------------ cancelling the preview
doc, w = build("abort")
fp0 = fingerprint(doc)
n0 = doc.UndoCount
doc.openTransaction("cancelled")
e_span(doc, w)
e_ribs(doc, w)
doc.recompute()
changed = diff(fp0, fingerprint(doc))
doc.abortTransaction()
fpa = fingerprint(doc)
abort_diff = diff(fp0, fpa)
measure("abort: edit, recompute, abortTransaction", changed_before_abort=len(changed), undo_entries=doc.UndoCount - n0, abort_restores=not abort_diff, abort_diff=abort_diff, invalid=fpa["invalid"])
expect("abort: the edit had changed the model", bool(changed))
expect("abort: abortTransaction gives the state back and leaves no undo entry", not abort_diff and doc.UndoCount == n0, (abort_diff, doc.UndoCount - n0))
FreeCAD.closeDocument(doc.Name)

# ------------------------------------------------------------------------------------------------ an edit that raises half way
doc, w = build("raise")
fp0 = fingerprint(doc)
n0 = doc.UndoCount
doc.openTransaction("raises")
try:
    e_tip_chord(doc, w)
    doc.recompute()
    raise RuntimeError("the editor failed after the first write")
except RuntimeError:
    doc.abortTransaction()
fpx = fingerprint(doc)
measure("an edit that raises after a first write, aborted", restored=not diff(fp0, fpx), undo_entries=doc.UndoCount - n0)
expect("a failure half way: abortTransaction restores the first write too", not diff(fp0, fpx) and doc.UndoCount == n0, diff(fp0, fpx))
FreeCAD.closeDocument(doc.Name)

# ------------------------------------------------------------------------------------------------ a chain of edits, Undo all, Redo all
doc, w = build("chain")
states = [fingerprint(doc)]
for label, edit in (("ribs", e_ribs), ("tip chord", e_tip_chord), ("span", e_span), ("twist", e_twist)):
    doc.openTransaction(label)
    edit(doc, w)
    doc.recompute()
    doc.commitTransaction()
    states.append(fingerprint(doc))
ok_down, ok_up = [], []
for i in range(len(states) - 1, 0, -1):
    undo(doc)
    ok_down.append(not diff(states[i - 1], fingerprint(doc)))
for i in range(1, len(states)):
    redo(doc)
    ok_up.append(not diff(states[i], fingerprint(doc)))
measure("chain of 4 edits: Undo x4 then Redo x4", every_undo_restores=ok_down, every_redo_restores=ok_up)
expect("chain: each of the 4 Undo gives back the previous state", all(ok_down), ok_down)
expect("chain: each of the 4 Redo gives back the next state", all(ok_up), ok_up)
undo(doc)
undo(doc)
doc.openTransaction("new branch")
e_dihedral(doc, w)
doc.recompute()
doc.commitTransaction()
measure("after 2 Undo, a new edit", redo_count=doc.RedoCount, undo_count=doc.UndoCount)
expect("chain: a new edit after an Undo clears the Redo stack", doc.RedoCount == 0, doc.RedoCount)
FreeCAD.closeDocument(doc.Name)

# ------------------------------------------------------------------------------------------------ insert a panel: with and without a transaction
doc, w = build("split")
n0 = doc.UndoCount
PS.splitPanel(panelAt(doc, w, 1))
doc.recompute()
measure("insert a panel WITHOUT a transaction (what the menu command does today)", undo_entries=doc.UndoCount - n0, panels_after=len(list(wingOf(doc, w).WingPanels)))
FreeCAD.closeDocument(doc.Name)

doc, w = build("split2")
fp0 = fingerprint(doc)
n0 = doc.UndoCount
doc.openTransaction("Insert a panel")
PS.splitPanel(panelAt(doc, w, 1))
doc.recompute()
doc.commitTransaction()
steps = doc.UndoCount - n0
fp1 = fingerprint(doc)
undo(doc)
undo_diff = diff(fp0, fingerprint(doc))
redo(doc)
redo_diff = diff(fp1, fingerprint(doc))
measure("insert a panel inside a transaction", undo_entries=steps, undo_restores=not undo_diff, undo_diff=undo_diff, redo_restores=not redo_diff, redo_diff=redo_diff, panels=len(fp1["panels"]))
expect("insert: ONE undo entry, Undo and Redo give the state back", steps == 1 and not undo_diff and not redo_diff, (steps, undo_diff, redo_diff))
FreeCAD.closeDocument(doc.Name)

# ------------------------------------------------------------------------------------------------ delete a middle panel (what the view provider does)
doc, w = build("delete")
fp0 = fingerprint(doc)
n0 = doc.UndoCount
doc.openTransaction("Delete a panel")
panel = panelAt(doc, w, 1)
okp = panel.Proxy.prepareRemoval(panel)
doc.removeObject(panel.Name)
doc.recompute()
doc.commitTransaction()
steps = doc.UndoCount - n0
fp1 = fingerprint(doc)
seq = []
for _ in range(3):  # the scenario that crashed the GUI in 7.4.1: Undo, Redo, Undo, Redo, Undo
    undo(doc)
    seq.append(("undo", not diff(fp0, fingerprint(doc))))
    redo(doc)
    seq.append(("redo", not diff(fp1, fingerprint(doc))))
measure("delete a middle panel in one transaction, then Undo / Redo x3", prepared=okp, undo_entries=steps, sequence=seq, panels_after=len(fp1["panels"]))
expect("delete: ONE undo entry and every Undo / Redo of the sequence restores the state", steps == 1 and all(ok for _k, ok in seq), (steps, seq))
FreeCAD.closeDocument(doc.Name)

# ------------------------------------------------------------------------------------------------ without a transaction: nothing to undo
doc, w = build("none")
n0 = doc.UndoCount
e_ribs(doc, w)
doc.recompute()
measure("the same edit WITHOUT a transaction (script)", undo_entries=doc.UndoCount - n0)
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
if "__file__" in globals():
    sys.exit(0 if not failures else 1)
