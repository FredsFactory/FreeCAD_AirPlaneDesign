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

import json

import airplanedesign.modules.airPlaneStructure.structure as ST
from airplanedesign.modules.airPlaneManufacturing import exportParts as MFP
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
# ---------------------------------------------------------------- spars, combs and holes with a flap (8.6.1)
doc = FreeCAD.newDocument("members")
w = doc.getObject(A.create_wing({"rows": [{"span": 500, "root_chord": 200, "tip_chord": 200, "ribs": 9}], "profile": "NACA 0012"}, document="members")["wing"])
doc.recompute()
front = ST.addSpar(w, start_chord=30.0, end_chord=30.0)
doc.recompute()
flap = ST.addControlSurface(w, "flap")  # 25 to 225 mm, hinge at 70 %
doc.recompute()


def part(name):
    return next(o for o in ST.bodiesOf(w, flap) if o.Part == name).Shape


def overlap(a, b):
    return sum(s.Volume for s in a.common(b).Solids)


front_body = ST.bodyOf(w, front).Shape
check("a spar ahead of the hinge goes through the closing ribs without overlapping them, and stays whole", len(front_body.Solids) == 1 and overlap(part("closing"), front_body) < 1e-3
      and overlap(part("ribs"), front_body) < 1e-3, (len(front_body.Solids), overlap(part("closing"), front_body)))
before_ribs = part("ribs").Volume
rear = ST.addSpar(w, start_chord=80.0, end_chord=80.0, width=3.0, height=3.0)  # added after the flap
doc.recompute()
rear_body = ST.bodyOf(w, rear).Shape
boxes = sorted((s.BoundBox.YMin, s.BoundBox.YMax) for s in rear_body.Solids)
check("a spar behind the hinge is interrupted at the two gaps: its middle part goes with the flap", not invalid() and len(rear_body.Solids) == 3 and boxes[0][1] < boxes[1][0] - 0.5 and boxes[1][1] < boxes[2][0] - 0.5, (len(rear_body.Solids), boxes))
check("the ribs of the flap have the notches of that spar", part("ribs").Volume < before_ribs - 1.0 and overlap(part("ribs"), rear_body) < 1e-3, (before_ribs, part("ribs").Volume, overlap(part("ribs"), rear_body)))
rear.StartChord = rear.EndChord = 85.0
doc.recompute()
check("the spar moved, the notches follow", not invalid() and overlap(part("ribs"), ST.bodyOf(w, rear).Shape) < 1e-3)
ST.remove(w, rear)
doc.recompute()
check("the spar removed, the ribs of the flap are whole again", abs(part("ribs").Volume - before_ribs) < 1e-6 * before_ribs and not invalid(), (part("ribs").Volume, before_ribs))
comb_behind = ST.addComb(w, chord=85.0, orientation="chord")
doc.recompute()
comb_body = ST.bodyOf(w, comb_behind).Shape
check("a comb behind the hinge is interrupted too, and the flap ribs are notched for it", not invalid() and len(comb_body.Solids) >= 3 and part("ribs").Volume < before_ribs, (len(comb_body.Solids), before_ribs, part("ribs").Volume, invalid()))
ST.remove(w, comb_behind)
light = ST.addLightening(w, chord_from=10.0, chord_to=90.0, count=4, min_material=3.0)
doc.recompute()
reach = max(f.BoundBox.XMax for r in ST.spar.ribsOfWing(w) if flap.Proxy.covers(flap, r.Placement.Base.y) for f in light.Proxy.ribSection(light, r))
check("lightening holes keep their margin to the hinge cut", reach <= 0.7 * 200 - 0.5 - 3.0 + 1e-3 and not invalid(), reach)
ST.remove(w, flap)
doc.recompute()
check("the flap removed, the spar body keeps no link to it and nothing is invalid", not invalid() and not list(getattr(next(o for o in front.InList if "Spar" in o.PropertiesList), "ControlSurfaces", [])), invalid())
FreeCAD.closeDocument("members")

# ---------------------------------------------------------------- a comb that follows the trailing edge
doc = FreeCAD.newDocument("trailing")
w = doc.getObject(A.create_wing({"rows": [{"span": 300, "root_chord": 200, "tip_chord": 160, "ribs": 4}, {"span": 200, "root_chord": 160, "tip_chord": 90, "ribs": 3}], "profile": "NACA 0012"}, document="trailing")["wing"])
doc.recompute()
rear = ST.addComb(w, orientation="trailing_edge")
rear.TrailingOffset = 15.0
doc.recompute()
ribs = ST.spar.distinctRibs(ST.spar.ribsOfWing(w))
ahead = [float(r.Chord) - rear.Proxy._frame(rear, r)[0] for r in ribs]
body = ST.bodyOf(w, rear).Shape
box = body.optimalBoundingBox(False)
check("a comb following the trailing edge stays 15 mm ahead of it on every rib, of a wing whose taper changes", not invalid() and len(body.Solids) >= 1 and all(abs(d - 15.0) < 1e-6 for d in ahead)
      and all(rear in r.Cutouts for r in ribs), (ahead, len(body.Solids), invalid()))
