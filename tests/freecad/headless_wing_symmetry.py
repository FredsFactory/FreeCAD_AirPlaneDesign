"""Run with ``freecadcmd`` (separate process). Roadmap step 8.0.2: symmetry of a lifting surface.

* ``Wing.Symmetric`` (default true: the modelled half and its mirror image) and ``Wing.ShowMirror`` (default false: nothing
  changes in a document); a fin is not symmetric;
* the mirror is COMPUTED: with ``ShowMirror`` the shape of the ``Wing`` is the mirror image of the panels about the root
  plane, volume of the mirror = volume of the half (so the whole is twice the half), it follows every change of the panels
  and disappears with the switches, also in a frame that was moved;
* the quantities use the total span and area when the surface is symmetric (``wing_quantities`` reads the property):
  a whole elliptic wing has the area pi c0 s / 2;
* old documents get the properties with no change of shape (the example documents checked);
* save / reload, undo, the facade.

Prints ``ALL OK``."""
import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui
import Part

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from FreeCAD import Placement, Rotation, Vector

import airplanedesign.modules.airPlaneWing.wingFrame as WF
import airplanedesign.modules.airPlaneWing.wingObject as WO
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign import automation as A

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def snapshot(doc):
    out = {}
    for o in doc.Objects:
        if o.isDerivedFrom("Part::Feature") and not o.Shape.isNull():
            b = o.Shape.BoundBox
            out[o.Name] = [round(v, 4) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)] + [round(o.Shape.Volume, 3) if o.Shape.Solids else None]
    return out


def invalid(doc):
    return sorted(o.Name for o in doc.Objects if "Invalid" in o.State)


def half_volume(wing):
    return sum(p.Shape.Volume for p in wing.WingPanels if not p.Shape.isNull())


def solids_volume(shape):
    """The volume of the solids of a compound, added: the ``Volume`` of a compound of solids that touch is not their sum."""
    return sum(s.Volume for s in shape.Solids)


ROWS = [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}, {"span": 300, "tip_chord": 150, "ribs": 2}]


def solid_wing(doc, rows=ROWS, **kw):
    wing = WB.buildWing(doc, rows, profile="NACA 2412", **kw)
    for p in wing.WingPanels:
        p.Solid = True
    doc.recompute()
    return wing


# ------------------------------------------------------------------------------------------ defaults and the mirror
doc = FreeCAD.newDocument("sym")
doc.UndoMode = 1
wing = solid_wing(doc)
check("a new wing is symmetric, shows no mirror and has no shape of its own (nothing changed in the model)",
      wing.Symmetric is True and wing.ShowMirror is False and wing.Shape.isNull(), (wing.Symmetric, wing.ShowMirror, wing.Shape.isNull()))
half = half_volume(wing)
check("the half has a volume (the panels are solids)", half > 1000, half)

doc.openTransaction("mirror")
wing.ShowMirror = True
doc.commitTransaction()
doc.recompute()
mirror = wing.Shape
check("with ShowMirror the wing has a shape: one mirrored solid per panel", not mirror.isNull() and len(mirror.Solids) == len(wing.WingPanels), (mirror.isNull(), len(mirror.Solids)))
check("mirrored volume = the volume of the half, so the whole is twice the half", abs(solids_volume(mirror) - half) < 1e-6 * half, (solids_volume(mirror), half))
hb = [p.Shape.BoundBox for p in wing.WingPanels]
mb = mirror.BoundBox
check("it is the image about the root plane (y -> -y): same X and Z ranges, Y from -tip to the root",
      abs(mb.XMin - min(b.XMin for b in hb)) < 1e-6 and abs(mb.XMax - max(b.XMax for b in hb)) < 1e-6 and abs(mb.ZMin - min(b.ZMin for b in hb)) < 1e-6
      and abs(mb.YMin + max(b.YMax for b in hb)) < 1e-6 and abs(mb.YMax) < 1e-6, (mb, max(b.YMax for b in hb)))
