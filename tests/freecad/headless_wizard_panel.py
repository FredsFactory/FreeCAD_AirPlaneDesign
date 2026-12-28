"""Run with ``freecadcmd`` (separate process). Roadmap step 8.1.7: the wizard and the Wing panel share ONE panel model.

* **parity**: a table of rows -> the wing the wizard builds -> ``panelEdit.rowsOf`` gives the same rows back (every number, the rib thickness
  too); the rows of a wing build the same wing again (a round trip);
* **an edit in the panel is an edit of the table**: after the Wing panel changed a span, ``rowsOf`` shows it and a new wing built by the wizard from
  those rows has the same panels and the same ribs (chords and positions) as the edited one;
* the wizard creates the wing as ONE undo step (``createFromSpec``), hung on a plane when there is one; a wrong table leaves nothing;
* the table of the wizard has the *Rib thickness* column (per panel, like in the panel); an empty cell means flat profiles; an elliptic wing says its
  edges are curved;
* the dialog fills its table from the selected wing (*From the selected wing*), what it shows creates the same wing.

Offscreen Qt for the dialog. Prints ``ALL OK``."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
import locale

locale.setlocale(locale.LC_NUMERIC, "C")

import undo_fingerprint as UF
import airplanedesign.modules.airPlaneWing.airPlaneWingWizard as WZ
import airplanedesign.modules.airPlaneWing.panelEdit as PE
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
import airplanedesign.modules.airPlaneWing.wizardDialog as WD
from airplanedesign import automation as A
from airplanedesign.modules.airPlanePlane import planeCommand as PC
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


KEYS = ("span", "root_chord", "tip_chord", "sweep", "dihedral", "twist", "ribs", "rib_thickness")

EXAMPLE = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2, "rib_thickness": 0},
    {"span": 300, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1, "rib_thickness": 2.5},
    {"span": 200, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0, "rib_thickness": 0}]
SETS = {
    "the example (3 panels, ribs 2 / 1 / 0, thickness 0 / 2.5 / 0)": EXAMPLE,
    "one panel": [{"span": 500, "root_chord": 300, "tip_chord": 120, "sweep": 60, "dihedral": 10, "twist": -1.5, "ribs": 3, "rib_thickness": 1.2}],
    "four panels, a negative sweep, a washin, a thick last panel": [
        {"span": 250, "root_chord": 180, "tip_chord": 170, "sweep": -10, "dihedral": 5, "twist": 1.0, "ribs": 1, "rib_thickness": 0},
        {"span": 250, "tip_chord": 150, "sweep": 20, "dihedral": 15, "twist": 0, "ribs": 1, "rib_thickness": 0},
        {"span": 250, "tip_chord": 120, "sweep": 30, "dihedral": 25, "twist": -2.0, "ribs": 0, "rib_thickness": 0},
        {"span": 250, "tip_chord": 60, "sweep": 40, "dihedral": 40, "twist": -3.0, "ribs": 2, "rib_thickness": 3.0}],
}


def show(rows):
    return [{k: round(float(r[k]), 3) for k in KEYS} for r in rows]


def near(a, b, tol=1e-3):
    return abs(a - b) <= tol


def same_rows(got, want, tol=1e-3):
    return len(got) == len(want) and all(all(near(float(g[k]), float(w[k]), tol) for k in KEYS) for g, w in zip(got, want))


def fresh(tag):
    doc = FreeCAD.newDocument("APD_WP_" + tag)
    doc.UndoMode = 1
    FreeCAD.setActiveDocument(doc.Name)
    return doc


def build(doc, rows):
    made = A.create_wing({"rows": rows}, document=doc.Name)
    doc.recompute()
    return doc.getObject(made["wing"])


def ribs_of(doc, wing):
    return [[(r["chord"], r["position"][1], r["position"][2]) for r in p["ribs"]] for p in A.list_panels(wing.Name, document=doc.Name)["panels"]]


def same_ribs(doc, a, b, tol=1e-2):
    pa, pb = ribs_of(doc, a), ribs_of(doc, b)
    return len(pa) == len(pb) and all(len(x) == len(y) and all(abs(u - v) < tol for r, s in zip(x, y) for u, v in zip(r, s)) for x, y in zip(pa, pb))


# ---------------------------------------------------------------- parity: rows -> wing -> rows, and the round trip
for label, rows in SETS.items():
    doc = fresh("parity")
    want = WB.normalizeRows(rows)
    wing = build(doc, rows)
    got = PE.rowsOf(wing)
    check("parity: %s: rowsOf gives the rows back, every number" % label, same_rows(got, want), show(got))
    again = build(doc, got)
    check("round trip: %s: the rows of the wing build the same wing (rows and every rib chord and position)" % label, same_rows(PE.rowsOf(again), want) and same_ribs(doc, wing, again))
    FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- an edit in the panel is an edit of the table
doc = fresh("edit")
wing = build(doc, EXAMPLE)
with undoStep(doc, "span of panel 2"):
    PE.setField(wing, list(wing.WingPanels)[1], "span", 350)
with undoStep(doc, "twist and ribs of panel 3"):
    PE.setField(wing, list(wing.WingPanels)[2], "twist", -6.0)
    PE.setField(wing, list(wing.WingPanels)[2], "ribs", 2)
edited = PE.rowsOf(wing)
want = WB.normalizeRows(EXAMPLE)
want[1]["span"] = 350
want[2]["twist"] = -6.0
want[2]["ribs"] = 2
check("after the panel changed a span, a twist and a rib count, rowsOf shows exactly that (and nothing else)", same_rows(edited, want), show(edited))
rebuilt = build(doc, edited)
check("a wing the wizard builds from those rows has the same ribs (chords and positions) as the edited wing", same_ribs(doc, wing, rebuilt))
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- the wizard creates the wing in ONE undo step
doc = fresh("create")
plane = PC.createPlane(doc)
spec = {"rows": EXAMPLE, "profile": None, "planform": None, "name": "Wiz"}
fp0, n0 = UF.fingerprint(doc), doc.UndoCount
wing, warnings = WZ.createFromSpec(doc, spec, plane)
fp1 = UF.fingerprint(doc)
check("createFromSpec: ONE undo entry, three panels, nothing invalid", doc.UndoCount - n0 == 1 and len(list(wing.WingPanels)) == 3 and not fp1["invalid"], (doc.UndoCount - n0, fp1["invalid"]))
check("... hung on the plane", [w.Name for w in plane.Wings] == [wing.Name], [w.Name for w in plane.Wings])
check("... with the rib thickness of the table (panel 2: 2.5)", [round(float(p.RibThickness), 3) for p in wing.WingPanels] == [0.0, 2.5, 0.0], [float(p.RibThickness) for p in wing.WingPanels])
doc.undo()
check("one Undo takes the whole wing away (objects, the plane's lists)", not UF.diff(fp0, UF.fingerprint(doc)), UF.diff(fp0, UF.fingerprint(doc)))
doc.redo()
check("one Redo brings it back", not UF.diff(fp1, UF.fingerprint(doc)), UF.diff(fp1, UF.fingerprint(doc)))
fpb, nb = UF.fingerprint(doc), doc.UndoCount
try:
    WZ.createFromSpec(doc, {"rows": [{"span": -5, "root_chord": 100, "tip_chord": 50}], "profile": None, "planform": None, "name": None}, None)
    raised = None
except WB.WizardError as exc:
    raised = exc
check("a wrong table raises WizardError, leaves no entry and nothing in the document", raised is not None and doc.UndoCount == nb and not UF.diff(fpb, UF.fingerprint(doc)), (raised, doc.UndoCount - nb, UF.diff(fpb, UF.fingerprint(doc))))
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- the table of the wizard
nostore = type("NoStore", (), {"get": lambda self: None, "set": lambda self, state: None})()
dialog = WD.WizardDialog(store=nostore)
keys = [k for k, _l in WD.COLUMNS]
check("the wizard table has the Rib thickness column, after Ribs", "rib_thickness" in keys and keys.index("rib_thickness") == keys.index("ribs") + 1, keys)
check("the rows of the table start at the default thickness (3 mm)", [r.get("rib_thickness") for r in dialog.spec()["rows"]] in (["3"] * 3, [3] * 3, [3.0] * 3), [r.get("rib_thickness") for r in dialog.spec()["rows"]])
check("an empty rib thickness cell means flat profiles (0): the example builds", all(r["rib_thickness"] == 0.0 for r in WB.normalizeRows([dict(r, rib_thickness="") for r in dialog.spec()["rows"]])), [r.get("rib_thickness") for r in dialog.spec()["rows"]])

doc = fresh("dialog")
wing = build(doc, EXAMPLE)
dialog.loadWing(wing)
table = WB.normalizeRows(dialog.spec()["rows"])
check("loadWing: the table shows the wing's panels (the rows of the wizard = rowsOf), rib thickness included", same_rows(table, WB.normalizeRows(EXAMPLE)), show(table))
made2 = WZ.createFromSpec(doc, dialog.spec(), None)[0]
check("and creating from that table gives a wing with the same rows (a copy of the wing)", same_rows(PE.rowsOf(made2), WB.normalizeRows(EXAMPLE)), PE.rowsOf(made2))

# ---- the profile of the wing is read back too (8.1.x: a .dat path used to be lost)
for given, expected in (("NACA 4412", "NACA 4412"), (os.path.join(WB.PROFILE_DIR, "naca", "naca2412.dat"), os.path.join(WB.PROFILE_DIR, "naca", "naca2412.dat"))):
    profile_doc = fresh("profile")
    profiled = WB.buildWing(profile_doc, EXAMPLE, profile=given)
    profile_doc.recompute()
    uniform = dialog.loadWing(profiled)
    check("loadWing reads the profile of the wing back (%s)" % os.path.basename(given), dialog.profileEdit.text() == expected and uniform is True, (dialog.profileEdit.text(), uniform))
    copy = WZ.createFromSpec(profile_doc, dialog.spec(), None)[0]
    check("... and a wing created from the table has that profile on every rib", {PE.profileSource(r) for p in copy.WingPanels for r in p.Ribs} == {expected}, {PE.profileSource(r) for p in copy.WingPanels for r in p.Ribs})
    FreeCAD.closeDocument(profile_doc.Name)
mixed_doc = fresh("mixed")
mixed = WB.buildWing(mixed_doc, EXAMPLE, profile="NACA 2412")
mixed_doc.recompute()
from airplanedesign.modules.airPlaneRib import ribProfile as RP

one_rib = list(mixed.WingPanels)[1].Ribs[2]  # one rib only (a panel's own profile would also reach the junction rib it shares with the previous panel)
spec = RP.specOfRib(one_rib)
spec["source"], spec["naca"] = "naca", "4415"
RP.apply(one_rib, spec, "rib", chord=False)
mixed_doc.recompute()
uniform = dialog.loadWing(mixed)
check("a wing whose panels have different profiles: the wizard keeps the root rib's and says it is not uniform", dialog.profileEdit.text() == "NACA 2412" and uniform is False, (dialog.profileEdit.text(), uniform))
FreeCAD.closeDocument(mixed_doc.Name)
dialog.profileEdit.setText(WD.DEFAULT_PROFILE)

# ---- the cavity wall of a panel is read back too (8.1.x), a solid panel gives an empty cell
cavity_doc = fresh("cavity")
hollow = WB.buildWing(cavity_doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3, "cavity": 2.0}, {"span": 300, "tip_chord": 150, "ribs": 2}], profile="NACA 2412")
cavity_doc.recompute()
check("a panel made with a cavity wall gives that wall back, a solid one None", [PE.cavityWallOf(p) for p in hollow.WingPanels] == [2.0, None], [PE.cavityWallOf(p) for p in hollow.WingPanels])
dialog.loadWing(hollow)
cavity_column = [r.get("cavity") for r in WB.normalizeRows(dialog.spec()["rows"])]
check("loadWing fills the Cavity wall column (2 mm for the first panel, empty for the second)", cavity_column == [2.0, None], cavity_column)
FreeCAD.closeDocument(cavity_doc.Name)

dialog.setRows(WD.EXAMPLE_ROWS)
dialog.selectedWing = lambda: wing
dialog.fromWingButton.click()
check("the button From the selected wing fills the table with the selected wing", same_rows(WB.normalizeRows(dialog.spec()["rows"]), WB.normalizeRows(EXAMPLE)))

said = []
QtWidgets.QMessageBox.information = staticmethod(lambda *a, **k: said.append(a[2] if len(a) > 2 else ""))
dialog.setRows(WD.EXAMPLE_ROWS)
dialog.selectedWing = lambda: None
dialog.fromWingButton.click()
check("with nothing selected it says so and leaves the table", len(said) == 1 and "Select a wing" in said[0] and same_rows(WB.normalizeRows(dialog.spec()["rows"]), WB.normalizeRows(WD.EXAMPLE_ROWS)), said)

PF.changePlanform(wing, "elliptic", 2)
dialog.selectedWing = lambda: wing
dialog.fromWingButton.click()
check("an elliptic wing: the button says its edges are curved and leaves the table", len(said) == 2 and "curved" in said[1], said)
try:
    PE.rowsOf(wing)
    raised = None
except PE.PanelEditError as exc:
    raised = exc
check("rowsOf raises for curved edges", raised is not None and "curved" in str(raised), raised)
dialog.close()
dialog.deleteLater()
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
os._exit(0 if not failures else 1)  # ``freecadcmd`` aborts in sys.exit once a Qt widget was deleted offscreen: the verdict is printed