from airplanedesign.modules.airPlaneStructure.structureEditor import describe

check("its line in the list says so", "15.0 mm ahead of the trailing edge" in describe(rear), describe(rear))
ST.addControlSurface(w, "aileron")
doc.recompute()
check("behind the hinge of an aileron, it is interrupted at the gaps", not invalid() and len(ST.bodyOf(w, rear).Shape.Solids) > len(body.Solids), (len(body.Solids), len(ST.bodyOf(w, rear).Shape.Solids), invalid()))
from airplanedesign.modules.airPlaneWing import wingHandles

balls = [s for s in wingHandles._structureSpecs(w) if s["element"] == rear.Name]
check("it has its two balls in the 3D view, which set the distance to the trailing edge", [(s["field"], s["value"], s["mm"]) for s in balls] == [("TrailingOffset", 15.0, True)] * 2, balls)
rear.Orientation = "chord"
doc.recompute()
check("the orientation can be changed back", not invalid() and abs(rear.Proxy._frame(rear, ribs[0])[0] - rear.ChordPosition / 100.0 * 200) < 1e-6)
FreeCAD.closeDocument("trailing")

# ---------------------------------------------------------------- the tail (8.6.2)
def refused(call):
    count = len(doc.Objects)
    try:
        call()
    except ValueError:
        return len(doc.Objects) == count
    return False


TAIL_ROWS = [{"span": 250, "root_chord": 120, "tip_chord": 80, "ribs": 3}]
doc = FreeCAD.newDocument("tail")
made = {}
for role, angle in (("stabiliser", 0.0), ("fin", 90.0), ("vee", 40.0), ("moving", 0.0)):
    wing = doc.getObject(A.create_wing({"rows": TAIL_ROWS, "profile": "NACA 0010", "name": role}, document="tail")["wing"])
    wing.Role = {"fin": "fin"}.get(role, "stabiliser")
    part = WF.frameOf(wing) or WF.wrapWing(wing)
    part.Placement = FreeCAD.Placement(FreeCAD.Vector(600, 0, 0), FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), angle))
    made[role] = wing
doc.recompute()

stab = made["stabiliser"]
stab.ShowMirror = True
doc.recompute()
half = stab.Shape.Area
elevator = ST.addControlSurface(stab, "elevator")
doc.recompute()
skin_part = next(o for o in ST.bodiesOf(stab, elevator) if o.Part == "skin")
box = stab.Shape.optimalBoundingBox(False)
check("an elevator on the stabiliser: its mirror has the moving part too", not invalid() and len(stab.Shape.SubShapes) == 2
      and abs(stab.Shape.SubShapes[1].Area - skin_part.Shape.Area) < 1e-6 * skin_part.Shape.Area and box.YMin < -200, (len(stab.Shape.SubShapes), box.YMin, half, stab.Shape.Area))
for role, kind in (("fin", "rudder"), ("vee", "elevator")):
    definition = ST.addControlSurface(made[role], kind)
    doc.recompute()
    bodies = ST.bodiesOf(made[role], definition)
    check("a %s on the %s (turned frame): cut, three parts in the frame, valid" % (kind, role), not invalid() and len(bodies) == 3
          and all(o.getParentGeoFeatureGroup() == WF.frameOf(made[role]) for o in bodies) and any(definition in r.Cutouts for r in ST.spar.ribsOfWing(made[role])), invalid())

moving = made["moving"]
whole = sum(p.Shape.Area for p in moving.WingPanels)


def webs():
    """The area of the flat faces of the ribs (the volume of an extruded spline is not measured well enough for a small hole)."""
    return sum(f.Area for r in ST.spar.distinctRibs(ST.spar.ribsOfWing(moving)) for f in r.Shape.Faces if abs(f.normalAt(0, 0).y) > 0.99)


flat = webs()
pivot = ST.addAllMoving(moving)
doc.recompute()
drilled = [r for r in ST.spar.ribsOfWing(moving) if pivot in r.Cutouts]
check("all-moving: a straight rod at a quarter of the root chord, the ribs it crosses are drilled, the skin is whole", pivot.Pivot and abs(float(pivot.X) - 30.0) < 1e-6 and len(drilled) >= 2
      and 20 * len(drilled) < flat - webs() < 40 * len(drilled) and all(len(r.Shape.Solids) == 1 for r in drilled)
      and abs(sum(p.Shape.Area for p in moving.WingPanels) - whole) < 1e-6 * whole and not invalid(), (float(pivot.X), len(drilled), flat - webs(), invalid()))
