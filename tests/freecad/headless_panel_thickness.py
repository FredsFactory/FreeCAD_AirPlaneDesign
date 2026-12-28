"""Run with ``freecadcmd`` (separate process). The thickness of the ribs is set PER PANEL, never for the whole wing.

* every panel has ``RibThickness``; its ribs get it and keep it when they are rebuilt (they used to come back flat); the junction
  rib shared with the previous panel keeps the thickness of the previous panel;
* the rib editor: scope *this rib* gives the thickness to that rib alone, *panel* sets the ``RibThickness`` of its panel, *whole
  wing* leaves the thickness alone (the profile still goes to every rib); its fields are off with that scope;
* the wing editor: the Profile tab no longer has the thickness, the Ribs tab has a thickness per panel (one undo step);
* the facade (``set_rib_thickness`` refuses scope ``wing``, ``set_panel_rib_thickness``), the wizard row key ``rib_thickness``;
* old documents start from the thickness their ribs have, the examples are unchanged; save / reload, undo.

Uses an offscreen Qt for the two editors. Prints ``ALL OK``."""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
import locale

locale.setlocale(locale.LC_NUMERIC, "C")

import airplanedesign.modules.airPlaneRib.ribEditor as RE
import airplanedesign.modules.airPlaneRib.ribProfile as RP
import airplanedesign.modules.airPlaneWing.wingEditor as WE
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
import airplanedesign.modules.airPlaneWing.wpanelObject as WPO
from airplanedesign import automation as A

failures = []

# these checks are about the mechanics of the thickness, from a base of FLAT ribs: the default of 3 mm of a new panel (0.8.4b) is checked in headless_default_look.py
import airplanedesign.modules.airPlaneWing.wizardBuild as _WB_flat
import airplanedesign.modules.airPlaneWing.wpanelObject as _PO_flat

_WB_flat.DEFAULT_RIB_THICKNESS = _PO_flat.DEFAULT_RIB_THICKNESS = 0.0


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def thick(panel):
    return [round(float(r.Thickness), 6) for r in panel.Ribs]


def invalid(doc):
    return sorted(o.Name for o in doc.Objects if "Invalid" in o.State)


ROWS = [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}, {"span": 300, "tip_chord": 150, "ribs": 2}, {"span": 200, "tip_chord": 90, "ribs": 1}]


def fresh(name="t", rows=ROWS):
    doc = FreeCAD.newDocument(name)
    doc.UndoMode = 1
    wing = WB.buildWing(doc, rows, profile="NACA 2412")
    doc.recompute()
    return doc, wing


doc, wing = fresh()
p0, p1, p2 = wing.WingPanels
check("every panel has RibThickness, at 0 (flat profiles, nothing changed)",
      all("RibThickness" in p.PropertiesList and float(p.RibThickness) == 0 for p in wing.WingPanels) and not any(thick(p) != [0.0] * len(p.Ribs) for p in wing.WingPanels))

# ---- per panel, the junction rib belongs to the panel before it
doc.openTransaction("thickness")
p0.RibThickness = 2.0
doc.commitTransaction()
doc.recompute()
check("panel 0 at 2 mm: all its ribs (root, three between, and its tip = the junction rib) are 2 mm, the other panels untouched",
      thick(p0) == [2.0] * 5 and thick(p1)[1:] == [0.0] * (len(p1.Ribs) - 1) and thick(p2) == [0.0] * len(p2.Ribs), (thick(p0), thick(p1), thick(p2)))
p1.RibThickness = 3.0
doc.recompute()
check("panel 1 at 3 mm: its ribs are 3 mm EXCEPT its root, the junction rib it shares with panel 0, which stays at 2 mm",
      thick(p1)[0] == 2.0 and thick(p1)[1:] == [3.0] * (len(p1.Ribs) - 1) and thick(p0) == [2.0] * 5, (thick(p0), thick(p1)))
check("a panel owns the ribs it created, not the shared one",
      [r.Name for r in p1.Proxy.ownedRibs(p1)] == [r.Name for r in p1.Ribs[1:]] and len(p0.Proxy.ownedRibs(p0)) == len(p0.Ribs))
check("nothing invalid, the panels have a shape", not invalid(doc) and all(not p.Shape.isNull() for p in wing.WingPanels), invalid(doc))

# ---- the ribs are rebuilt: they keep it
p1.IntermediateRibs = 4
doc.recompute()
check("more ribs in panel 1: the new ribs have its thickness (they used to come back flat), the junction still has panel 0's",
      thick(p1)[0] == 2.0 and thick(p1)[1:] == [3.0] * (len(p1.Ribs) - 1) and len(p1.Ribs) == 6 and thick(p0) == [2.0] * 5, thick(p1))
p0.IntermediateRibs = 5
doc.recompute()
check("more ribs in panel 0: all 2 mm, panel 1 unchanged", thick(p0) == [2.0] * 7 and thick(p1)[1:] == [3.0] * (len(p1.Ribs) - 1), (thick(p0), thick(p1)))

