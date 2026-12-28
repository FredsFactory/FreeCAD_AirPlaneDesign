"""Run with ``freecadcmd`` (separate process: it removes objects, which can crash FreeCAD).
Roadmap step 7.4.

* a panel in the middle, or the first one, can be removed: the **next panel absorbs its span**
  (the inverse of *Insert a panel*), the wing keeps its length, the sketches lose a segment,
  the panels are renumbered;
* a wing with curved edges refuses, with a reason, and is left untouched;
* a deleted root rib, junction rib or edge sketch makes the wing say what to do, not raise;
* the rib view provider refuses to delete the ribs the wing is built from.

Prints ``ALL OK`` at the end; any failed expectation prints ``FAIL ...``."""
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):  # console session
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneRib.ribViewProvider as RV
import airplanedesign.modules.airPlaneWing.wingRepair as WR
import airplanedesign.modules.airPlaneWing.wizardBuild as WB

failures = []
ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 1},
    {"span": 300, "tip_chord": 150, "ribs": 1},
    {"span": 200, "tip_chord": 100, "ribs": 0},
]


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def new_wing(rows=ROWS, planform=None):
    doc = FreeCAD.newDocument("m%d" % len(FreeCAD.listDocuments()))
    wing = WB.buildWing(doc, rows, profile="NACA 2412", planform=planform)
    doc.recompute()
    return doc, wing


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def touched(doc):
    return [o.Name for o in doc.Objects if "Touched" in o.State]


