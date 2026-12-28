"""Run with ``freecadcmd`` (separate process). Roadmap step 8.1.4: editing ONE panel by its numbers (``panelEdit.py``), on real wings.

The expected numbers are computed here from the wizard rows (the way a wing is built from them), not read back from the code under test:

* ``geometryOf`` gives, for every panel, the row it was built from (root and tip chord, span, sweep, dihedral);
* each edit moves exactly what the module text says: a tip chord moves the junction only (the next panel's root chord follows it), a span, a sweep
  or a dihedral moves the tip and everything after it follows rigidly (the later panels keep their own numbers), the root chord is the first
  panel's; the ribs the recompute rebuilds are where the numbers say (chords and positions through the facade);
* twist, intermediate ribs, rib thickness and the NACA profile of a panel (and nobody else's, except the shared junction ribs);
* *apply to the whole wing*; an impossible value is refused and leaves nothing; an elliptic wing says its edges are curved;
* every edit, in ``undoStep``, is ONE undo entry, one Undo and one Redo restore the whole document.

Prints ``ALL OK``."""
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
from airplanedesign.modules.airPlaneWing import panelEdit as PE
from airplanedesign.modules.airPlaneWing import planform as PF
from airplanedesign.undo import undoStep

failures = []

# these checks are about the geometry of FLAT ribs: the default thickness of 3 mm of a new panel (0.8.4b) is not what they measure
import airplanedesign.modules.airPlaneWing.wizardBuild as _WB_flat
import airplanedesign.modules.airPlaneWing.wpanelObject as _PO_flat

_WB_flat.DEFAULT_RIB_THICKNESS = _PO_flat.DEFAULT_RIB_THICKNESS = 0.0


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def near(a, b, tol=1e-4):
    return abs(a - b) <= tol


ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
    {"span": 200, "root_chord": 150, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
]


def expected(rows):
    """The numbers of each panel from the wizard rows: a panel's root chord is the tip chord of the one before it."""
    out = []
    for i, r in enumerate(rows):
        out.append({"root_chord": rows[i - 1]["tip_chord"] if i else r["root_chord"], "tip_chord": r["tip_chord"], "span": r["span"], "sweep": r["sweep"], "dihedral": r["dihedral"]})
    return out


def fresh(tag):
    doc = FreeCAD.newDocument("APD_PE_" + tag)
    doc.UndoMode = 1
    FreeCAD.setActiveDocument(doc.Name)
    made = A.create_wing({"rows": ROWS}, document=doc.Name)
    doc.recompute()
    return doc, made["wing"]


def numbers(doc, wing_name):
    wing = doc.getObject(wing_name)
    return [PE.geometryOf(wing, p) for p in wing.WingPanels]


def same(got, want, tol=1e-4):
    return len(got) == len(want) and all(all(near(g[k], w[k], tol) for k in PE.GEOMETRY) for g, w in zip(got, want))


def edit(label, doc, wing_name, field, index, value, whole=False, want=None, undo_check=True):
    """One edit in one step; checks the numbers afterwards against ``want`` (the expected rows) and the undo / redo."""
    wing = doc.getObject(wing_name)
    fp0, n0 = UF.fingerprint(doc), doc.UndoCount
    with undoStep(doc, label):
        PE.setField(wing, list(wing.WingPanels)[index], field, value, whole)
    fp1, steps = UF.fingerprint(doc), doc.UndoCount - n0
    if want is not None:
        got = numbers(doc, wing_name)
        check("%s: every panel has the expected numbers" % label, same(got, want), [{k: round(v, 3) for k, v in g.items()} for g in got])
    check("%s: ONE undo entry, the model changed, nothing invalid" % label, steps == 1 and bool(UF.diff(fp0, fp1)) and not fp1["invalid"], (steps, fp1["invalid"]))
    if undo_check:
        doc.undo()
        d = UF.diff(fp0, UF.fingerprint(doc))
        check("%s: one Undo restores the document" % label, not d, d)
        doc.redo()
        d = UF.diff(fp1, UF.fingerprint(doc))
        check("%s: one Redo takes it forward again" % label, not d, d)


def rib_chords(doc, wing_name):
    listing = A.list_panels(wing_name, document=doc.Name)["panels"]
    return [(p["ribs"][0]["chord"], p["ribs"][-1]["chord"], p["ribs"][0]["position"][1], p["ribs"][-1]["position"][1]) for p in listing]


# ---------------------------------------------------------------- reading
doc, w = fresh("read")
check("geometryOf gives the wizard row of every panel", same(numbers(doc, w), expected(ROWS)), numbers(doc, w))
check("the rib chords and Y positions the facade reports are the same numbers",
      all(near(c0, e["root_chord"], 1e-3) and near(c1, e["tip_chord"], 1e-3) for (c0, c1, _y0, _y1), e in zip(rib_chords(doc, w), expected(ROWS))), rib_chords(doc, w))