# ---- undo / redo
doc.openTransaction("thickness")
p2.RibThickness = 1.5
doc.commitTransaction()
doc.recompute()
check("panel 2 at 1.5 mm", thick(p2)[1:] == [1.5] * (len(p2.Ribs) - 1) and thick(p2)[0] == thick(p1)[-1])
doc.undo()
doc.recompute()
check("one undo gives panel 2 back at 0, the other panels keep theirs",
      float(p2.RibThickness) == 0 and thick(p2)[1:] == [0.0] * (len(p2.Ribs) - 1) and float(p1.RibThickness) == 3.0, (float(p2.RibThickness), thick(p2)))
doc.redo()
doc.recompute()
check("one redo gives it back", float(p2.RibThickness) == 1.5 and thick(p2)[1:] == [1.5] * (len(p2.Ribs) - 1) and not invalid(doc))

# ---- the rib editor: scopes
rib = p0.Ribs[2]
spec = RP.specOfRib(rib)
spec.update(naca="4412", thickness=4.0)
RP.apply(rib, spec, "wing", chord=False)
doc.recompute()
check("scope WHOLE WING: the profile goes to every rib (NACA 4412) and the thickness is left alone",
      all(r.NacaProfil == "4412" for p in wing.WingPanels for r in p.Ribs) and thick(p0) == [2.0] * 7
      and float(p0.RibThickness) == 2.0 and float(p1.RibThickness) == 3.0 and float(p2.RibThickness) == 1.5, (thick(p0), float(p0.RibThickness)))
spec["thickness"] = 5.0
RP.apply(rib, spec, "rib", chord=False)
doc.recompute()
check("scope THIS RIB: that rib alone gets the thickness (the panel keeps its value)", float(rib.Thickness) == 5.0 and thick(p0).count(5.0) == 1 and float(p0.RibThickness) == 2.0, thick(p0))
p0.IntermediateRibs = 4
doc.recompute()
check("until its panel rebuilds its ribs: then the value of the panel comes back", thick(p0) == [2.0] * len(p0.Ribs) and len(p0.Ribs) == 6, thick(p0))
spec["thickness"] = 6.0
RP.apply(p1.Ribs[3], spec, "panel", chord=False)
doc.recompute()
check("scope ALL THE RIBS OF ITS PANEL: panel 1 gets RibThickness 6 (and so do its ribs but the shared root), panels 0 and 2 keep theirs",
      float(p1.RibThickness) == 6.0 and thick(p1)[1:] == [6.0] * (len(p1.Ribs) - 1) and thick(p1)[0] == 2.0 and float(p0.RibThickness) == 2.0 and float(p2.RibThickness) == 1.5,
      (float(p1.RibThickness), thick(p1)))
spec["thickness"] = 7.0
RP.apply(p1.Ribs[0], spec, "panel", chord=False)  # the junction rib: a rib of two panels
doc.recompute()
check("from a junction rib, the panel scope sets the panel that owns it (panel 0), not both", float(p0.RibThickness) == 7.0 and float(p1.RibThickness) == 6.0, (float(p0.RibThickness), float(p1.RibThickness)))
p0.RibThickness = 2.0
doc.recompute()

# ---- the rib editor widgets
editor = RE.RibEditor(p1.Ribs[2])
editor.show()
editor.scopeButtons["wing"].setChecked(True)
off = (not editor.panel.thicknessSpin.isEnabled(), not editor.panel.sideCombo.isEnabled())
editor.scopeButtons["panel"].setChecked(True)
on = (editor.panel.thicknessSpin.isEnabled(), editor.panel.sideCombo.isEnabled())
check("rib editor: the thickness and its side are off with the scope whole wing and on with the scope panel", off == (True, True) and on == (True, True), (off, on))
editor.close()

# ---- the wing editor
wed = WE.WingEditor(wing)
check("wing editor: the thickness and side fields of the Profile tab are off (per panel)", not wed.profile.thicknessSpin.isEnabled() and not wed.profile.sideCombo.isEnabled())
check("wing editor: the Ribs tab has one thickness per panel, at the value of the panel", [s.value() for s in wed.thicknessSpins] == [2.0, 6.0, 1.5], [s.value() for s in wed.thicknessSpins])
wed.thicknessSpins[2].setValue(2.5)
wed.thicknessSpins[0].setValue(0.0)
applied = wed.applyNow()
check("wing editor: OK applies the thickness of each panel it changed, in one undo step",
      applied and float(p0.RibThickness) == 0.0 and float(p2.RibThickness) == 2.5 and float(p1.RibThickness) == 6.0
      and thick(p0) == [0.0] * len(p0.Ribs) and doc.UndoNames[0] == "Rib thickness per panel", (applied, doc.UndoNames[:1]))
doc.undo()
doc.recompute()
check("one undo gives both back", float(p0.RibThickness) == 2.0 and float(p2.RibThickness) == 1.5)
wed.close()

# ---- the facade
for label, answer in (("the whole wing", A.set_rib_thickness(p0.Ribs[1].Name, 3.0, "wing", document="t")), ("a panel that does not exist", A.set_panel_rib_thickness("nope", 2.0, document="t")),
                      ("a negative thickness", A.set_panel_rib_thickness(p0.Name, -1.0, document="t")), ("a rib instead of a panel", A.set_panel_rib_thickness(p0.Ribs[1].Name, 2.0, document="t"))):
    check("facade, %s: refused with a message" % label, answer["ok"] is False and answer["error"], answer)
