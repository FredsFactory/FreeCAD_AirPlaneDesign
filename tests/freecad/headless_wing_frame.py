"""Run with ``freecadcmd`` (separate process). Roadmap step 8.0.1b: a lifting surface in a frame of its own (``App::Part``).

* ``wrapWing`` puts a wing and everything that belongs to it (ribs, panels, sketches, spar, comb, cavity outputs) in one
  container, changes no shape, and is one undo step; the ``Plane`` is not swallowed;
* the cavity outputs have a ``Panel`` link (new ones from the start, old ones from their label when the wing is framed);
* moving and rotating the frame moves the global placements and leaves the local geometry, the volumes and the planform
  quantities unchanged; save / reload keeps it;
* a wing that cannot be framed is refused with a reason and left as it is (shared objects, already framed);
* the example documents: every wing that can be framed gives the same shapes before and after, also moved;
* the facade functions.

Prints ``ALL OK``."""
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
import airplanedesign.modules.airPlaneWing.wingFrame as WF
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign import automation as A
from airplanedesign.modules.airPlanePlane.planeObject import Plane

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def kind(o):
    return type(getattr(o, "Proxy", None)).__name__


def invalid(doc):
    return sorted(o.Name for o in doc.Objects if "Invalid" in o.State)


def shapes(doc):
    out = {}
    for o in doc.Objects:
        if o.isDerivedFrom("Part::Feature") and not o.Shape.isNull():
            b = o.Shape.BoundBox
            out[o.Name] = [round(v, 4) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)] + [round(o.Shape.Volume, 3) if o.Shape.Solids else None]
    return out


def local_ribs(doc):
    return {o.Name: (tuple(round(v, 6) for v in o.Placement.Base), tuple(round(v, 6) for v in o.Placement.Rotation.Q)) for o in doc.Objects if kind(o) == "WingRib"}


def cavity_outputs(doc):
    return [o for o in doc.Objects if WF.CAVITY_LABEL.match(o.Label or "")]


ROWS = [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3, "cavity": 2.0}, {"span": 300, "tip_chord": 150, "ribs": 2}]

# ------------------------------------------------------------------------------------------ a built wing
doc = FreeCAD.newDocument("frame")
doc.UndoMode = 1
wing = WB.buildWing(doc, ROWS, profile="NACA 2412")
doc.recompute()
ST.addStructureProperty(wing)
ST.addSpar(wing, "strip", width=6.0, height=4.0, orientation="chord")
ST.addComb(wing, chord=60.0, lower=("meanline", -3.0), upper=("meanline", 3.0), slot_depth=3.0, side="bottom", orientation="chord")
doc.recompute()
plane = doc.addObject("App::DocumentObjectGroupPython", "Plane")
Plane(plane)
plane.Wings = [wing]
outputs = cavity_outputs(doc)
check("a cavity built by the wizard has three outputs, each with its Panel link from the start",
      len(outputs) == 3 and all("Panel" in o.PropertiesList and kind(o.Panel) == "WingPanel" for o in outputs), [(o.Label, "Panel" in o.PropertiesList) for o in outputs])
check("a new wing is in the global frame and can be framed", WF.frameOf(wing) is None and WF.canWrap(wing) is None, WF.canWrap(wing))
members = WF.membersOf(wing)
others = [o.Name for o in doc.Objects if o.Name not in members and not o.TypeId.startswith("App::Origin")]
check("the members are everything of the wing and not the Plane", others == [plane.Name], others)
before, before_ribs = shapes(doc), local_ribs(doc)
before_q = A.wing_quantities(wing.Name, document="frame")["quantities"]
objects = len(doc.Objects)

part = WF.wrapWing(wing)
doc.recompute()
check("the wing and its members are in the frame", all(WF.frameOf(o) is part for o in members.values()) and WF.frameOf(plane) is None, [o.Name for o in members.values() if WF.frameOf(o) is not part])
check("wrapping changes no shape, no local placement, nothing invalid", shapes(doc) == before and local_ribs(doc) == before_ribs and not invalid(doc), invalid(doc))
check("the frame is at the identity and is named after the wing", part.Placement.isIdentity() and part.Label == "%s frame" % wing.Label, (part.Label, part.Placement))
check("a second wrap is refused with a reason", WF.canWrap(wing) and "already in a frame" in WF.canWrap(wing))
try:
    WF.wrapWing(wing)
    again = False
except WF.FrameError:
    again = True
check("wrapWing raises FrameError for a wing already framed, nothing changes", again and shapes(doc) == before)
doc.undo()
doc.recompute()
check("ONE undo takes the frame away: no Part, the wing back in the global frame, the same shapes",
      not [o for o in doc.Objects if o.TypeId == "App::Part"] and WF.frameOf(wing) is None and shapes(doc) == before and len(doc.Objects) == objects, (len(doc.Objects), objects))