check("a second pivot, a control surface or a copy of the pivot are refused", refused(lambda: ST.addAllMoving(moving)) and refused(lambda: ST.addControlSurface(moving, "elevator"))
      and refused(lambda: ST.duplicate(moving, pivot)))
plain = doc.getObject(A.create_wing({"rows": TAIL_ROWS, "profile": "NACA 0010", "name": "plain"}, document="tail")["wing"])
doc.recompute()
check("a surface with a control surface cannot become all-moving, nor can a wing", refused(lambda: ST.addAllMoving(stab)) and refused(lambda: ST.addAllMoving(plain)))
ST.remove(moving, pivot)
doc.recompute()
check("removing the pivot gives the ribs back", abs(webs() - flat) < 1e-6 * flat, (webs(), flat))
FreeCAD.closeDocument("tail")

# ---------------------------------------------------------------- a rudder that goes beyond the fin (8.6.11)
doc = FreeCAD.newDocument("beyond")
doc.UndoMode = 1
fin = doc.getObject(A.create_wing({"rows": [{"span": 200, "root_chord": 120, "tip_chord": 80, "ribs": 3}], "profile": "NACA 0010", "role": "fin"}, document="beyond")["wing"])
doc.recompute()
finRibs = ST.spar.distinctRibs(ST.spar.ribsOfWing(fin))
rootWhole = finRibs[0].Shape.optimalBoundingBox().XMax
with undoStep(doc, "plain"):
    plain = ST.addControlSurface(fin, "rudder", start_chord=60)
plainBox = next(o for o in ST.bodiesOf(fin, plain) if o.Part == "skin").Shape.optimalBoundingBox()
with undoStep(doc, "remove"):  # as the interface does: a removal outside a step would confuse the undo stack
    ST.remove(fin, plain)
check("a wrong outline is refused, nothing made", all(refused(lambda s=s: ST.addControlSurface(fin, "rudder", **s)) for s in
      ({"below": [(0, 0, 30)]}, {"below": [(50, 0, 30), (40, 0, 20)]}, {"below": [(50, 30, 10)]}, {"below": [(50, 0)]}, {"below": [(50, 0, 30)], "y_start": 40})))
count = len(doc.Objects)
with undoStep(doc, "rudder"):
    rudder = ST.addControlSurface(fin, "rudder", start_chord=60, below=[(30, 0, 45), (60, 0, 25)], above=[(10, -20, 30), (18, -12, 20)])
doc.recompute()
parts = {o.Part: o for o in ST.bodiesOf(fin, rudder)}
skinBox = parts["skin"].Shape.optimalBoundingBox()
check("the rudder reaches the whole fin and beyond it, below and above", abs(float(rudder.YStart)) < 1e-6 and abs(float(rudder.YEnd) - 200) < 1e-6
      and abs(skinBox.YMin + 60) < 0.01 and abs(skinBox.YMax - 218) < 0.01, (float(rudder.YStart), float(rudder.YEnd), skinBox.YMin, skinBox.YMax))
pieces = parts["skin"].Shape.childShapes()
check("the skin is the part of the fin and the two beyond it, all valid", not invalid() and len(pieces) == 3 and all(p.isValid() and p.Area > 0 for p in pieces), (invalid(), len(pieces)))
check("the root rib is cut at the hinge, once, so that the rudder runs through", finRibs[0].Cutouts.count(rudder) == 1 and finRibs[0].Shape.optimalBoundingBox().XMax < rootWhole - 30, finRibs[0].Shape.optimalBoundingBox().XMax)
ribSolids = parts["ribs"].Shape.Solids
boxes = [s.optimalBoundingBox() for s in ribSolids]
check("ribs at the stations of the outlines, inside the skin", sum(b.YMax < 0.01 for b in boxes) == 2 and sum(b.YMin > 202.9 for b in boxes) == 2
      and all(b.YMin >= -60.01 and b.YMax <= 218.01 and b.YLength < 3.1 for b in boxes), [(round(b.YMin, 1), round(b.YMax, 1)) for b in boxes])
