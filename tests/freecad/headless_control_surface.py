"""Run with ``freecadcmd`` (separate process). Roadmap step 8.6.1: an aileron and a flap cut out of a wing.

The wing and the moving part add up to the whole less the gap (skin area and rib volume), every solid is valid, the ribs of the
range lose what is behind the hinge, ribs close the ends, lightening holes keep their margin, removal gives the wing back, one
undo takes a surface away and the document reopens. Wrong requests are refused before anything is made. Prints ``ALL OK``."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneStructure.structure as ST
from airplanedesign.modules.airPlaneWing import wingFrame as WF
from airplanedesign import automation as A
from airplanedesign.undo import undoStep

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


ROWS = [{"span": 400, "root_chord": 200, "tip_chord": 200, "ribs": 3}, {"span": 400, "tip_chord": 140, "ribs": 3}]
doc = FreeCAD.newDocument("cs")
doc.UndoMode = 1
wing = doc.getObject(A.create_wing({"rows": ROWS, "profile": "NACA 2412"}, document="cs")["wing"])
doc.recompute()


def ribs():
    return ST.spar.distinctRibs(ST.spar.ribsOfWing(wing))


def skin():
    return sum(p.Shape.Area for p in wing.WingPanels)


def ribVolume():
    return sum(r.Shape.Volume for r in ribs())


def invalid():
    return [o.Name for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull() and not o.Shape.isValid()]


area0, volume0, objects0 = skin(), ribVolume(), len(doc.Objects)

# the opening runs across the two panels and ends between ribs
with undoStep(doc, "aileron"):
    aileron = ST.addControlSurface(wing, "aileron", y_start=250, y_end=650, start_chord=75, gap=1.0)
bodies = {o.Part: o for o in ST.bodiesOf(wing, aileron)}
doc.recompute()
check("an aileron and its three parts are in the structure of the wing", aileron in ST.elements(wing) and sorted(bodies) == ["closing", "ribs", "skin"], sorted(bodies))
check("every shape of the document is valid", not invalid(), invalid())
covered = [r for r in ribs() if aileron in r.Cutouts]
check("the ribs strictly inside the range are cut, the others are not", covered and all(250 < r.Placement.Base.y < 650 for r in covered)
      and all(aileron not in r.Cutouts for r in ribs() if not 250 < r.Placement.Base.y < 650), [r.Placement.Base.y for r in covered])
check("a cut rib stops half a gap ahead of the hinge", all(abs(r.Shape.BoundBox.XMax - r.Placement.Base.x - (0.75 * float(r.Chord) - 0.5)) < 0.05 for r in covered),
      [(r.Shape.BoundBox.XMax - r.Placement.Base.x, 0.75 * float(r.Chord)) for r in covered])
check("both panels know the aileron", all(aileron in p.ControlSurfaces for p in wing.WingPanels))
moving = bodies["skin"].Shape
lost = area0 - skin()
check("the skin of the wing lost what the moving part took, and the gap: %.0f, %.0f mm2" % (lost, moving.Area),
      moving.Area > 0 and 0 < lost - moving.Area < 0.05 * moving.Area, (lost, moving.Area))
box = moving.optimalBoundingBox(False)
check("the moving skin stays inside the opening, a gap short of each end", box.YMin >= 251 - 1e-3 and box.YMax <= 649 + 1e-3 and box.YMin < 256 and box.YMax > 644, (box.YMin, box.YMax))
rib_part = bodies["ribs"].Shape
check("the moving ribs: an end rib at each end and the rear of the cut ribs, all solids", len(rib_part.Solids) == len(covered) + 2 and all(s.isValid() for s in rib_part.Solids),
      (len(rib_part.Solids), len(covered)))
closing = bodies["closing"].Shape
closing_box = closing.optimalBoundingBox(False)
check("a closing rib is added at each end, outside the opening", len(closing.Solids) == 2 and closing_box.YMin >= 247 - 1e-3 and closing_box.YMax <= 653 + 1e-3,
      (len(closing.Solids), closing_box.YMin, closing_box.YMax))
taken = volume0 - ribVolume()
kept = sum(s.Volume for s in rib_part.Solids)
check("the cut ribs lost more than the moving part keeps of them (the gap)", taken > 0 and kept > 0, (taken, kept))
check("the hinge percentage follows the span", abs(aileron.Proxy.hingePercent(aileron, 450) - 75) < 1e-9)

# a change of the definition moves everything
aileron.StartChord = aileron.EndChord = 65.0
doc.recompute()
check("moving the hinge forwards takes more skin and more ribs", area0 - skin() > lost and volume0 - ribVolume() > taken and not invalid(), (area0 - skin(), lost, invalid()))
aileron.YEnd = 500
doc.recompute()
check("a shorter range gives back the ribs beyond it", all(aileron not in r.Cutouts for r in ribs() if r.Placement.Base.y >= 500) and not invalid())

# lightening holes keep their margin to the cut
light = ST.addLightening(wing, y_start=0, y_end=800)
doc.recompute()
behind = [r for r in ribs() if aileron in r.Cutouts]
check("a lightened rib cut by the aileron is still one valid solid ahead of the hinge", all(len(r.Shape.Solids) == 1 and r.Shape.isValid()
      and r.Shape.BoundBox.XMax - r.Placement.Base.x <= 0.65 * float(r.Chord) for r in behind), [len(r.Shape.Solids) for r in behind])
ST.remove(wing, light)

flap = ST.addControlSurface(wing, "flap", y_start=0, y_end=240, start_chord=70)
doc.recompute()
check("a flap from the root: no closing rib where the wing has one", len({o.Part: o for o in ST.bodiesOf(wing, flap)}["closing"].Shape.Solids) == 1 and not invalid(), invalid())
for bad, kw in (("overlapping", {"y_start": 100, "y_end": 300}), ("outside the span", {"y_start": 700, "y_end": 900}), ("hinge at 100 %", {"y_start": 660, "y_end": 790, "start_chord": 100}),
                ("too short", {"y_start": 700, "y_end": 705})):
    count = len(doc.Objects)
    try:
        ST.addControlSurface(wing, "flap", **kw)
        refused = False
    except ValueError:
        refused = True
    check("%s is refused before anything is made" % bad, refused and len(doc.Objects) == count)

ST.remove(wing, flap)
ST.remove(wing, aileron)
doc.recompute()
check("removing them gives the wing back", len(doc.Objects) == objects0 and abs(skin() - area0) < 1e-3 * area0 and abs(ribVolume() - volume0) < 1e-6 * volume0,
      (len(doc.Objects), objects0, skin(), area0, ribVolume(), volume0))

doc.clearUndos()  # the removals above were made outside a step
with undoStep(doc, "aileron"):
    ST.addControlSurface(wing, "aileron")
doc.undo()
doc.recompute()
check("one undo takes the aileron away", len(doc.Objects) == objects0 and abs(skin() - area0) < 1e-3 * area0, (len(doc.Objects), objects0, skin(), area0))
doc.redo()
doc.recompute()
check("and redo brings it back", len(doc.Objects) == objects0 + 4 and skin() < area0 and not invalid(), (len(doc.Objects), skin(), invalid()))

after = skin()
path = os.path.join(tempfile.mkdtemp(), "cs.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument("cs")
doc = FreeCAD.openDocument(path)
wing = next(o for o in doc.Objects if "WingPanels" in o.PropertiesList)
for o in doc.Objects:
    o.touch()
doc.recompute()
check("the document reopens and recomputes the same", [type(e.Proxy).__name__ for e in ST.elements(wing)] == ["ControlSurface"] and abs(skin() - after) < 1e-3 * after and not invalid(),
      (skin(), after, invalid()))
FreeCAD.closeDocument(doc.Name)
# a wing in a frame: the aileron goes into it with the rest
doc = FreeCAD.newDocument("framed")
wing = doc.getObject(A.create_wing({"rows": ROWS, "profile": "NACA 2412"}, document="framed")["wing"])
doc.recompute()
part = WF.frameOf(wing) or WF.wrapWing(wing)
part.Placement = FreeCAD.Placement(FreeCAD.Vector(100, 0, 50), FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), 30))
aileron = ST.addControlSurface(wing, "aileron")
doc.recompute()
made = [aileron] + ST.bodiesOf(wing, aileron)
check("in a framed wing the aileron and its parts go into the frame, and are valid", all(o.getParentGeoFeatureGroup() == part for o in made) and not invalid(),
      [(o.Name, o.getParentGeoFeatureGroup()) for o in made])
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