doc.redo()
doc.recompute()
part = next(o for o in doc.Objects if o.TypeId == "App::Part")
check("one redo gives the frame back with everything in it", all(WF.frameOf(o) is part for o in members.values()) and not invalid(doc))

# ---- move and rotate
frame = Placement(Vector(1000, 0, 80), Rotation(Vector(0, 0, 1), 20))
moved = A.set_frame_placement(wing.Name, position=(1000, 0, 80), axis=(0, 0, 1), angle=20, document="frame")
check("the facade moves the frame (one undo step)", moved["ok"] and not moved["invalid"] and part.Placement.isSame(frame, 1e-6), moved)
frame = frame.multiply(Placement(Vector(0, 0, 0), Rotation(Vector(1, 0, 0), 90)))  # the span now points up, as for a fin
part.Placement = frame
doc.recompute()
for o in members.values():
    o.touch()
doc.recompute()
check("moved and rotated, everything recomputed: same shapes, same local placements, nothing invalid", shapes(doc) == before and local_ribs(doc) == before_ribs and not invalid(doc), invalid(doc))
rib = next(o for o in doc.Objects if kind(o) == "WingRib")
check("a rib's global placement is the frame times its local one", rib.getGlobalPlacement().isSame(frame.multiply(rib.Placement), 1e-6))
after_q = A.wing_quantities(wing.Name, document="frame")["quantities"]
check("the planform quantities do not depend on where the frame is", all(abs(after_q[k] - before_q[k]) < 1e-9 * max(1.0, abs(before_q[k])) for k in before_q if k != "symmetric"))
listed = A.list_panels(wing.Name, document="frame")
check("list_panels names the frame", listed["frame"] == part.Name, listed.get("frame"))

# ---- save / reload
path = os.path.join(tempfile.mkdtemp(), "frame.FCStd")
doc.saveAs(path)
n_members = len(members)
FreeCAD.closeDocument(doc.Name)
reloaded = FreeCAD.openDocument(path)
reloaded.recompute()
p2 = next(o for o in reloaded.Objects if o.TypeId == "App::Part")
check("save / reload: the frame keeps its placement and its members, nothing invalid, same local shapes",
      p2.Placement.isSame(frame, 1e-6) and len(p2.Group) == n_members and not invalid(reloaded) and shapes(reloaded) == before, (len(p2.Group), n_members))
FreeCAD.closeDocument(reloaded.Name)

# ---- an old document: cavity outputs without a link
doc = FreeCAD.newDocument("oldcav")
wing = WB.buildWing(doc, ROWS, profile="NACA 2412")
doc.recompute()
for o in cavity_outputs(doc):
    o.removeProperty("Panel")  # a document saved before 8.0.1b
