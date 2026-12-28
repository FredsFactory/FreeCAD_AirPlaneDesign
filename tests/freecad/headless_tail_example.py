"""Run with ``freecadcmd`` (separate process). Roadmap step 8.0.4: stabiliser and fin examples, built without an interface.

A main wing, a fin and a stabiliser, the last two each in a frame of their own: a T-tail and a conventional tail. Every
number is compared with the analytic value of ``tailExample.TAIL``:

* the position of the leading edge and the chord of every rib, in the model (frame x local);
* the role, the symmetry and the frame of each surface; nothing left outside a frame;
* the planform quantities (fin: single surface, its span is its height; stabiliser and main wing: the total span);
* the computed mirror of the stabiliser (and none for the fin);
* the example file ``examples/Tail-example.FCStd`` gives the same results as a fresh build, after a save / reload too.

Prints ``ALL OK``."""
import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneWing.wingFrame as WF
from airplanedesign import automation as A
from airplanedesign.modules.airPlanePlane import tailExample as T

failures = []

# these checks are about the geometry of FLAT ribs: the default thickness of 3 mm of a new panel (0.8.4b) is not what they measure
import airplanedesign.modules.airPlaneWing.wizardBuild as _WB_flat
import airplanedesign.modules.airPlaneWing.wpanelObject as _PO_flat

_WB_flat.DEFAULT_RIB_THICKNESS = _PO_flat.DEFAULT_RIB_THICKNESS = 0.0


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def invalid(doc):
    return sorted(o.Name for o in doc.Objects if "Invalid" in o.State)


def ribs_of(doc, wing):
    """The ribs of a wing, root to tip: ``[(position in the model, chord), ...]``, read through the facade."""
    listing = A.list_panels(wing.Name, document=doc.Name)
    ribs = {r["name"]: r for p in listing["panels"] for r in p["ribs"]}
    return [(tuple(r["global_position"]), r["chord"]) for r in sorted(ribs.values(), key=lambda r: r["position"][1])]


def same(got, want, tol=1e-2):
    return len(got) == len(want) and all(all(abs(p - q) <= tol for p, q in zip(g[0], w[0])) and abs(g[1] - w[1]) <= tol for g, w in zip(got, want))


def surfaces(doc):
    byname = {o.Label: o for o in doc.Objects if WF.isWing(o)}
    return byname["Main wing"], byname["Fin"], byname["Stabiliser"]


def verify(label, doc, t_tail):
    main, fin, stab = surfaces(doc)
    for key, wing in (("main", main), ("fin", fin), ("stabiliser", stab)):
        got, want = ribs_of(doc, wing), T.expectedRibs(key, t_tail)
        check("%s: every rib of the %s is where the geometry says (leading edge in the model and chord, %d ribs)" % (label, key, len(want)), same(got, want), (got[-1:], want[-1:]))
    check("%s: nothing invalid" % label, not invalid(doc), invalid(doc))
    check("%s: roles and symmetry: wing, fin (one surface), stabiliser" % label,
          (str(main.Role), str(fin.Role), str(stab.Role)) == ("wing", "fin", "stabiliser") and (main.Symmetric, fin.Symmetric, stab.Symmetric) == (True, False, True),
          [(str(w.Role), w.Symmetric) for w in (main, fin, stab)])
    pf, ps = WF.frameOf(fin), WF.frameOf(stab)
    check("%s: the fin and the stabiliser each have a frame, the main wing none, and nothing of a surface is left outside its frame" % label,
          WF.frameOf(main) is None and pf is not None and ps is not None and pf is not ps
          and all(WF.frameOf(o) is pf for o in WF.membersOf(fin).values()) and all(WF.frameOf(o) is ps for o in WF.membersOf(stab).values()),
          (WF.frameOf(main), pf, ps))
    check("%s: the frame of the fin is turned 90 degrees about X (its span points up) at x = %g" % (label, T.TAIL["fin"]["x"]),
          pf.Placement.Base.isEqual(FreeCAD.Vector(T.TAIL["fin"]["x"], 0, 0), 1e-9) and abs(pf.Placement.Rotation.Angle - math.pi / 2) < 1e-9
          and pf.Placement.Rotation.Axis.isEqual(FreeCAD.Vector(1, 0, 0), 1e-9), pf.Placement)
    check("%s: the frame of the stabiliser is a translation to %s" % (label, tuple(T.stabiliserOrigin(t_tail))),
          ps.Placement.Base.isEqual(T.stabiliserOrigin(t_tail), 1e-9) and ps.Placement.Rotation.isIdentity(), ps.Placement)
    plane = next(o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "Plane")
    check("%s: the plane holds the three surfaces" % label, [w.Label for w in plane.Wings] == ["Main wing", "Fin", "Stabiliser"], [w.Label for w in plane.Wings])

    fin_row, stab_row, main_row = (T.TAIL[k]["rows"][0] for k in ("fin", "stabiliser", "main"))
    qf = A.wing_quantities(fin.Name, document=doc.Name)["quantities"]
    qs = A.wing_quantities(stab.Name, document=doc.Name)["quantities"]
    qm = A.wing_quantities(main.Name, document=doc.Name)["quantities"]
    fin_area = fin_row["span"] * (fin_row["root_chord"] + fin_row["tip_chord"]) / 2
    stab_area = 2 * stab_row["span"] * (stab_row["root_chord"] + stab_row["tip_chord"]) / 2
    main_area = 2 * main_row["span"] * (main_row["root_chord"] + main_row["tip_chord"]) / 2
    check("%s: the fin is one surface: its span is its height (%g), its area %g" % (label, fin_row["span"], fin_area),
          abs(qf["span"] - fin_row["span"]) < 1e-6 and abs(qf["area"] - fin_area) < 1e-3 and not qf["symmetric"], qf)
    check("%s: the stabiliser has the total span %g, the area %g and the aspect ratio b^2 / S" % (label, 2 * stab_row["span"], stab_area),
          abs(qs["span"] - 2 * stab_row["span"]) < 1e-6 and abs(qs["area"] - stab_area) < 1e-3 and abs(qs["aspect_ratio"] - (2 * stab_row["span"]) ** 2 / stab_area) < 1e-9, qs)
    check("%s: the main wing: total span %g, area %g" % (label, 2 * main_row["span"], main_area), abs(qm["span"] - 2 * main_row["span"]) < 1e-6 and abs(qm["area"] - main_area) < 1e-3, qm)
    check("%s: the taper of each surface is its tip chord over its root chord (the quantities are of the surface, not of the frame)" % label,
          abs(qf["taper"] - fin_row["tip_chord"] / fin_row["root_chord"]) < 1e-9 and abs(qs["taper"] - stab_row["tip_chord"] / stab_row["root_chord"]) < 1e-9)


