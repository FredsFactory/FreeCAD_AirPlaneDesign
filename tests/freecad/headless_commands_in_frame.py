"""Run with ``freecadcmd`` (separate process). Roadmap step 8.0.1c: every command respects the frame of a wing.

Method: the SAME operation is done on two twin documents, one with the wing in the global frame, the other with the wing
in a frame that was moved and rotated first. After it:

* everything that belongs to the wing is in the frame (nothing created by the command is left outside);
* the local shapes (bounding box and volume of every object) and the object names are those of the twin;
* the global placement of a rib is the frame times its local placement; nothing is invalid.

One section per command: append a panel, cut a panel in two, merge a panel, planform, ribs per section, tip twist and
incidence, rib editor applied to the whole wing, spar / comb / key, cavity, rebuild the sketches, convert an older wing,
the wizard with a frame; and two wings in one document that must not take each other's objects.

Prints ``ALL OK``."""
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from FreeCAD import Placement, Rotation, Vector

import airplanedesign.modules.airPlaneRib.ribProfile as RP
import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.panelSplit as PS
import airplanedesign.modules.airPlaneWing.planform as PF
import airplanedesign.modules.airPlaneWing.wingConvert as WC
import airplanedesign.modules.airPlaneWing.wingFrame as WF
import airplanedesign.modules.airPlaneWing.wingRepair as WR
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
import airplanedesign.modules.airPlaneWing.wpanelCommand as WPC
from airplanedesign.modules.airPlaneCavity import airPlaneCavityDoc

failures = []
FRAME = Placement(Vector(800, 150, 60), Rotation(Vector(0, 0, 1), 25)).multiply(Placement(Vector(0, 0, 0), Rotation(Vector(1, 0, 0), 90)))
ROWS = [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}, {"span": 300, "tip_chord": 150, "ribs": 2}]


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def kind(o):
    return type(getattr(o, "Proxy", None)).__name__


def invalid(doc):
    return sorted(o.Name for o in doc.Objects if "Invalid" in o.State)


def snapshot(doc):
    out = {}
    for o in doc.Objects:
        if o.isDerivedFrom("Part::Feature") and not o.Shape.isNull():
            b = o.Shape.BoundBox
            out[o.Name] = [round(v, 3) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)] + [round(o.Shape.Volume, 3) if o.Shape.Solids else None]
    return out


def differences(a, b, tolerance=1e-3):
    return sorted(k for k in set(a) | set(b)
                  if k not in a or k not in b or any(abs((x or 0) - (y or 0)) > tolerance * max(1.0, abs(x or 0)) for x, y in zip(a[k], b[k])))


def twin(name, make, operation):
    """Do ``operation(doc, wing)`` on a wing in the global frame and on a twin in a moved frame; compare."""
    docs = []
    for framed in (False, True):
        doc = FreeCAD.newDocument("t%d_%s" % (len(failures) + len(name), "f" if framed else "g"))
        doc.UndoMode = 0
        wing = make(doc)
        doc.recompute()
        part = None
        if framed:
            part = WF.wrapWing(wing)
            part.Placement = FRAME
            doc.recompute()
        error = None
        try:
            operation(doc, wing)
            doc.recompute()
        except Exception as exc:  # noqa: BLE001
            import traceback

            error = "%s: %s\n%s" % (type(exc).__name__, exc, traceback.format_exc()[-700:])
        docs.append((doc, wing, part, error))
    (gdoc, gwing, _none, gerror), (fdoc, fwing, part, ferror) = docs
    if gerror or ferror:
        check("%s: the operation runs in both documents" % name, False, (gerror, ferror))
    else:
        members = WF.membersOf(fwing)
        outside = sorted(o.Name for o in members.values() if WF.frameOf(o) is not part)
        check("%s: everything of the wing is in its frame (nothing left outside)" % name, not outside, outside)
        stray = sorted(o.Name for o in fdoc.Objects if not o.TypeId.startswith("App::") and o.Name not in members and WF.frameOf(o) is None)
        check("%s: and no object of the command is lost outside the frame" % name, not stray, stray)
        diff = differences(snapshot(gdoc), snapshot(fdoc))
        check("%s: the same local shapes and object names as the twin in the global frame" % name, not diff, diff[:6])
        ribs = [o for o in fdoc.Objects if kind(o) == "WingRib"]
        check("%s: global placement of the ribs = frame x local, nothing invalid" % name,
              bool(ribs) and all(r.getGlobalPlacement().isSame(FRAME.multiply(r.Placement), 1e-5) for r in ribs) and not invalid(fdoc) and not invalid(gdoc), (invalid(fdoc), invalid(gdoc)))
    for doc, *_rest in docs:
        FreeCAD.closeDocument(doc.Name)


def plain(doc):
    return WB.buildWing(doc, ROWS, profile="NACA 2412")


def with_cavity(doc):
    return WB.buildWing(doc, [dict(ROWS[0], cavity=2.0), ROWS[1]], profile="NACA 2412")


twin("append a panel", plain, lambda d, w: WPC.appendSegmentPanel(w))
twin("cut a panel in two", plain, lambda d, w: PS.splitPanel(w.WingPanels[0], 0.5))