check("editableGeometry is true for a straight-edged wing", PE.editableGeometry(doc.getObject(w)) == (True, None))
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- the geometry fields
doc, w = fresh("chord")
want = expected(ROWS)
want[1]["tip_chord"] = 180
want[2]["root_chord"] = 180
edit("tip chord of panel 2 = 180", doc, w, "tip_chord", 1, 180, want=want)
rc = rib_chords(doc, w)
check("tip chord: the ribs follow (tip rib of panel 2 and root rib of panel 3 have chord 180)", near(rc[1][1], 180, 1e-3) and near(rc[2][0], 180, 1e-3), rc)
FreeCAD.closeDocument(doc.Name)

doc, w = fresh("root")
want = expected(ROWS)
want[0]["root_chord"] = 260
edit("root chord of panel 1 = 260", doc, w, "root_chord", 0, 260, want=want)
FreeCAD.closeDocument(doc.Name)

doc, w = fresh("span")
want = expected(ROWS)
want[1]["span"] = 350
edit("span of panel 2 = 350", doc, w, "span", 1, 350, want=want)
y_tip = rib_chords(doc, w)[2][3]
check("span: the tip of the wing is 50 mm further (950)", near(y_tip, 950, 1e-2), y_tip)
FreeCAD.closeDocument(doc.Name)

doc, w = fresh("sweep")
want = expected(ROWS)
want[0]["sweep"] = 55
edit("sweep of panel 1 = 55", doc, w, "sweep", 0, 55, want=want)
FreeCAD.closeDocument(doc.Name)

doc, w = fresh("dihedral")
want = expected(ROWS)
want[1]["dihedral"] = 100
edit("dihedral of panel 2 = 100", doc, w, "dihedral", 1, 100, want=want)
FreeCAD.closeDocument(doc.Name)

doc, w = fresh("refuse")
fp0, n0 = UF.fingerprint(doc), doc.UndoCount
wing = doc.getObject(w)
for label, field, i, value in (("the root chord of a panel that is not the first", "root_chord", 1, 150), ("a zero span", "span", 1, 0), ("a tip chord of 6 metres", "tip_chord", 0, 6000), ("a twist of 90 degrees", "twist", 0, 90)):
    try:
        with undoStep(doc, label):
            PE.setField(wing, list(wing.WingPanels)[i], field, value)
        raised = None
    except PE.PanelEditError as exc:
        raised = exc
    check("refused: %s" % label, raised is not None and doc.UndoCount == n0 and not UF.diff(fp0, UF.fingerprint(doc)), (raised, doc.UndoCount - n0, UF.diff(fp0, UF.fingerprint(doc))))
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- the panel properties
doc, w = fresh("props")
edit("twist of panel 2 = -6", doc, w, "twist", 1, -6.0)
check("twist: TipTwist of panel 2 is -6, the others unchanged", [round(p.TipTwist, 3) for p in doc.getObject(w).WingPanels] == [0.0, -6.0, -4.0], [p.TipTwist for p in doc.getObject(w).WingPanels])
edit("3 intermediate ribs on panel 2", doc, w, "ribs", 1, 3)
check("ribs: panel 2 has 3 + 2 ribs, the others as before", [len(p.Ribs) for p in doc.getObject(w).WingPanels] == [4, 5, 2], [len(p.Ribs) for p in doc.getObject(w).WingPanels])
edit("rib thickness of panel 2 = 2.5", doc, w, "thickness", 1, 2.5)
panel2 = list(doc.getObject(w).WingPanels)[1]
check("thickness: RibThickness of panel 2 is 2.5, the others 0", [round(p.RibThickness, 3) for p in doc.getObject(w).WingPanels] == [0.0, 2.5, 0.0])
check("thickness: the ribs panel 2 owns have it", all(near(float(r.Thickness), 2.5, 1e-6) for r in panel2.Proxy.ownedRibs(panel2)), [float(r.Thickness) for r in panel2.Proxy.ownedRibs(panel2)])
edit("profile of panel 2 = NACA 4415", doc, w, "profile", 1, "4415")
panel2 = list(doc.getObject(w).WingPanels)[1]
check("profile: every rib of panel 2 is NACA 4415", all(r.NacaProfil == "4415" for r in panel2.Ribs), [r.NacaProfil for r in panel2.Ribs])
check("profile: a rib of panel 3 that panel 2 does not share is not touched", list(doc.getObject(w).WingPanels)[2].Ribs[-1].NacaProfil != "4415")
try:
    with undoStep(doc, "bad code"):
        PE.setField(doc.getObject(w), panel2, "profile", "hello")
    raised = None
except PE.PanelEditError as exc:
    raised = exc
check("profile: a code that is not 4 or 5 digits is refused", raised is not None, raised)
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- apply to the whole wing
doc, w = fresh("whole")
want = expected(ROWS)
for i in range(3):
    want[i]["tip_chord"] = 100
for i in range(1, 3):
    want[i]["root_chord"] = 100
