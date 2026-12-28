"""Run with ``freecadcmd`` (separate process). Roadmap 8.0.0, SPIKE: can a lifting surface live in an ``App::Part`` (its
local frame) that is moved and rotated?

A measuring instrument, not a feature: it builds a wing with a spar, a comb and a cavity, a ``Plane`` that links it,
wraps everything in an ``App::Part`` and asks what follows. ``PASS`` / ``FAIL`` are the questions; ``FINDING`` lines
are what the next steps must know. Prints ``ALL OK`` when every question was answered as the design needs."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from FreeCAD import Placement, Rotation, Vector

import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign.modules.airPlanePlane.planeObject import Plane

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def finding(text):
    print("FINDING " + text, flush=True)


def kind(o):
    return type(getattr(o, "Proxy", None)).__name__


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def volumes(doc):
    return {o.Name: round(o.Shape.Volume, 4) for o in doc.Objects
            if o.isDerivedFrom("Part::Feature") and not o.Shape.isNull() and o.Shape.Solids}


def local_placements(doc):
    return {o.Name: (tuple(round(v, 6) for v in o.Placement.Base), tuple(round(v, 6) for v in o.Placement.Rotation.Q))
            for o in doc.Objects if kind(o) == "WingRib"}


def build():
    doc = FreeCAD.newDocument("spike")
    rows = [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3, "cavity": 2.0},
            {"span": 300, "tip_chord": 150, "ribs": 2}]
    wing = WB.buildWing(doc, rows, profile="NACA 2412")
    doc.recompute()
    ST.addStructureProperty(wing)
    spar = ST.addSpar(wing, "strip", width=6.0, height=4.0, orientation="chord")
    comb = ST.addComb(wing, chord=60.0, lower=("meanline", -3.0), upper=("meanline", 3.0), slot_depth=3.0, side="bottom", orientation="chord")
    doc.recompute()
    plane = doc.addObject("App::DocumentObjectGroupPython", "Plane")
    Plane(plane)
    return doc, wing, plane, spar, comb


# ------------------------------------------------------------------------------------------ A. the reference
doc, wing, plane, spar, comb = build()
base_volumes = volumes(doc)
base_placements = local_placements(doc)
check("reference: the wing, a spar, a comb and a cavity are built, nothing invalid", len(base_volumes) >= 6 and not invalid(doc), (len(base_volumes), invalid(doc)))
finding("the wing document has %d objects (%d with a solid); kinds: %s" % (
    len(doc.Objects), len(base_volumes), sorted({kind(o) if kind(o) != "NoneType" else o.TypeId for o in doc.Objects})))


def members_of(wing):
    """What belongs to a wing: the closure of the links, out and in, of the wing and of each of its panels and ribs
    (the shell, the skin and the cavity void are only reachable from a panel, not from the wing)."""
    seen, todo = {}, [wing]
    while todo:
        o = todo.pop()
        # a Plane links all its wings (and a Part is a frame): neither belongs to a wing, and following them would join wings
        if o.Name in seen or o.TypeId.startswith("App::Origin") or o.TypeId in ("App::Line", "App::Plane", "App::Part") or kind(o) == "Plane":
            continue
        seen[o.Name] = o
        todo += list(o.OutList) + list(o.InList)
    # the cavity outputs (CavityVoid, HollowShell, OuterSkin) are plain frozen shapes with NO link at all: only their
    # label "(WingPanel0)" ties them to a panel. Finding them is a convention today; 8.0.1b should give them a link.
    labels = {o.Label for o in seen.values() if kind(o) == "WingPanel"}
    for o in wing.Document.Objects:
        if o.Name not in seen and o.TypeId == "Part::Feature" and not o.InList and not o.OutList \
                and any(o.Label.endswith("(%s)" % lab) for lab in labels):
            seen[o.Name] = o
    return seen


wing_members = members_of(wing)
by_wing_only = set(o.Name for o in wing.OutListRecursive) | set(o.Name for o in wing.InListRecursive) | {wing.Name}
finding("objects of the wing by links from the Wing alone: %d; by the closure over panels and ribs: %d; the document has %d (one is the Plane)" % (
    len(by_wing_only), len(wing_members), len(doc.Objects)))
finding("missed by following the links of the Wing alone (found by label only): %s" % sorted(set(wing_members) - by_wing_only))
check("the closure over links finds the whole wing, the Plane being the only other object (the Plane links it but is not part of it)",
      set(wing_members) | {plane.Name} == {o.Name for o in doc.Objects}, sorted({o.Name for o in doc.Objects} - set(wing_members) - {plane.Name}))
check("the Plane is NOT swallowed by the closure through its Wings link", plane.Name not in wing_members)

# ------------------------------------------------------------------------------------------ B. wrap in a Part
part = doc.addObject("App::Part", "WingPart")
movable = list(wing_members.values())
finding("moving %d objects into the Part" % len(movable))
try:
    part.Group = movable
    wrapped = True
except Exception as exc:  # noqa: BLE001
    wrapped = False
    finding("wrapping failed: %s" % exc)
check("the objects of the wing can be put in an App::Part", wrapped)
doc.recompute()
check("wrapped, recomputed: nothing invalid", not invalid(doc), invalid(doc))
now = volumes(doc)
check("wrapped: every volume is unchanged", now == base_volumes, {k: (v, now.get(k)) for k, v in base_volumes.items() if now.get(k) != v})
check("wrapped: the local placements of the ribs are unchanged", local_placements(doc) == base_placements)

# ------------------------------------------------------------------------------------------ C. move and rotate
frame = Placement(Vector(100, 50, 20), Rotation(Vector(0, 0, 1), 30)).multiply(Placement(Vector(0, 0, 0), Rotation(Vector(1, 0, 0), 90)))
part.Placement = frame
doc.recompute()
check("moved and rotated: nothing invalid", not invalid(doc), invalid(doc))
check("moved: the volumes are unchanged", volumes(doc) == base_volumes)
check("moved: the LOCAL placements of the ribs are unchanged (the engine still works in its own frame)", local_placements(doc) == base_placements)
ribs = sorted([o for o in doc.Objects if kind(o) == "WingRib"], key=lambda r: r.Placement.Base.y)
worst = 0.0
for r in ribs:
    worst = max(worst, r.getGlobalPlacement().Base.distanceToPoint(frame.multiply(r.Placement).Base))
check("a rib's global placement is the frame times its local one (largest gap %.2e mm)" % worst, worst < 1e-6, worst)
root_z, tip_z = ribs[0].getGlobalPlacement().Base.z, ribs[-1].getGlobalPlacement().Base.z
check("with the frame turned 90 degrees about X the span points up (tip %.0f mm above the root)" % (tip_z - root_z), tip_z > root_z + 500, (root_z, tip_z))
for o in movable:
    o.touch()
doc.recompute()
check("a forced recompute of every object of the moved wing (spar, comb, cavity, skin included) keeps the local geometry and stays valid",
      local_placements(doc) == base_placements and volumes(doc) == base_volumes and not invalid(doc))

# ------------------------------------------------------------------------------------------ D. links across the scope
try:
    plane.Wings = [wing]
    linked = True
except Exception as exc:  # noqa: BLE001
    linked = False
    finding("Plane.Wings = [wing in a Part] raises: %s" % exc)
check("a Plane (outside the Part) can link the wing that is inside it", linked)
try:
    plane.Group = [part]
    grouped = True
except Exception as exc:  # noqa: BLE001
    grouped = False
    finding("Plane.Group = [Part] raises: %s" % exc)
check("a Plane can contain the Part of a wing", grouped)
doc.recompute()
check("with the Plane links: nothing invalid", not invalid(doc), invalid(doc))

# ------------------------------------------------------------------------------------------ E. new objects land where?
before = set(o.Name for o in doc.Objects)
ST.addComb(wing, chord=120.0, lower=("meanline", -3.0), upper=("meanline", 3.0), slot_depth=3.0, side="top", orientation="chord")
doc.recompute()
fresh = [o for o in doc.Objects if o.Name not in before]
outside = [o.Name for o in fresh if o.getParentGeoFeatureGroup() is None]
finding("a structure element created after the wrapping: %d new objects, %d outside the Part: %s" % (len(fresh), len(outside), outside))
finding("=> 8.0.1c: the creation commands must add what they create to the Part of the wing (today they do not: expected, not a flaw of the design)")
check("(whatever the answer above, the document stays valid)", not invalid(doc), invalid(doc))

# ------------------------------------------------------------------------------------------ F. save / reload
path = os.path.join(tempfile.mkdtemp(), "spike.FCStd")
doc.saveAs(path)
saved_placement = Placement(part.Placement)
rib_count = len([o for o in doc.Objects if kind(o) == "WingRib"])
FreeCAD.closeDocument(doc.Name)
again = FreeCAD.openDocument(path)
again.recompute()
p2 = next(o for o in again.Objects if o.TypeId == "App::Part")
check("save / reload: the Part keeps its placement", p2.Placement.isSame(saved_placement, 1e-6))
check("save / reload: nothing invalid, the same number of ribs", not invalid(again) and len([o for o in again.Objects if kind(o) == "WingRib"]) == rib_count, invalid(again))
check("save / reload: the local placements of the original ribs are unchanged", all(local_placements(again).get(k) == v for k, v in base_placements.items()))

# ------------------------------------------------------------------------------------------ G. undo of the move
again.UndoMode = 1
before_move = Placement(p2.Placement)
again.openTransaction("move the wing")
p2.Placement = Placement()
again.commitTransaction()
again.recompute()
again.undo()
again.recompute()
check("undo of a move of the Part restores its placement, nothing invalid", p2.Placement.isSame(before_move, 1e-6) and not invalid(again), p2.Placement)
FreeCAD.closeDocument(again.Name)

# ------------------------------------------------------------------------------------------ H. a real example
import shutil

folder = tempfile.mkdtemp()
copy = os.path.join(folder, "HawkerTempest.FCStd")
shutil.copy(os.path.join(ROOT, "examples", "HawkerTempest.FCStd"), copy)
ex = FreeCAD.openDocument(copy)
ex.recompute()
ex_before = volumes(ex)
ex_wings = [o for o in ex.Objects if "WingPanels" in o.PropertiesList]
mine = members_of(ex_wings[0])
others = members_of(ex_wings[1])
shared = sorted(set(mine) & set(others))
finding("HawkerTempest: %d wings; the first has %d objects, the second %d; shared by both: %s" % (len(ex_wings), len(mine), len(others), shared))
check("the two wings of the example share no object (each can have its own frame)", not shared, shared)
part1 = ex.addObject("App::Part", "WingPart")
part1.Group = list(mine.values())
ex.recompute()
check("example: wrapping the first wing changes no volume and nothing is invalid", volumes(ex) == ex_before and not invalid(ex), invalid(ex))
part1.Placement = Placement(Vector(0, 300, 40), Rotation(Vector(0, 0, 1), 15))
for o in mine.values():
    o.touch()
ex.recompute()
check("example: moved and rotated, forced recompute: same volumes, nothing invalid", volumes(ex) == ex_before and not invalid(ex), invalid(ex))
rib = next(o for o in mine.values() if kind(o) == "WingRib")
check("example: a rib's global placement follows the Part", rib.getGlobalPlacement().isSame(part1.Placement.multiply(rib.Placement), 1e-6))
FreeCAD.closeDocument(ex.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
