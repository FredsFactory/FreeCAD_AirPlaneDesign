"""Run with ``freecadcmd`` (separate process). The structure engine: elements cut the
ribs (``WingRib.Cutouts``), phase 13.2 onwards. Prints ``ALL OK``."""
import math
import os
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from airplanedesign.paths import PROFILE_DIR
import airplanedesign.modules.airPlaneRib.ribObject as RO
import airplanedesign.modules.airPlaneStructure.cutout as CU
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
import airplanedesign.modules.airPlaneWing.wpanelObject as PO
import airplanedesign.modules.airPlaneWing.wingCommand as WC

PO.ViewProviderWingRib = lambda vobj: None
WC.ViewProviderWingRib = lambda vobj: None
V = FreeCAD.Vector
failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def new_doc(label):
    return FreeCAD.newDocument("%s%d" % (label, len(FreeCAD.listDocuments())))


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def make_rib(doc, name="rib", chord=100.0, y=50.0, angle=0.0, thickness=0.0):
    rib = doc.addObject("Part::FeaturePython", name)
    RO.WingRib(rib, os.path.join(PROFILE_DIR, "naca", "naca2412.dat"), False, 0, chord, 0, y, 0, 1, 0, 0, angle, thickness, True, False, False)
    return rib


try:
    # ------------------------------------------------------------ one loose rib
    doc = new_doc("cut")
    rib = make_rib(doc)
    doc.recompute()
    area0 = rib.Shape.Area
    cut = CU.makeCutout(doc, [rib], chord_position=40.0, width=10.0, height=6.0)
    doc.recompute()
    check("a cut-out removes its rectangle from the rib (area - 10 x 6)", abs((area0 - rib.Shape.Area) - 60.0) < 1e-6, (area0, rib.Shape.Area))
    check("the rib stays one valid face, nothing touched", rib.Shape.isValid() and len(rib.Shape.Faces) == 1 and invalid(doc) == [], invalid(doc))
    cut.Width = 20.0; doc.recompute()
    check("editing the element re-cuts the rib (20 x 6)", abs((area0 - rib.Shape.Area) - 120.0) < 1e-6, rib.Shape.Area)
    cut.ChordPosition = 400.0; doc.recompute()  # far outside the profile
    check("a cut-out outside the profile changes nothing", abs(rib.Shape.Area - area0) < 1e-6)
    cut.ChordPosition = 40.0; doc.recompute()
    rib.Cutouts = []; doc.recompute()
    check("emptying Cutouts gives the whole profile back", abs(rib.Shape.Area - area0) < 1e-6)
    rib.Cutouts = [cut]; doc.recompute()
    # a plate with a thickness is a slotted plate (polygon outline: the volume of a spline solid is only approximate)
    rib.useSpline = False; rib.Thickness = 2.0; rib.Cutouts = []; doc.recompute()
    v_plain = rib.Shape.Volume
    rib.Cutouts = [cut]; doc.recompute()
    plate = rib.Shape
    check("a rib with a thickness is a slotted plate (volume loses cut area x thickness)", abs((v_plain - plate.Volume) - 240.0) < 1.0 and plate.isValid() and len(plate.Solids) == 1, (v_plain, plate.Volume))
    rib.Thickness = 0.0; rib.useSpline = True; doc.recompute()
    # a broken element is ignored, with a warning
    class Broken: pass
    bad = doc.addObject("Part::FeaturePython", "broken"); bad.Proxy = Broken()
    rib.Cutouts = [bad, cut]; doc.recompute()
    check("an element without a section is ignored, the others still cut", abs((area0 - rib.Shape.Area) - 120.0) < 1e-6 and invalid(doc) == [])
    rib.Cutouts = [cut]; doc.recompute()
    FreeCAD.closeDocument(doc.Name)

    # ------------------------------------------------------------ a wing: ribs reused / rebuilt, save / reload
    doc = new_doc("wingcut")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1}], profile="NACA 2412")
    doc.recompute()
    panels = list(wing.WingPanels)
    ribs = [r for p in panels for r in p.Ribs]
    ribs = list(dict.fromkeys(ribs))                                   # the shared junction rib once
    before = {r.Name: r.Shape.Area for r in ribs}
    cut = CU.makeCutout(doc, ribs, chord_position=45.0, width=8.0, height=5.0)
    doc.recompute()
    removed = {r.Name: before[r.Name] - r.Shape.Area for r in ribs}
    check("a cut-out on every rib of a wing: each loses 8 x 5 whatever its chord", all(abs(v - 40.0) < 1e-5 for v in removed.values()), removed)
    check("the panels loft from the cut ribs, nothing invalid or touched", invalid(doc) == [] and not [o.Name for o in doc.Objects if "Touched" in o.State], invalid(doc))
    kept = [r.Name for r in panels[0].Ribs]
    panels[0].IntermediateRibs = 3; doc.recompute()
    still = [r for r in panels[0].Ribs if r.Name in kept and cut in r.Cutouts]
    check("rebuilding a panel (more intermediate ribs) keeps the cut-outs of the ribs it reuses", len(still) == len([r for r in panels[0].Ribs if r.Name in kept]) and len(still) >= 2, (kept, [r.Name for r in still]))
    # a wing with a dihedral: the ribs are tilted, the section follows each rib plane
    dd = new_doc("dihedral")
    dw = WB.buildWing(dd, [{"span": 400, "root_chord": 250, "tip_chord": 200, "dihedral": 100, "ribs": 1}], profile="NACA 2412")
    dd.recompute()
    dribs = list(dw.WingPanels[0].Ribs)
    d_before = {r.Name: r.Shape.Area for r in dribs}
    CU.makeCutout(dd, dribs, chord_position=45.0, width=8.0, height=5.0); dd.recompute()
    d_removed = {r.Name: round(d_before[r.Name] - r.Shape.Area, 4) for r in dribs}
    tilted = round(dribs[1].Placement.Rotation.Angle * 57.29578, 1) > 10
    check("on the tilted ribs of a dihedral wing the section follows the rib plane (8 x 5 removed from each)", tilted and all(abs(v - 40.0) < 1e-3 for v in d_removed.values()) and invalid(dd) == [], (tilted, d_removed))
    FreeCAD.closeDocument(dd.Name)
    path = os.path.join(tempfile.mkdtemp(), "cut.FCStd")
    snapshot = sorted((r.Name, round(r.Shape.Area, 3)) for r in doc.Objects if hasattr(r, "Cutouts") and cut in r.Cutouts)
    doc.saveAs(path)
    FreeCAD.closeDocument(doc.Name)
    doc2 = FreeCAD.openDocument(path); doc2.recompute()
    snap2 = sorted((r.Name, round(r.Shape.Area, 3)) for r in doc2.Objects if hasattr(r, "Cutouts") and r.Cutouts)
    check("after save / reload the ribs are cut the same way and the element still works", snap2 == snapshot and snapshot != [] and invalid(doc2) == [], (snapshot, snap2))
    FreeCAD.closeDocument(doc2.Name)
except BaseException:
    traceback.print_exc()
    print("FAILED: exception", flush=True)
    sys.exit(1)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