vertexes = wing.WingPanels[-1].Shape.Vertexes
sample = vertexes[len(vertexes) // 2].Point
check("a point of the half has its image on the mirror", mirror.distToShape(Part.Vertex(Vector(sample.x, -sample.y, sample.z)))[0] < 1e-6, sample)
check("the mirror is valid and nothing is invalid", mirror.isValid() and not invalid(doc), invalid(doc))

wing.WingPanels[0].IntermediateRibs = 6
doc.recompute()
check("it follows a change of the panels (more ribs): the volume of the mirror is the volume of the new half",
      abs(solids_volume(wing.Shape) - half_volume(wing)) < 1e-6 * half_volume(wing) and not invalid(doc), (solids_volume(wing.Shape), half_volume(wing)))
wing.WingPanels[1].TipTwist = 6.0
doc.recompute()
before_incidence = half_volume(wing)
doc.openTransaction("incidence")
wing.WingPanels[0].RootIncidence = 2.0
doc.commitTransaction()
doc.recompute()
check("and of the twist and the incidence", abs(solids_volume(wing.Shape) - half_volume(wing)) < 1e-6 * half_volume(wing) and abs(half_volume(wing) - before_incidence) > 1.0,
      (solids_volume(wing.Shape), half_volume(wing), before_incidence))
doc.undo()
doc.recompute()
check("an undo of the incidence is followed by the mirror (the half goes back, the mirror with it)",
      abs(half_volume(wing) - before_incidence) < 1e-6 * before_incidence and abs(solids_volume(wing.Shape) - before_incidence) < 1e-6 * before_incidence and not invalid(doc),
      (half_volume(wing), solids_volume(wing.Shape), before_incidence))
doc.redo()
doc.recompute()
check("and a redo", abs(solids_volume(wing.Shape) - half_volume(wing)) < 1e-6 * half_volume(wing) and abs(half_volume(wing) - before_incidence) > 1.0)
doc.openTransaction("mirror off")
wing.ShowMirror = False
doc.commitTransaction()
doc.recompute()
check("ShowMirror off in a transaction: no shape", wing.Shape.isNull())
doc.undo()
doc.recompute()
check("one undo gives the mirror back", not wing.Shape.isNull() and abs(solids_volume(wing.Shape) - half_volume(wing)) < 1e-6 * half_volume(wing))
wing.Symmetric = False
doc.recompute()
check("a wing that is not symmetric has no mirror, even with ShowMirror", wing.Shape.isNull())
wing.Symmetric = True
wing.ShowMirror = False
doc.recompute()
check("ShowMirror off: no shape again", wing.Shape.isNull())

# ---- in a frame that was moved
wing.ShowMirror = True
doc.recompute()
local = (round(solids_volume(wing.Shape), 4), [round(v, 4) for v in (wing.Shape.BoundBox.YMin, wing.Shape.BoundBox.YMax)])
part = WF.wrapWing(wing)
part.Placement = Placement(Vector(500, 200, 30), Rotation(Vector(0, 0, 1), 30))
for o in WF.membersOf(wing).values():
    o.touch()
doc.recompute()
check("in a frame that was moved and rotated the mirror is the same LOCAL shape and goes with the frame",
      (round(solids_volume(wing.Shape), 4), [round(v, 4) for v in (wing.Shape.BoundBox.YMin, wing.Shape.BoundBox.YMax)]) == local
      and wing.getGlobalPlacement().isSame(part.Placement.multiply(wing.Placement), 1e-6) and not invalid(doc), (local, invalid(doc)))

# ---- save / reload
path = os.path.join(tempfile.mkdtemp(), "sym.FCStd")
doc.saveAs(path)
volume = solids_volume(wing.Shape)
FreeCAD.closeDocument(doc.Name)
again = FreeCAD.openDocument(path)
again.recompute()
w2 = next(o for o in again.Objects if WF.isWing(o))
check("save / reload keeps the switches and the mirror", w2.Symmetric is True and w2.ShowMirror is True and abs(solids_volume(w2.Shape) - volume) < 1e-6 * volume and not invalid(again))
FreeCAD.closeDocument(again.Name)

# ------------------------------------------------------------------------------------------ quantities
doc = FreeCAD.newDocument("quant")
doc.UndoMode = 1
wing = WB.buildWing(doc, ROWS, profile="NACA 2412")
fin = WB.buildWing(doc, ROWS, profile="NACA 2412", role="fin", name="Fin")
doc.recompute()
check("a fin is built not symmetric, a wing is", fin.Symmetric is False and wing.Symmetric is True)
qw = A.wing_quantities(wing.Name, document="quant")["quantities"]
qh = A.wing_quantities(wing.Name, symmetric=False, document="quant")["quantities"]
qf = A.wing_quantities(fin.Name, document="quant")["quantities"]
check("the default reads the property: a wing has the total span and area, twice the half",
      qw["symmetric"] and abs(qw["span"] - 2 * qh["span"]) < 1e-9 and abs(qw["area"] - 2 * qh["area"]) < 1e-6, (qw["span"], qh["span"]))
check("the aspect ratio is b^2 / S with the TOTAL span", abs(qw["aspect_ratio"] - qw["span"] ** 2 / qw["area"]) < 1e-9)
check("a fin: the span is its height (the modelled one) and the area the single surface",
      not qf["symmetric"] and abs(qf["span"] - qf["semi_span"]) < 1e-9 and abs(qf["area"] - qh["area"]) < 1e-6, qf)
check("an explicit symmetric overrides the property", A.wing_quantities(fin.Name, symmetric=True, document="quant")["quantities"]["span"] > qf["span"] * 1.99)
done = A.set_wing_symmetry(wing.Name, False, show_mirror=True, document="quant")
check("set_wing_symmetry (one undo step): the quantities of the wing are now the half's",
      done["ok"] and abs(A.wing_quantities(wing.Name, document="quant")["quantities"]["area"] - qh["area"]) < 1e-6 and doc.UndoNames[0] == "Wing symmetry", (done, doc.UndoNames))
check("list_panels names the symmetry", A.list_panels(wing.Name, document="quant")["symmetric"] is False)
for label, answer in (("an unknown wing", A.set_wing_symmetry("nope", True, document="quant")), ("a document that is not open", A.set_wing_symmetry("Wing", True, document="nope"))):
    check("%s: refused with a message" % label, answer["ok"] is False and answer["error"], answer)
FreeCAD.closeDocument(doc.Name)

# ---- a whole elliptic wing: area pi c0 s / 2
doc = FreeCAD.newDocument("ellipse")
made = A.create_wing({"rows": [{"span": 600, "root_chord": 250, "tip_chord": 250, "ribs": 19}], "profile": "NACA 2412", "planform": "elliptic"}, document="ellipse")
qe = A.wing_quantities(made["wing"], document="ellipse")["quantities"]
exact_whole, exact_half = math.pi * 250 * 600 / 2, math.pi * 250 * 600 / 4
check("an elliptic wing, whole: area within 0.5 percent of pi c0 s / 2 (%.3f %%), span 2 s" % (100 * (qe["area"] / exact_whole - 1)),
      abs(qe["area"] / exact_whole - 1) < 5e-3 and abs(qe["span"] - 1200) < 1e-6, qe)
check("and its aspect ratio is 8 s / (pi c0)", abs(qe["aspect_ratio"] / (8 * 600 / (math.pi * 250)) - 1) < 5e-3, qe["aspect_ratio"])
check("the half is half of it", abs(A.wing_quantities(made["wing"], symmetric=False, document="ellipse")["quantities"]["area"] / exact_half - 1) < 5e-3)
FreeCAD.closeDocument(doc.Name)

# ------------------------------------------------------------------------------------------ old documents and the examples
doc = FreeCAD.newDocument("old")
wing = solid_wing(doc)
ref = snapshot(doc)
wing.removeProperty("Symmetric")
wing.removeProperty("ShowMirror")  # a document saved before 8.0.2
path = os.path.join(tempfile.mkdtemp(), "old.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
old = FreeCAD.openDocument(path)
old.recompute()
w = next(o for o in old.Objects if WF.isWing(o))
check("an old document gets Symmetric (true) and ShowMirror (false) and keeps every shape", w.Symmetric is True and w.ShowMirror is False and snapshot(old) == ref and w.Shape.isNull())
FreeCAD.closeDocument(old.Name)

real = WO.Wing.__dict__["_addSymmetry"]


def open_all(patched):
    WO.Wing._addSymmetry = staticmethod(lambda obj, symmetric=True, show_mirror=False: None) if patched else real
    out = {}
    for name in sorted(os.listdir(os.path.join(ROOT, "examples"))):
        if name.endswith(".FCStd"):
            d = FreeCAD.openDocument(os.path.join(ROOT, "examples", name))
            d.recompute()
            out[name] = (snapshot(d), invalid(d), len(d.Objects), sorted((str(o.Symmetric), str(o.ShowMirror)) for o in d.Objects if WF.isWing(o) and "Symmetric" in o.PropertiesList))
            FreeCAD.closeDocument(d.Name)
    return out


try:
    without = open_all(True)
    with_props = open_all(False)
finally:
    WO.Wing._addSymmetry = real
check("%d example documents: identical shapes, invalid lists and object counts with and without the properties" % len(with_props),
      all(without[k][:3] == with_props[k][:3] for k in with_props), [k for k in with_props if without[k][:3] != with_props[k][:3]])
NEW = "Tail-example.FCStd"  # built after 8.0.2: it stores its symmetry (a fin is one surface), it is not an older document
old_docs = {k: v for k, v in with_props.items() if k not in (NEW, "LightenedWing.FCStd")}  # built after this step: not older documents either
check("every wing of the older examples is symmetric with no mirror shown; the older code path had none",
      all(set(v[3]) <= {("True", "False")} for v in old_docs.values()) and sum(len(v[3]) for v in old_docs.values()) >= 7 and all(without[k][3] == [] for k in old_docs),
      {k: (v[3], without[k][3]) for k, v in old_docs.items()})
check("the tail example keeps the symmetry it was saved with: the fin alone is not symmetric",
      with_props[NEW][3] == [("False", "False"), ("True", "False"), ("True", "False")] and without[NEW][3] == with_props[NEW][3], with_props[NEW][3])

# ---- the mirror on a real example (older wings): no error, a shape, the half unchanged
ex = FreeCAD.openDocument(os.path.join(ROOT, "examples", "HawkerTempest.FCStd"))
ex.recompute()
before = snapshot(ex)
hw = ex.getObject("Wing")
hw.ShowMirror = True
ex.recompute()
root_y = min(r.Placement.Base.y for p in hw.WingPanels for r in p.Ribs)
after = snapshot(ex)
after.pop("Wing", None)
check("HawkerTempest wing 1 with ShowMirror: a mirrored shape on the root plane, nothing invalid, every other shape unchanged",
      not hw.Shape.isNull() and not invalid(ex) and after == before and hw.Shape.BoundBox.YMax <= root_y + 1e-3, (hw.Shape.isNull(), invalid(ex), root_y))
FreeCAD.closeDocument(ex.Name)

# ---- a shape stored by an older release is never cleared; a mirror we set is
doc = FreeCAD.newDocument("owned")
wing = solid_wing(doc)
wing.Shape = Part.makeBox(10, 10, 10)  # what an older release stored in the Wing (read by other objects, e.g. a Part::Mirroring)
wing.touch()
doc.recompute()
check("a shape stored in the wing is left alone while ShowMirror is off", abs(wing.Shape.Volume - 1000) < 1e-6, wing.Shape.Volume)
wing.ShowMirror = True
doc.recompute()
check("ShowMirror on replaces it by the mirror", abs(solids_volume(wing.Shape) - half_volume(wing)) < 1e-6 * half_volume(wing))
wing.ShowMirror = False
doc.recompute()
check("ShowMirror off clears the mirror it had set", wing.Shape.isNull())
wing.ShowMirror = True
doc.recompute()
path = os.path.join(tempfile.mkdtemp(), "owned.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(path)
wing = next(o for o in doc.Objects if WF.isWing(o))
wing.ShowMirror = False  # switched off right after the load, before any recompute
doc.recompute()
check("a mirror saved with the document is cleared too when it is switched off after the reload", wing.Shape.isNull())
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
