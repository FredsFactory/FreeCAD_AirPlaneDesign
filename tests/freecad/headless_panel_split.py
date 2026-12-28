"""Run with ``freecadcmd`` (separate process). Checks inserting a panel by cutting
one in two (``panelSplit.splitPanel``). Prints ``ALL OK`` at the end."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui
import Part

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneWing.panelSplit as PS
import airplanedesign.modules.airPlaneWing.wingCommand as WC
import airplanedesign.modules.airPlaneWing.wingObject as WO
import airplanedesign.modules.airPlaneWing.wpanelCommand as PC
import airplanedesign.modules.airPlaneWing.wpanelObject as PO

PO.ViewProviderWingRib = lambda vobj: None
WC.ViewProviderWingRib = lambda vobj: None
PC.ViewProviderPanel = lambda vobj: None
PS.ViewProviderPanel = lambda vobj: None
V = FreeCAD.Vector
failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""))
    if not ok:
        failures.append(name)


def new_wing(panels):
    doc = FreeCAD.newDocument("s%d" % len(FreeCAD.listDocuments()))
    wing = doc.addObject("Part::FeaturePython", "Wing")
    WO.Wing(wing, [])
    WC.createWingSkeleton(doc, wing)
    PC.buildSegmentPanel(wing, 0, items=2)
    for _ in range(panels - 1):
        PC.appendSegmentPanel(wing)
    doc.recompute()
    return doc, wing


def rows(wing):
    return [[(round(float(r.Chord), 1), tuple(round(c, 1) for c in r.Placement.Base)) for r in p.Ribs] for p in wing.WingPanels]


def volume(wing):
    return sum(abs(p.Shape.Volume) for p in wing.WingPanels)


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def rib_names(doc):
    return sorted(o.Name for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib")


def sketches(wing):
    return [len(s.Geometry) for s in (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch)]


# 1. cut the middle panel of three
doc, wing = new_wing(3)
before_rows, before_volume = rows(wing), volume(wing)
new = PS.splitPanel(wing.WingPanels[1])
after = rows(wing)
check("middle panel cut: 4 panels, Segment 0..3 in order, 4 segments per sketch",
      len(wing.WingPanels) == 4 and [int(p.Segment) for p in wing.WingPanels] == [0, 1, 2, 3] and sketches(wing) == [4, 4, 4],
      ([int(p.Segment) for p in wing.WingPanels], sketches(wing)))
check("the cut adds one rib (halfway: chord 75 at 0,750) shared by the two halves",
      len(rib_names(doc)) == 5 and after[1][-1] == (75.0, (0.0, 750.0, 0.0)) and after[2][0] == after[1][-1]
      and wing.WingPanels[1].Ribs[-1] is wing.WingPanels[2].Ribs[0], (after, rib_names(doc)))
check("the other ribs did not move", after[0] == before_rows[0] and after[3] == before_rows[2] and after[1][0] == before_rows[1][0] and after[2][-1] == before_rows[1][-1], (before_rows, after))
check("the wing keeps its shape (total loft volume within 5 %: the loft through an extra section is not byte-identical)", abs(volume(wing) - before_volume) / before_volume < 5e-2, (volume(wing), before_volume))
check("junction joined by coincident constraints in the three sketches",
      all([c.Type for c in s.Constraints].count("Coincident") == 3 and "Tangent" not in [c.Type for c in s.Constraints] for s in (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch)))
check("no invalid object", not invalid(doc), invalid(doc))
# moving the new junction in the leading edge sketch moves both neighbours
le = wing.LeadingEdgeSketch
geo = list(le.Geometry)
order = [g for g in sorted(geo, key=lambda g: min(g.StartPoint.y, g.EndPoint.y))]
junction_index = geo.index(order[1])           # segment 1 (root half of the cut panel)
geo[junction_index] = Part.LineSegment(geo[junction_index].StartPoint, V(70, 750, 0)) if abs(geo[junction_index].EndPoint.y - 750) < 1e-6 else geo[junction_index]
le.Geometry = geo
doc.recompute()
moved = rows(wing)
check("moving the new junction moves both panels' ribs together", moved[1][-1] == moved[2][0] and moved[1][-1][1][0] != 0.0 and not invalid(doc), moved)

# 2. cut the first panel (root half is new, the old panel continues from the new rib)
doc, wing = new_wing(2)
before_rows, before_volume = rows(wing), volume(wing)
old_first = wing.WingPanels[0]
new = PS.splitPanel(old_first)
after = rows(wing)
check("first panel cut: new panel starts at the root rib, old panel starts at the new rib",
      wing.WingPanels[0] is new and wing.WingPanels[1] is old_first and new.Base is wing.RootRib and old_first.Base is new.Ribs[-1]
      and [int(p.Segment) for p in wing.WingPanels] == [0, 1, 2] and sketches(wing) == [3, 3, 3], ([int(p.Segment) for p in wing.WingPanels], sketches(wing)))
check("first panel cut: shape and outer ribs unchanged", after[0][0] == before_rows[0][0] and after[2][-1] == before_rows[1][-1] and abs(volume(wing) - before_volume) / before_volume < 5e-2 and not invalid(doc), (before_rows, after))

# 3. cut the last panel
doc, wing = new_wing(2)
before_volume = volume(wing)
new = PS.splitPanel(wing.WingPanels[-1])
check("last panel cut: 3 panels, shape unchanged", len(wing.WingPanels) == 3 and abs(volume(wing) - before_volume) / before_volume < 5e-2 and not invalid(doc) and len(rib_names(doc)) == 4, (rib_names(doc), invalid(doc)))

# 4. panel with a root rib of its own: the new panel takes it, the old one shares the new junction
doc, wing = new_wing(2)
wing.WingPanels[1].RootRibShared = False
doc.recompute()
own = wing.WingPanels[1].OwnRootRib
old = wing.WingPanels[1]
new = PS.splitPanel(old)
check("cut panel with its own root rib: the new panel owns it, the old one shares the new junction",
      new.OwnRootRib is own and not new.RootRibShared and old.RootRibShared and old.Base is new.Ribs[-1] and old.PreviousPanel is new and not invalid(doc),
      (new.RootRibShared, old.RootRibShared, invalid(doc)))

# 5. cut, then remove the tip panel (segments follow)
doc, wing = new_wing(2)
PS.splitPanel(wing.WingPanels[0])
tip = wing.WingPanels[-1]
ok = tip.Proxy.prepareRemoval(tip)
if ok:
    doc.removeObject(tip.Name); doc.recompute()
check("after a cut, the tip panel can still be removed with its segment", ok and len(wing.WingPanels) == 2 and sketches(wing) == [2, 2, 2] and not invalid(doc), (sketches(wing), invalid(doc)))

# 6. refusals
doc, wing = new_wing(1)
panel = wing.WingPanels[0]
try:
    PS.splitPanel(panel, fraction=0.99); refused = False
except PS.SplitError:
    refused = True
check("a cut too close to an end is refused", refused)

print("ALL OK" if not failures else "FAILED: %s" % failures)
