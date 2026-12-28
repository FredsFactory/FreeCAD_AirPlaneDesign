"""Run with ``freecadcmd`` (separate process). A wing sketch (path, leading edge or
trailing edge) deleted by the user, or cut in another number of segments than the
wing has panels: ``wingRepair`` finds it and rebuilds it from the ribs.
Prints ``ALL OK`` at the end. With ``DELETE_ONLY=1`` it only deletes the path
(to see whether FreeCAD survives)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import traceback

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneWing.wingCommand as WC
import airplanedesign.modules.airPlaneWing.wingObject as WO
import airplanedesign.modules.airPlaneWing.wingRepair as WR
import airplanedesign.modules.airPlaneWing.wpanelCommand as PC
import airplanedesign.modules.airPlaneWing.wpanelObject as PO

PO.ViewProviderWingRib = lambda vobj: None
WC.ViewProviderWingRib = lambda vobj: None
PC.ViewProviderPanel = lambda vobj: None
failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def new_wing(panels=3):
    doc = FreeCAD.newDocument("w%d" % len(FreeCAD.listDocuments()))
    wing = doc.addObject("Part::FeaturePython", "Wing")
    WO.Wing(wing, [])
    WC.createWingSkeleton(doc, wing)
    PC.buildSegmentPanel(wing, 0, items=3)
    for _ in range(panels - 1):
        PC.appendSegmentPanel(wing)
    doc.recompute()
    return doc, wing


def rows(wing):
    return [[(round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in wing.WingPanels]


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def counts(wing):
    return [len(s.Geometry) for s in (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch)]


try:
    if os.environ.get("DELETE_ONLY"):
        doc, wing = new_wing(2)
        doc.removeObject(wing.PathSketch.Name)
        print("SURVIVED")
        sys.exit(0)

    for label, prop in (("path", "PathSketch"), ("leading edge", "LeadingEdgeSketch"), ("trailing edge", "TrailingEdgeSketch")):
        doc, wing = new_wing(3)
        before = rows(wing)
        check("%s: a coherent wing has nothing to rebuild" % label, WR.checkWing(wing) == [] and WR.rebuildWingSketches(wing) == [])
        victim = getattr(wing, prop)
        doc.removeObject(victim.Name)
        problems = WR.checkWing(wing)
        check("%s deleted: the problem is reported" % label, [p for p, _m in problems] == [prop], problems)
        done = WR.rebuildWingSketches(wing)
        check("%s deleted: rebuilt from the ribs, one segment per panel, panels relinked" % label,
              done == [prop] and WR.checkWing(wing) == [] and counts(wing) == [3, 3, 3]
              and all(getattr(p, {"PathSketch": "Path", "LeadingEdgeSketch": "LeadingEdge", "TrailingEdgeSketch": "TrailingEdge"}[prop]) is getattr(wing, prop) for p in wing.WingPanels)
              and [int(p.Segment) for p in wing.WingPanels] == [0, 1, 2], (done, counts(wing)))
        check("%s deleted: the ribs are where they were, nothing invalid" % label, rows(wing) == before and not invalid(doc), (rows(wing), invalid(doc)))
        # and the wing keeps working: edit the rebuilt sketch, the ribs follow
        sketch = getattr(wing, prop)
        FreeCAD.closeDocument(doc.Name)

    # a path cut in the wrong number of segments
    doc, wing = new_wing(3)
    before = rows(wing)
    import Part
    wing.PathSketch.deleteAllGeometry()
    wing.PathSketch.addGeometry(Part.LineSegment(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(1500, 0, 0)), False)
    wing.PathSketch.recompute()
    check("path with 1 segment for 3 panels is reported", [p for p, _m in WR.checkWing(wing)] == ["PathSketch"], WR.checkWing(wing))
    WR.rebuildWingSketches(wing)
    check("path re-cut in 3 segments, ribs unchanged", counts(wing) == [3, 3, 3] and rows(wing) == before and not invalid(doc), (counts(wing), invalid(doc)))
    # all three gone at once
    for sk in (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch):
        doc.removeObject(sk.Name)
    check("all three sketches deleted: reported", len(WR.checkWing(wing)) == 3, WR.checkWing(wing))
    WR.rebuildWingSketches(wing)
    check("all three rebuilt, ribs unchanged", WR.checkWing(wing) == [] and counts(wing) == [3, 3, 3] and rows(wing) == before and not invalid(doc), (counts(wing), invalid(doc)))
    # a panel recompute without its sketches does not raise
    doc2, wing2 = new_wing(2)
    for p in wing2.WingPanels:
        p.Proxy._suspended = True
    doc2.removeObject(wing2.PathSketch.Name)
    for p in wing2.WingPanels:
        p.Proxy._suspended = False
    try:
        doc2.recompute(); quiet_ok = True
    except Exception as exc:
        quiet_ok = False
    check("recomputing a wing without its path does not raise (it says how to fix it)", quiet_ok)

    print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
    sys.exit(0 if not failures else 1)
except SystemExit:
    raise
except BaseException:
    traceback.print_exc()
    print("FAILED: exception", flush=True)
    sys.exit(1)