path = os.path.join(tempfile.mkdtemp(), "oldcav.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(path)
doc.UndoMode = 1
doc.recompute()
wing = next(o for o in doc.Objects if WF.isWing(o))
outputs = cavity_outputs(doc)
check("an old document: the cavity outputs have no link and are not found by the closure",
      len(outputs) == 3 and all(o.OutList == [] for o in outputs) and not {o.Name for o in outputs} & set(WF.membersOf(wing)))
ref = shapes(doc)
part = WF.wrapWing(wing)
doc.recompute()
check("framing it links the outputs from their label and puts them in the frame (migration)",
      all("Panel" in o.PropertiesList and WF.frameOf(o) is part for o in outputs), [(o.Label, WF.frameOf(o)) for o in outputs])
check("and no shape changed", shapes(doc) == ref and not invalid(doc))
part.Placement = Placement(Vector(0, 500, 0), Rotation(Vector(0, 0, 1), 90))
doc.recompute()
shell = next(o for o in outputs if o.Name.startswith("Shell"))
check("the cavity outputs follow the frame (global placement of the shell = frame x local)", shell.getGlobalPlacement().isSame(part.Placement.multiply(shell.Placement), 1e-6))
FreeCAD.closeDocument(doc.Name)

# ---- wings that cannot be framed
doc = FreeCAD.newDocument("refuse")
w1 = WB.buildWing(doc, ROWS[:1], profile="NACA 2412", name="One")
w2 = WB.buildWing(doc, ROWS[:1], profile="NACA 2412", name="Two")
doc.recompute()
check("two independent wings can each have a frame", WF.canWrap(w1) is None and WF.canWrap(w2) is None)
WF.wrapWing(w1)
check("framing one wing leaves the other alone", WF.frameOf(w2) is None and WF.canWrap(w2) is None)
w3 = WB.buildWing(doc, ROWS[:1], profile="NACA 2412", name="Three")
w3.WingEdges = [w2]  # a link from the third wing to the second: they now share objects
doc.recompute()
reason = WF.canWrap(w3)
check("a wing that shares objects with another is refused with the name of the other", reason and "shares objects" in reason, reason)
before = shapes(doc)
try:
    WF.wrapWing(w3)
    raised = False
except WF.FrameError:
    raised = True
check("wrapWing refuses it, raising FrameError, and touches nothing (no Part added)", raised
      and len([o for o in doc.Objects if o.TypeId == "App::Part"]) == 1 and shapes(doc) == before, [o.Name for o in doc.Objects if o.TypeId == "App::Part"])
for label, answer in (("a wing already framed", A.wrap_wing_in_frame(w1.Name, document="refuse")), ("a document that is not open", A.wrap_wing_in_frame("One", document="nope")),
                      ("a wing that shares objects", A.wrap_wing_in_frame(w3.Name, document="refuse")),
                      ("a placement for a wing without a frame", A.set_frame_placement(w2.Name, document="refuse")),
                      ("an axis that is null", A.set_frame_placement(w1.Name, axis=(0, 0, 0), document="refuse"))):
    check("facade, %s: refused with a message" % label, answer["ok"] is False and answer["error"], answer)
FreeCAD.closeDocument(doc.Name)

# ---- the facade on a fresh wing
doc = FreeCAD.newDocument("facade")
made = A.create_wing({"rows": ROWS, "profile": "NACA 2412"}, document="facade")
wrapped = A.wrap_wing_in_frame(made["wing"], document="facade")
check("the facade frames a wing and reports the frame and the number of members", wrapped["ok"] and wrapped["members"] > 10 and not wrapped["invalid"], wrapped)
check("the facade moves it", A.set_frame_placement(made["wing"], position=(0, 0, 500), axis=(1, 0, 0), angle=90, document="facade")["ok"])
FreeCAD.closeDocument(doc.Name)

# ---- the example documents
framed, refused = 0, []
for name in sorted(os.listdir(os.path.join(ROOT, "examples"))):
    if not name.endswith(".FCStd"):
        continue
    d = FreeCAD.openDocument(os.path.join(ROOT, "examples", name))
    d.recompute()
    for w in [o for o in d.Objects if WF.isWing(o)]:
        why = WF.canWrap(w)
        if why:
            refused.append((name, w.Name, why[:80]))
            continue
        for o in WF.membersOf(w).values():
            o.touch()  # the file holds the shapes of the release that saved it
        d.recompute()
        ref, refribs = shapes(d), local_ribs(d)
        part = WF.wrapWing(w)
        d.recompute()
        ok_wrapped = shapes(d) == ref and local_ribs(d) == refribs
        part.Placement = Placement(Vector(0, 200, 30), Rotation(Vector(0, 0, 1), 15))
        for o in WF.membersOf(w).values():
            o.touch()
        d.recompute()
        ok_moved = shapes(d) == ref and local_ribs(d) == refribs
        check("%s / %s: framed, then moved and rotated: same shapes and local placements" % (name, w.Name), ok_wrapped and ok_moved, (ok_wrapped, ok_moved))
        framed += 1
    FreeCAD.closeDocument(d.Name)
check("wings of the examples framed: %d; refused with a reason: %s" % (framed, refused), framed >= 4 and all(r[2] for r in refused))

# ------------------------------------------------------------------------------------------ seats of a fuselage
class Fuselage:  # stands for the fuselage, which links all the wings for their seats
    def __init__(self, obj):
        obj.Proxy = self
        obj.addProperty("App::PropertyLinkListGlobal", "Seats", "Fuselage")


doc = FreeCAD.newDocument("seats")
first = WB.buildWing(doc, ROWS, profile="NACA 2412")
second = WB.buildWing(doc, ROWS, profile="NACA 0012")
doc.recompute()
parts = [WF.wrapWing(first), WF.wrapWing(second)]
fuselage = doc.addObject("App::FeaturePython", "Fuselage")
Fuselage(fuselage)
fuselage.Seats = [first, second]
ST.addStructureProperty(first)
ST.addSpar(first, "strip", width=6.0, height=4.0, orientation="chord")
doc.recompute()
spar = next(o for o in doc.Objects if kind(o) == "WingSpar")
check("with a fuselage on two wings, a spar added to one of them goes in its frame", WF.frameOf(spar) is parts[0], WF.frameOf(spar))
check("the fuselage is a member of neither wing", all(fuselage.Name not in WF.membersOf(w) and WF.frameOf(fuselage) is None for w in (first, second)))

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