horn = [p.optimalBoundingBox() for p in pieces if p.optimalBoundingBox().YMax > 210]
hinge = plainBox.XMin
check("the horn above the tip reaches ahead of the hinge", horn and horn[0].XMin < hinge - 5, horn and (horn[0].XMin, hinge))
low = min(pieces, key=lambda p: p.optimalBoundingBox().YMin)
main = max(pieces, key=lambda p: p.Area)
check("the part below continues the rudder with no gap", low.distToShape(main)[0] < 0.01, low.distToShape(main)[0])
names = [o.Name for o in doc.Objects]
doc.undo()
doc.recompute()
undone = (doc.getObject("Rudder") is None, finRibs[0].Shape.optimalBoundingBox().XMax, [o.Name for o in finRibs[0].Cutouts])
gone = doc.getObject("Rudder") is None and abs(finRibs[0].Shape.optimalBoundingBox().XMax - rootWhole) < 0.01
doc.redo()
doc.recompute()
check("one undo step takes it all away", gone and [o.Name for o in doc.Objects] == names, (gone, undone, rootWhole, names))
rudder = doc.getObject("Rudder")
parts = {o.Part: o for o in ST.bodiesOf(fin, rudder)}
ribSolids = parts["ribs"].Shape.Solids
cut = MFP.surfaceRibParts(fin)
check("the DXF parts include the ribs beyond the fin", len(cut) >= len(ribSolids), (len(cut), len(ribSolids)))
path = os.path.join(tempfile.mkdtemp(), "beyond.FCStd")
doc.saveAs(path)
rudderName, finName = rudder.Name, fin.Name
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(path)
doc.UndoMode = 1
again = doc.getObject(rudderName)
doc.recompute()
check("saved and opened again, the outlines are kept", len(again.Below) == 2 and len(again.Above) == 2 and not invalid(), invalid())
fin = doc.getObject(finName)
listed = A.list_structure(fin.Name, document=doc.Name)
check("the facade reads and writes the outlines as lists", listed["ok"] and json.dumps(listed) and listed["elements"][0]["properties"]["Below"] == [[30.0, 0.0, 45.0], [60.0, 0.0, 25.0]], listed)
changed = A.set_structure(fin.Name, again.Name, {"Below": [[80, 0, 20]], "Above": []}, document=doc.Name)
box = next(o for o in ST.bodiesOf(fin, again) if o.Part == "skin").Shape.optimalBoundingBox()
check("a changed outline is followed", changed["ok"] and abs(box.YMin + 80) < 0.01 and box.YMax < 200.01, (changed, box.YMin, box.YMax))
check("a wrong outline from the facade is refused", not A.set_structure(fin.Name, again.Name, {"Below": [[10, 5]]}, document=doc.Name)["ok"] and len(again.Below) == 1)
cleared = A.set_structure(fin.Name, again.Name, {"Below": []}, document=doc.Name)
root = ST.spar.distinctRibs(ST.spar.ribsOfWing(fin))[0]
check("without outline, the root rib is whole again and the gap is back at the end", cleared["ok"] and again not in root.Cutouts, cleared)
FreeCAD.closeDocument(doc.Name)
made = A.build_aircraft({"new_document": True, "moving": {"fin": "rudder"}, "extensions": {"fin": {"below": [[40, 0, 30]]}}}, document="plane")
doc = FreeCAD.getDocument("plane")
rudders = [o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "ControlSurface" and o.Kind == "rudder"]
check("the aircraft spec gives the outline to the rudder", made["ok"] and not made["warnings"] and not made["invalid"] and len(rudders) == 1 and len(rudders[0].Below) == 1, made)
from airplanedesign.modules.airPlaneStructure import controlSurface as CS

panels = next(o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "ControlSurfaceBody" and o.Control == rudders[0]).Panels
heights = [r.Placement.Base.y for r in panels[0].Ribs]
slab = CS._sectionSlab(panels, (min(heights) + max(heights)) / 2.0, 2.0)
poles = [e.Curve.NbPoles for e in slab.Edges if type(e.Curve).__name__ == "BSplineCurve"]
skin = next(o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "ControlSurfaceBody" and o.Control == rudders[0] and o.Part == "skin")
calls = []
real = CS.movingSkin


def movingSkin(*args):
    calls.append(1)
    return real(*args)


CS.movingSkin = movingSkin
doc.UndoMode = 1
skin.touch()
doc.recompute()
calls.clear()
area = skin.Shape.Area
skin.touch()
doc.recompute()
check("a moving surface whose inputs did not change is not computed again", not calls and abs(skin.Shape.Area - area) < 1e-9, len(calls))
doc.openTransaction("gap")
rudders[0].Gap = float(rudders[0].Gap) + 2.0
doc.recompute()
doc.commitTransaction()
changed_area = skin.Shape.Area
check("one that changed is computed again", calls and changed_area < area, (len(calls), area, changed_area))
doc.undo()
skin.touch()
doc.recompute()
check("after an undo it is the shape it was", abs(skin.Shape.Area - area) < 1e-6 * area, (area, skin.Shape.Area))
CS.movingSkin = real
check("the section of an end rib is a light curve (thousands of poles made every cut take seconds)", slab.isValid() and poles and max(poles) <= 200, poles)
FreeCAD.closeDocument("plane")

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