def ribs(doc):
    return [o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib"]


def remove(doc, panel):
    """what the GUI does: the proxy hook first, then removeObject"""
    ok = panel.Proxy.prepareRemoval(panel)
    if ok:
        doc.removeObject(panel.Name)
        doc.recompute()
    return ok


def stations(wing):
    """(y, chord) of the root rib and of the tip rib of every panel"""
    out = [(round(wing.RootRib.Placement.Base.y, 3), round(float(wing.RootRib.Chord), 3))]
    for panel in wing.WingPanels:
        tip = panel.Ribs[-1]
        out.append((round(tip.Placement.Base.y, 3), round(float(tip.Chord), 3)))
    return out


def sketches(wing):
    return (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch)


def segment_counts(wing):
    return [len(s.Geometry) for s in sketches(wing)]


def joins(wing):
    return [sum(1 for c in s.Constraints if c.Type == "Coincident") for s in sketches(wing)]


def volumes(doc):
    return {o.Name: round(o.Shape.Volume, 3) for o in doc.Objects if getattr(o, "Shape", None) is not None and o.Shape.Solids}


def wing_of(doc):
    return [o for o in doc.Objects if "WingPanels" in o.PropertiesList][0]


# ---- 1. a middle panel: the next one absorbs its span -------------------------------------
doc, wing = new_wing()
before = stations(wing)  # root, end of panel 0, end of panel 1, end of panel 2
p0, p1, p2 = wing.WingPanels
n_ribs = len(ribs(doc))
ok = remove(doc, p1)
after = stations(wing)
check("a middle panel is accepted (it used to be refused)", ok is True)
check("two panels left, Segment 0 and 1, two segments in each sketch, joined",
      len(wing.WingPanels) == 2 and [int(p.Segment) for p in wing.WingPanels] == [0, 1]
      and segment_counts(wing) == [2, 2, 2] and all(j >= 1 for j in joins(wing)),
      (len(wing.WingPanels), [int(p.Segment) for p in wing.WingPanels], segment_counts(wing), joins(wing)))
check("the wing keeps its length and its tip: only the removed junction is gone",
      after == [before[0], before[1], before[3]], (before, after))
check("the absorbing panel starts at the tip of the first one and shares that rib",
      wing.WingPanels[1].Base is wing.WingPanels[0].Ribs[-1] and wing.WingPanels[1].Ribs[0] is wing.WingPanels[0].Ribs[-1])
check("the ribs only the removed panel used are gone (its intermediate rib and its tip rib)",
      len(ribs(doc)) == n_ribs - 2, (n_ribs, len(ribs(doc))))
check("nothing invalid or touched", not invalid(doc) and not touched(doc), (invalid(doc), touched(doc)))
check("the chord at the new junction is the chord the first panel ends with",
      abs(float(wing.WingPanels[1].Ribs[0].Chord) - float(wing.WingPanels[0].Ribs[-1].Chord)) < 1e-6)
path = os.path.join(tempfile.mkdtemp(), "merged.FCStd")
doc.saveAs(path)
saved = volumes(doc)
FreeCAD.closeDocument(doc.Name)
again = FreeCAD.openDocument(path)
again.recompute()
check("save / reload: identical and valid", saved == volumes(again) and not invalid(again), (saved, volumes(again), invalid(again)))
check("the wing sketches and the panels agree afterwards (checkWing finds nothing)", WR.checkWing(wing_of(again)) == [])
FreeCAD.closeDocument(again.Name)

# ---- 2. the first panel -------------------------------------------------------------------
doc, wing = new_wing()
before = stations(wing)
ok = remove(doc, wing.WingPanels[0])
after = stations(wing)
check("the first panel is accepted: the next one now starts at the wing root rib",
      ok and len(wing.WingPanels) == 2 and wing.WingPanels[0].Base is wing.RootRib and int(wing.WingPanels[0].Segment) == 0
      and segment_counts(wing) == [2, 2, 2], (ok, segment_counts(wing)))
check("the wing keeps its tip and the root chord", after == [before[0], before[2], before[3]], (before, after))
check("the root rib is not deleted and nothing is invalid", wing.RootRib is not None and not invalid(doc), invalid(doc))
FreeCAD.closeDocument(doc.Name)

# ---- 3. the tip panel keeps working as before -------------------------------------------
doc, wing = new_wing()
ok = remove(doc, wing.WingPanels[-1])
check("the tip panel is still removed with its segment (the wing gets shorter)",
      ok and len(wing.WingPanels) == 2 and segment_counts(wing) == [2, 2, 2] and not invalid(doc))
FreeCAD.closeDocument(doc.Name)

# ---- 4. several removals in a row ---------------------------------------------------------
doc, wing = new_wing([
    {"span": 200, "root_chord": 200, "tip_chord": 180, "ribs": 0},
    {"span": 200, "tip_chord": 160, "ribs": 0},
    {"span": 200, "tip_chord": 140, "ribs": 0},
    {"span": 200, "tip_chord": 120, "ribs": 0},
])
check("four panels", len(wing.WingPanels) == 4)
remove(doc, wing.WingPanels[1])
remove(doc, wing.WingPanels[1])
check("two middle panels removed one after the other: two panels, Segment 0 and 1, tip unchanged",
      len(wing.WingPanels) == 2 and [int(p.Segment) for p in wing.WingPanels] == [0, 1]
      and stations(wing)[-1] == (800.0, 120.0) and not invalid(doc), (stations(wing), invalid(doc)))
FreeCAD.closeDocument(doc.Name)

# ---- 5. curved edges are refused, nothing changes -------------------------------------------
doc, wing = new_wing(planform="elliptic")
count = len(doc.Objects)
shape_before = segment_counts(wing)
ok = wing.WingPanels[0].Proxy.prepareRemoval(wing.WingPanels[0])
check("an elliptic wing refuses with a reason and is left untouched",
      ok is False and len(doc.Objects) == count and len(wing.WingPanels) == 3
      and segment_counts(wing) == shape_before and not invalid(doc), (ok, len(doc.Objects), count))
FreeCAD.closeDocument(doc.Name)

# ---- 6. a deleted link is reported, not raised ---------------------------------------------------
for label, getter in (("the root rib", lambda w: w.RootRib), ("a junction rib", lambda w: w.WingPanels[0].Ribs[-1]),
                      ("the path sketch", lambda w: w.PathSketch), ("the leading edge sketch", lambda w: w.LeadingEdgeSketch),
                      ("the trailing edge sketch", lambda w: w.TrailingEdgeSketch)):
    doc, wing = new_wing()
    doc.removeObject(getter(wing).Name)
    raised = None
    try:
        doc.recompute()
    except Exception as exc:  # noqa: BLE001
        raised = exc
    check("%s deleted: recompute does not raise, no panel is invalid" % label, raised is None and not invalid(doc), (raised, invalid(doc)))
    if label in ("the root rib", "a junction rib"):
        problems = WR.checkWing(wing)
        check("%s deleted: checkWing names the problem and the way out (undo)" % label,
              any("undo" in message for _prop, message in problems), problems)
    FreeCAD.closeDocument(doc.Name)

# ---- 7. the rib view provider keeps the structural ribs ----------------------------------------
doc, wing = new_wing()
provider = RV.ViewProviderWingRib.__new__(RV.ViewProviderWingRib)


def vetoed(rib):
    return provider.onDelete(types.SimpleNamespace(Object=rib), []) is False


p0 = wing.WingPanels[0]
check("the wing root rib cannot be deleted by hand", vetoed(wing.RootRib))
check("the junction rib shared by two panels cannot be deleted by hand", vetoed(p0.Ribs[-1]))
check("the tip rib of the wing cannot be deleted by hand", vetoed(wing.WingPanels[-1].Ribs[-1]))
check("an intermediate rib can be deleted (the panel offers it back when rebuilt)", not vetoed(p0.Ribs[1]))
free = doc.addObject("Part::FeaturePython", "FreeRib")
check("an object that belongs to no panel can be deleted", not vetoed(free))
FreeCAD.closeDocument(doc.Name)

# ---- 8. nothing is rebuilt while Undo / Redo replays the properties (7.4.1) -------------------------
# FreeCAD sets Document.Transacting while it replays a transaction one property at a time; rebuilding
# the ribs from onChanged in the middle of that left a stray rib after Redo and crashed the next Undo.
# (Only the real interface shows the crash: tests/freecad/gui_panel_delete_undo_redo.py.)
import airplanedesign.modules.airPlaneRib.ribObject as RO
import airplanedesign.modules.airPlaneWing.wpanelObject as PO

for label, handler, name in (("panel", PO.WingPanel.onChanged, "Base"), ("rib", RO.WingRib.onChanged, "RibProfil")):
    replay = types.SimpleNamespace(Document=types.SimpleNamespace(Restoring=False, Transacting=True))
    normal = types.SimpleNamespace(Document=types.SimpleNamespace(Restoring=False, Transacting=False))
    try:
        handler(object.__new__(PO.WingPanel if label == "panel" else RO.WingRib), replay, name)
        ignored = True
    except Exception as exc:  # noqa: BLE001
        ignored = False
    try:
        handler(object.__new__(PO.WingPanel if label == "panel" else RO.WingRib), normal, name)
        went_on = False
    except AttributeError:
        went_on = True  # the stub has nothing the rebuild needs: it did start
    check("the %s ignores a property change while Undo / Redo replays it, and not otherwise" % label, ignored and went_on, (ignored, went_on))

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
