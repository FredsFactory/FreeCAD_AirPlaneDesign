"""Run with ``freecadcmd`` (separate process: it removes objects, which can crash
FreeCAD). Checks removing wing panels the way the GUI does (view provider
``onDelete`` = ``Proxy.prepareRemoval``, then ``removeObject``).
Prints ``ALL OK`` at the end; any failed expectation prints ``FAIL ...``.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):  # console session
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneWing.wingCommand as WC
import airplanedesign.modules.airPlaneWing.wpanelCommand as PC
import airplanedesign.modules.airPlaneWing.wpanelObject as PO
import airplanedesign.modules.airPlaneWing.wingObject as WO

# no view objects in a console session
PO.ViewProviderWingRib = lambda vobj: None
WC.ViewProviderWingRib = lambda vobj: None
PC.ViewProviderPanel = lambda vobj: None

failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""))
    if not ok:
        failures.append(name)


def new_wing(panels):
    doc = FreeCAD.newDocument("w%d" % len(FreeCAD.listDocuments()))
    wing = doc.addObject("Part::FeaturePython", "Wing")
    WO.Wing(wing, [])
    WC.createWingSkeleton(doc, wing)
    PC.buildSegmentPanel(wing, 0, items=2)
    for _ in range(panels - 1):
        PC.appendSegmentPanel(wing)
    doc.recompute()
    return doc, wing


def ribs(doc):
    return sorted(o.Name for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib")


def segments(wing):
    return [len(s.Geometry) for s in (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch)]


def remove(doc, panel):
    ok = panel.Proxy.prepareRemoval(panel)
    if ok:
        doc.removeObject(panel.Name)
        doc.recompute()
    return ok


# 1. three panels: the tip panel goes, with its segment and its own tip rib
doc, wing = new_wing(3)
check("3 panels: 3 segments in each sketch, 4 ribs", segments(wing) == [3, 3, 3] and len(ribs(doc)) == 4, (segments(wing), ribs(doc)))
p0, p1, p2 = wing.WingPanels
check("a middle panel is refused (delete from the tip)", remove(doc, p1) is False and len(wing.WingPanels) == 3)
ok = remove(doc, p2)
check("tip panel removed with its segment and its tip rib",
      ok and len(wing.WingPanels) == 2 and segments(wing) == [2, 2, 2] and len(ribs(doc)) == 3,
      (len(wing.WingPanels), segments(wing), ribs(doc)))
check("the remaining panels still work", [len(p.Ribs) for p in wing.WingPanels] == [2, 2] and not [o.Name for o in doc.Objects if "Invalid" in o.State])
# a new panel can be added again after the removal
PC.appendSegmentPanel(wing); doc.recompute()
check("adding a panel again after the removal", len(wing.WingPanels) == 3 and segments(wing) == [3, 3, 3] and not [o.Name for o in doc.Objects if "Invalid" in o.State])

# 2. tip panel with a root rib of its own: that rib goes too
doc, wing = new_wing(2)
wing.WingPanels[1].RootRibShared = False; doc.recompute()
before = ribs(doc)
ok = remove(doc, wing.WingPanels[1])
check("tip panel with its own root rib: both ribs removed, the previous tip stays",
      ok and len(ribs(doc)) == 2 and segments(wing) == [1, 1, 1], (before, ribs(doc)))

# 3. the only panel: it goes, the single segment stays, a panel can be rebuilt
doc, wing = new_wing(1)
ok = remove(doc, wing.WingPanels[0])
check("only panel removed, its segment kept", ok and not wing.WingPanels and segments(wing) == [1, 1, 1], (segments(wing), ribs(doc)))
panel = PC.buildSegmentPanel(wing, 0, items=2); doc.recompute()
check("panel rebuilt on the kept segment", len(panel.Ribs) == 2 and not [o.Name for o in doc.Objects if "Invalid" in o.State])

print("ALL OK" if not failures else "FAILED: %s" % failures)