def merge(d, w):
    panel = w.WingPanels[0]
    PS.mergePanelIntoNext(panel)
    d.removeObject(panel.Name)


twin("merge a panel", plain, merge)
twin("planform elliptic", plain, lambda d, w: PF.applyPlanform(w, "elliptic"))
twin("ribs per section", plain, lambda d, w: setattr(w.WingPanels[0], "IntermediateRibs", 6))


def twist(d, w):
    w.WingPanels[0].RootIncidence = 2.0
    w.WingPanels[1].TipTwist = 5.0


twin("incidence and twist", plain, twist)


def rib_editor(d, w):
    rib = w.WingPanels[0].Ribs[1]
    spec = RP.specOfRib(rib)
    spec.update(naca="4412", thickness=2.0)
    RP.apply(rib, spec, "wing", chord=False)


twin("rib editor on the whole wing", plain, rib_editor)


def structure(d, w):
    ST.addStructureProperty(w)
    ST.addSpar(w, "strip", width=6.0, height=4.0, orientation="chord")
    ST.addComb(w, chord=60.0, lower=("meanline", -3.0), upper=("meanline", 3.0), slot_depth=3.0, side="bottom", orientation="chord")


twin("spar and comb", plain, structure)


def key(d, w):
    ST.addStructureProperty(w)
    ST.addKey(w)


twin("wing key", plain, key)


def cavity(d, w):
    w.WingPanels[1].Solid = True
    d.recompute()
    airPlaneCavityDoc.addCavityToPanel(d, w.WingPanels[1], 2.0)


twin("cavity added later", plain, cavity)
twin("cavity of the wizard, then more ribs", with_cavity, lambda d, w: setattr(w.WingPanels[1], "IntermediateRibs", 4))


def rebuild(d, w):
    d.removeObject(w.LeadingEdgeSketch.Name)
    WR.rebuildWingSketches(w)


twin("rebuild a deleted sketch", plain, rebuild)

# ---- convert an older wing: HawkerTempest keeps one sketch per panel
folder = tempfile.mkdtemp()
results = []
for framed in (False, True):
    path = os.path.join(folder, "H_%s.FCStd" % framed)
    shutil.copy(os.path.join(ROOT, "examples", "HawkerTempest.FCStd"), path)
    d = FreeCAD.openDocument(path)
    d.recompute()
    w = d.getObject("Wing")
    part = None
    if framed:
        part = WF.wrapWing(w)
        part.Placement = FRAME
        d.recompute()
    try:
        WC.convertWingToSketches(w)
        error = None
    except Exception as exc:  # noqa: BLE001
        import traceback

        error = "%s: %s\n%s" % (type(exc).__name__, exc, traceback.format_exc()[-500:])
    d.recompute()
    results.append((d, w, part, error))
(gd, gw, _p, gerr), (fd, fw, fpart, ferr) = results
if gerr or ferr:
    check("convert an older wing: runs in the global frame and in a frame", False, (gerr, ferr))
else:
    members = WF.membersOf(fw)
    outside = sorted(o.Name for o in members.values() if WF.frameOf(o) is not fpart)
    check("convert an older wing: the three new sketches are in the frame, nothing left outside",
          not outside and all(WF.frameOf(getattr(fw, p)) is fpart for p in ("PathSketch", "LeadingEdgeSketch", "TrailingEdgeSketch")), outside)
    diff = differences(snapshot(gd), snapshot(fd))
    check("convert an older wing: same local shapes as the twin in the global frame, nothing invalid", not diff and not invalid(fd), (diff[:6], invalid(fd)))
for d, *_r in results:
    FreeCAD.closeDocument(d.Name)

# ---- the wizard builds a wing in its own frame; two wings in one document do not take each other's objects
doc = FreeCAD.newDocument("wizard")
w1 = WB.buildWing(doc, [dict(ROWS[0], cavity=2.0), ROWS[1]], profile="NACA 2412", name="First", frame=True)
w2 = WB.buildWing(doc, ROWS, profile="NACA 2412", name="Second")
doc.recompute()
p1 = WF.frameOf(w1)
cavity_outputs = [o for o in WF.membersOf(w1).values() if WF.CAVITY_LABEL.match(o.Label or "")]
check("wizard with frame=True: the wing is built in a frame, the cavity outputs included",
      p1 is not None and all(WF.frameOf(o) is p1 for o in WF.membersOf(w1).values()) and len(cavity_outputs) == 3, (p1, len(cavity_outputs)))
check("a second wing, built after, stays in the global frame and takes nothing of the first", WF.frameOf(w2) is None and not (set(WF.membersOf(w2)) & set(WF.membersOf(w1))))
WPC.appendSegmentPanel(w2)
doc.recompute()
check("a command on the unframed wing does not move its objects into the frame of the other", all(WF.frameOf(o) is None for o in WF.membersOf(w2).values()) and not invalid(doc))
p2 = WF.wrapWing(w2)
WPC.appendSegmentPanel(w1)
PF.applyPlanform(w2, "elliptic")
doc.recompute()
check("each wing has its own frame and each command goes to the right one",
      p1 is not p2 and all(WF.frameOf(o) is p1 for o in WF.membersOf(w1).values()) and all(WF.frameOf(o) is p2 for o in WF.membersOf(w2).values()) and not invalid(doc))
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