done = A.set_panel_rib_thickness(p1.Name, 3.5, document="t")
check("set_panel_rib_thickness: one panel, its ribs, one undo step",
      done["ok"] and float(p1.RibThickness) == 3.5 and thick(p1)[1:] == [3.5] * (len(p1.Ribs) - 1) and doc.UndoNames[0] == "Rib thickness per panel" and done["changed"], done)
listing = A.list_panels(wing.Name, document="t")
check("list_panels gives the thickness of each panel", [p["rib_thickness"] for p in listing["panels"]] == [2.0, 3.5, 1.5], [p["rib_thickness"] for p in listing["panels"]])
check("set_rib_thickness with scope panel is the same as the panel", A.set_rib_thickness(p1.Ribs[3].Name, 4.0, "panel", document="t")["ok"] and float(p1.RibThickness) == 4.0)

# ---- save / reload
path = os.path.join(tempfile.mkdtemp(), "t.FCStd")
doc.saveAs(path)
saved = [(float(p.RibThickness), thick(p)) for p in wing.WingPanels]
FreeCAD.closeDocument(doc.Name)
again = FreeCAD.openDocument(path)
again.recompute()
w2 = next(o for o in again.Objects if "WingPanels" in o.PropertiesList)
check("save / reload keeps the thickness of each panel and of its ribs", [(float(p.RibThickness), thick(p)) for p in w2.WingPanels] == saved and not invalid(again), saved)
FreeCAD.closeDocument(again.Name)

# ---- the wizard
doc = FreeCAD.newDocument("wiz")
w = WB.buildWing(doc, [dict(ROWS[0], rib_thickness=2.0), dict(ROWS[1], rib_thickness=1.0), ROWS[2]], profile="NACA 2412")
doc.recompute()
q0, q1, q2 = w.WingPanels
check("the wizard row key rib_thickness: per panel (2, 1, none), the shared junction ribs keep the previous panel's",
      [float(p.RibThickness) for p in w.WingPanels] == [2.0, 1.0, 0.0] and thick(q0) == [2.0] * len(q0.Ribs)
      and thick(q1) == [2.0] + [1.0] * (len(q1.Ribs) - 1) and thick(q2) == [1.0] + [0.0] * (len(q2.Ribs) - 1), [thick(p) for p in w.WingPanels])
try:
    WB.buildWing(doc, [dict(ROWS[0], rib_thickness=-1.0)], profile="NACA 2412")
    refused = False
except WB.WizardError:
    refused = True
check("a negative thickness in a row is refused before the document is touched", refused)
FreeCAD.closeDocument(doc.Name)

# ---- an old document, and the examples
doc, wing = fresh("old")
for r in wing.WingPanels[0].Ribs:
    r.Thickness = 2.0  # what an older release left in the ribs
doc.recompute()
for p in wing.WingPanels:
    p.removeProperty("RibThickness")  # a document saved before the thickness was set per panel
path = os.path.join(tempfile.mkdtemp(), "old.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
old = FreeCAD.openDocument(path)
old.recompute()
ow = next(o for o in old.Objects if "WingPanels" in o.PropertiesList)
check("an old document: each panel starts from the thickness its ribs have, and no rib changes",
      [float(p.RibThickness) for p in ow.WingPanels] == [2.0, 0.0, 0.0] and thick(ow.WingPanels[0]) == [2.0] * len(ow.WingPanels[0].Ribs),
      ([float(p.RibThickness) for p in ow.WingPanels], thick(ow.WingPanels[0])))
FreeCAD.closeDocument(old.Name)

real = WPO.WingPanel.__dict__["_addRibThickness"]


def snapshot(d):
    out = {}
    for o in d.Objects:
        if o.isDerivedFrom("Part::Feature") and not o.Shape.isNull():
            b = o.Shape.BoundBox
            out[o.Name] = [round(v, 4) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)] + [round(o.Shape.Volume, 3) if o.Shape.Solids else None]
    return out


def open_all(patched):
    WPO.WingPanel._addRibThickness = staticmethod(lambda obj, value=0.0: None) if patched else real
    out = {}
    for name in sorted(os.listdir(os.path.join(ROOT, "examples"))):
        if name.endswith(".FCStd"):
            d = FreeCAD.openDocument(os.path.join(ROOT, "examples", name))
            d.recompute()
            out[name] = (snapshot(d), invalid(d), len(d.Objects), sorted(round(float(r.Thickness), 4) for r in d.Objects if type(getattr(r, "Proxy", None)).__name__ == "WingRib"))
            FreeCAD.closeDocument(d.Name)
    return out


try:
    without = open_all(True)
    with_prop = open_all(False)
finally:
    WPO.WingPanel._addRibThickness = real
check("%d example documents: identical shapes, invalid lists, object counts and rib thicknesses with and without the property" % len(with_prop),
      all(without[k] == with_prop[k] for k in with_prop), [k for k in with_prop if without[k] != with_prop[k]])

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