# ------------------------------------------------------------------------------------------ built, both tails
for t_tail, label in ((True, "T-tail"), (False, "conventional tail")):
    doc = FreeCAD.newDocument("tail_%d" % t_tail)
    doc.UndoMode = 1
    plane, main, fin, stab = T.buildTail(doc, t_tail)
    verify(label, doc, t_tail)
    if t_tail:
        fin_tip = max(r[0][2] for r in ribs_of(doc, fin))
        stab_root = ribs_of(doc, stab)[0][0][2]
        check("T-tail: the stabiliser stands exactly on the tip of the fin (z %g = %g)" % (stab_root, fin_tip), abs(stab_root - fin_tip) < 1e-6, (stab_root, fin_tip))
        for wing in (stab, fin):
            for p in wing.WingPanels:
                p.Solid = True
        doc.recompute()
        A.set_wing_symmetry(stab.Name, True, show_mirror=True, document=doc.Name)
        A.set_wing_symmetry(fin.Name, False, show_mirror=True, document=doc.Name)
        b = stab.Shape.BoundBox
        gp = stab.getGlobalPlacement()
        check("the mirror of the stabiliser is the other half: local Y from minus the semi-span to the root, global z at the fin tip",
              not stab.Shape.isNull() and abs(b.YMax) < 1e-6 and abs(b.YMin + T.TAIL["stabiliser"]["rows"][0]["span"]) < 1e-3 and abs(gp.Base.z - fin_tip) < 1e-9, (b, gp.Base))
        check("the fin has no mirror, even with ShowMirror on", fin.Shape.isNull())
        check("nothing invalid with the mirror", not invalid(doc), invalid(doc))
    FreeCAD.closeDocument(doc.Name)

# ------------------------------------------------------------------------------------------ the example file
path = os.path.join(ROOT, "examples", "Tail-example.FCStd")
ex = FreeCAD.openDocument(path)
ex.recompute()
verify("Tail-example.FCStd", ex, True)
copy = os.path.join(tempfile.mkdtemp(), "again.FCStd")
ex.saveAs(copy)
FreeCAD.closeDocument(ex.Name)
again = FreeCAD.openDocument(copy)
again.recompute()
verify("Tail-example.FCStd saved and reloaded", again, True)
FreeCAD.closeDocument(again.Name)


def shapes(doc):
    out = {}
    for o in doc.Objects:
        if o.isDerivedFrom("Part::Feature") and not o.Shape.isNull():
            bb = o.Shape.BoundBox
            out[o.Label] = [round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)] + [round(o.Shape.Volume, 3) if o.Shape.Solids else None]
    return out


fresh = FreeCAD.newDocument("fresh")
T.buildTail(fresh, True)
opened = FreeCAD.openDocument(path)
opened.recompute()
a, b = shapes(fresh), shapes(opened)
diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
check("the committed example has the same shapes as a fresh build (%d objects)" % len(a), not diff and len(a) > 20, diff[:6])
FreeCAD.closeDocument(fresh.Name)
FreeCAD.closeDocument(opened.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