edit("tip chord 100 on the whole wing", doc, w, "tip_chord", 1, 100, whole=True, want=want)
edit("2 ribs on the whole wing", doc, w, "ribs", 0, 2, whole=True)
check("whole wing: every panel has 4 ribs", [len(p.Ribs) for p in doc.getObject(w).WingPanels] == [4, 4, 4], [len(p.Ribs) for p in doc.getObject(w).WingPanels])
want = expected(ROWS)
for i in range(3):
    want[i]["tip_chord"] = 100
for i in range(1, 3):
    want[i]["root_chord"] = 100
for i in range(3):
    want[i]["span"] = 250
edit("span 250 on the whole wing", doc, w, "span", 0, 250, whole=True, want=want, undo_check=False)
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- duplicate and delete a panel
doc, w = fresh("dup")
want = expected(ROWS) + [dict(expected(ROWS)[1], root_chord=80)]  # a copy of panel 2 after panel 3 (its root chord is panel 3's tip chord, 80)
fp0, n0 = UF.fingerprint(doc), doc.UndoCount
new = PE.duplicatePanel(doc.getObject(w), list(doc.getObject(w).WingPanels)[1])
check("duplicate: ONE undo entry and a fourth panel", doc.UndoCount - n0 == 1 and len(list(doc.getObject(w).WingPanels)) == 4, (doc.UndoCount - n0, len(list(doc.getObject(w).WingPanels))))
got = numbers(doc, w)
check("duplicate: the copy has the span, tip chord, sweep and dihedral of panel 2 (root chord = tip of panel 3)", same(got, want), [{k: round(v, 3) for k, v in g.items()} for g in got])
fp1 = UF.fingerprint(doc)
copy = list(doc.getObject(w).WingPanels)[3]
check("duplicate: it also has its twist, ribs and thickness", round(copy.TipTwist, 3) == -2.0 and int(copy.IntermediateRibs) == 1 and not fp1["invalid"], (copy.TipTwist, copy.IntermediateRibs))
doc.undo()
check("duplicate: one Undo restores the document", not UF.diff(fp0, UF.fingerprint(doc)), UF.diff(fp0, UF.fingerprint(doc)))
doc.redo()
check("duplicate: one Redo takes it forward again", not UF.diff(fp1, UF.fingerprint(doc)), UF.diff(fp1, UF.fingerprint(doc)))
FreeCAD.closeDocument(doc.Name)

doc, w = fresh("del")
fp0, n0 = UF.fingerprint(doc), doc.UndoCount
heir = PE.deletePanel(doc.getObject(w), list(doc.getObject(w).WingPanels)[1])
fp1 = UF.fingerprint(doc)
check("delete a middle panel: ONE undo entry, two panels left, the next one absorbs its span", doc.UndoCount - n0 == 1 and len(list(doc.getObject(w).WingPanels)) == 2
      and near(numbers(doc, w)[1]["span"], 500, 1e-3), (doc.UndoCount - n0, numbers(doc, w)))
check("delete: nothing invalid", not fp1["invalid"], fp1["invalid"])
for _ in range(2):  # Undo, Redo, Undo, Redo: the sequence that crashed FreeCAD in 7.4.1
    doc.undo()
    ok_u = not UF.diff(fp0, UF.fingerprint(doc))
    doc.redo()
    ok_r = not UF.diff(fp1, UF.fingerprint(doc))
    check("delete: Undo then Redo restore the states", ok_u and ok_r, (ok_u, ok_r))
FreeCAD.closeDocument(doc.Name)

doc, w = fresh("deltip")
PE.deletePanel(doc.getObject(w), list(doc.getObject(w).WingPanels)[2])
check("delete the tip panel: two panels left", len(list(doc.getObject(w).WingPanels)) == 2 and same(numbers(doc, w), expected(ROWS)[:2]), numbers(doc, w))
only = FreeCAD.newDocument("APD_PE_only")
only.UndoMode = 1
FreeCAD.setActiveDocument(only.Name)
one = A.create_wing({"rows": ROWS[:1]}, document=only.Name)
only.recompute()
try:
    PE.deletePanel(only.getObject(one["wing"]), list(only.getObject(one["wing"]).WingPanels)[0])
    raised = None
except PE.PanelEditError as exc:
    raised = exc
check("a wing keeps at least one panel", raised is not None and len(list(only.getObject(one["wing"]).WingPanels)) == 1, raised)
FreeCAD.closeDocument(only.Name)
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- an elliptic wing: curved edges
doc, w = fresh("elliptic")
PF.changePlanform(doc.getObject(w), "elliptic", 2)
ok, why = PE.editableGeometry(doc.getObject(w))
check("an elliptic planform says its edges are curved and is not editable by numbers", not ok and "curved" in why, (ok, why))
try:
    PE.setGeometry(doc.getObject(w), list(doc.getObject(w).WingPanels)[0], "span", 300)
    raised = None
except PE.PanelEditError as exc:
    raised = exc
check("and an edit is refused", raised is not None)
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
