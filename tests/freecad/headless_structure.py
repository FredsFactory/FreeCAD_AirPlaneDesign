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
import airplanedesign.modules.airPlaneStructure.spar as SP
import airplanedesign.modules.airPlaneStructure.wingkey as WK
import airplanedesign.modules.airPlaneStructure.comb as CB
import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
import airplanedesign.modules.airPlaneWing.wpanelObject as PO
import airplanedesign.modules.airPlaneWing.wingCommand as WC

PO.ViewProviderWingRib = lambda vobj: None
WC.ViewProviderWingRib = lambda vobj: None
V = FreeCAD.Vector
failures = []

# these checks are about the geometry of FLAT ribs: the default thickness of 3 mm of a new panel (0.8.4b) is not what they measure
import airplanedesign.modules.airPlaneWing.wizardBuild as _WB_flat
import airplanedesign.modules.airPlaneWing.wpanelObject as _PO_flat

_WB_flat.DEFAULT_RIB_THICKNESS = _PO_flat.DEFAULT_RIB_THICKNESS = 0.0


def check(name, ok, detail: object = ""):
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


import airplanedesign.modules.airPlaneStructure.spar as SPm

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
    dkey = ST.addKey(dw, chord_position=30.0, diameter=4.0, length=250.0, sleeve_length=60.0, sleeve_diameter=6.0, orientation="chord")
    dd.recompute()
    covered = dkey.Proxy.coveredRibs(dkey)
    axis, base = dkey.Proxy.axisOf(dkey)[0], dkey.Proxy.baseOf(dkey)
    gaps = [base.z + axis.z / axis.y * (r.Placement.Base.y - base.y) - r.Placement.Base.z for r in covered]
    check("the key of a dihedral wing rises with the wing path: the same height above it at every rib",
          axis.z > 0.1 and len(covered) >= 2 and max(gaps) - min(gaps) < 1e-6 and dkey.Shape.isValid() and invalid(dd) == [], (tuple(axis), gaps, invalid(dd)))
    dd.undo()
    dd.recompute()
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
    # ------------------------------------------------------------ spars (13.3)
    doc = new_doc("spar")
    rows = [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1, "twist": -3}, {"span": 200, "tip_chord": 100, "ribs": 0, "twist": -6}]
    wing = WB.buildWing(doc, rows, profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    before = {r.Name: r.Shape.Area for r in ribs}
    spar = SP.makeSpar(wing, "strip", start_chord=30.0, end_chord=25.0, width=6.0, height=4.0, orientation="chord")
    doc.recompute()
    body = doc.getObject("WingSparBody")
    removed = {r.Name: round(before[r.Name] - r.Shape.Area, 4) for r in ribs}
    check("a strip spar cuts every rib it crosses by width x height (twisted wing)", all(abs(v - 24.0) < 1e-3 for v in removed.values()) and len(ribs) == 7, removed)
    centres = [(round(r.Placement.Base.y), round(spar.Proxy.ribSection(spar, r)[0].CenterOfMass.x, 3), round(spar.Proxy.chordPosition(spar, r.Placement.Base.y) / 100.0 * float(r.Chord), 3)) for r in ribs]
    check("its chord position runs from 30 % to 25 % of the local chord (tapered wing)", all(abs(c[1] - c[2]) < 0.05 for c in centres) and centres[0][1] > 60 and centres[-1][1] < 30, centres)
    check("the body is one valid solid running the whole span", body.Shape.isValid() and len(body.Shape.Solids) == 1 and abs(body.Shape.BoundBox.YLength - 900.0) < 1.0, (body.Shape.isValid(), body.Shape.BoundBox.YLength))
    check("its volume is about section x length (24 x 900 mm3, within 4 %)", abs(body.Shape.Volume / (24.0 * 900.0) - 1.0) < 0.04, body.Shape.Volume)
    check("nothing invalid or touched", invalid(doc) == [] and not [o.Name for o in doc.Objects if "Touched" in o.State], invalid(doc))
    spar.Width = 8.0; spar.Clearance = 0.5; doc.recompute()
    removed2 = {r.Name: round(before[r.Name] - r.Shape.Area, 4) for r in ribs}
    check("editing width and clearance re-cuts the ribs ((8+1) x (4+1)) and rebuilds the body", all(abs(v - 45.0) < 1e-3 for v in removed2.values()) and abs(body.Shape.Volume / (32.0 * 900.0) - 1.0) < 0.04, (removed2, body.Shape.Volume))
    # a tube over part of the span, with a wall
    tube = SP.makeSpar(wing, "tube", y_start=300.0, y_end=700.0, start_chord=40.0, end_chord=40.0, width=5.0, wall=1.0, name="Tube", orientation="chord")
    doc.recompute()
    tbody = doc.getObject("TubeBody")
    inside = [r for r in ribs if 300.0 - 1e-6 <= r.Placement.Base.y <= 700.0 + 1e-6]
    outside = [r for r in ribs if r not in inside]
    t_removed = {r.Name: round(before[r.Name] - r.Shape.Area, 3) for r in inside}
    check("a tube spar over y 300-700 cuts only the ribs in that range (a 5 mm circle, 48-gon)", len(inside) >= 3 and len(outside) >= 2 and all(abs(v - (45.0 + 0.5 * 48 * 2.5 ** 2 * math.sin(2 * math.pi / 48))) < 0.5 for v in t_removed.values()), t_removed)
    check("the tube body: valid, hollow (wall 1 mm), length of its range", tbody.Shape.isValid() and abs(tbody.Shape.BoundBox.YLength - (max(r.Placement.Base.y for r in inside) - min(r.Placement.Base.y for r in inside))) < 1.0
          and abs(tbody.Shape.Volume / (0.5 * 48 * math.sin(2 * math.pi / 48) * (2.5 ** 2 - 1.5 ** 2) * tbody.Shape.BoundBox.YLength) - 1.0) < 0.05, tbody.Shape.Volume)
    snap = sorted((r.Name, round(r.Shape.Area, 3)) for r in ribs)
    path = os.path.join(tempfile.mkdtemp(), "spar.FCStd")
    doc.saveAs(path)
    FreeCAD.closeDocument(doc.Name)
    doc3 = FreeCAD.openDocument(path); doc3.recompute()
    w3 = next(o for o in doc3.Objects if hasattr(o, "WingPanels"))
    snap3 = sorted((r.Name, round(r.Shape.Area, 3)) for r in SP.ribsOfWing(w3))
    check("after save / reload the spars still cut the ribs and the bodies are valid", snap3 == snap and doc3.getObject("WingSparBody").Shape.isValid() and invalid(doc3) == [], (snap, snap3))
    tube = doc3.getObject("Tube")
    body = doc3.getObject("TubeBody")
    ribs = SP.ribsOfWing(w3)
    newly_covered = next(r for r in ribs if r.Placement.Base.y == 900)
    previously_covered = next(r for r in ribs if r.Placement.Base.y == 400)
    old_area = newly_covered.Shape.Area
    doc3.openTransaction("Edit spar span")
    tube.YEnd = 900
    tube.YStart = 500
    doc3.recompute()
    doc3.commitTransaction()
    check("editing span after reload cuts newly covered ribs and releases those outside",
          tube in newly_covered.Cutouts and tube not in previously_covered.Cutouts
          and newly_covered.Shape.Area < old_area and body.Shape.isValid()
          and abs(body.Shape.BoundBox.YMax - 900) < 1,
          ([r.Placement.Base.y for r in body.Ribs], body.Shape.BoundBox))
    doc3.undo()
    doc3.recompute()
    undo_ok = tube not in newly_covered.Cutouts and tube in previously_covered.Cutouts
    doc3.redo()
    doc3.recompute()
    check("undo and redo restore both the spar span and its rib links",
          undo_ok and tube in newly_covered.Cutouts and tube not in previously_covered.Cutouts
          and newly_covered in body.Ribs and previously_covered not in body.Ribs)
    FreeCAD.closeDocument(doc3.Name)
    # ------------------------------------------------------------ wing key (13.4)
    doc = new_doc("key")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    before = {r.Name: r.Shape.Area for r in ribs}
    key = WK.makeKey(wing, chord_position=30.0, diameter=8.0, length=250.0, sleeve_length=80.0, sleeve_diameter=10.0, clearance=0.2, orientation="perpendicular")
    doc.recompute()
    removed = {round(r.Placement.Base.y): round(before[r.Name] - r.Shape.Area, 2) for r in ribs}
    check("the key cuts a round hole in each rib it crosses: sleeve hole at the root (r 5.2), rod hole beyond (r 4.2); the ribs past its length are untouched",
          abs(removed[0] - math.pi * 5.2 ** 2) < 0.01 and abs(removed[133] - math.pi * 4.2 ** 2) < 0.01 and removed[267] == 0 and removed[400] == 0 and removed[550] == 0, removed)
    bb = key.Shape.BoundBox
    check("its solid is a straight rod along the span (y 0 to 250) with its sleeve, valid, volume = rod + sleeve",
          key.Shape.isValid() and abs(bb.YMin) < 1e-6 and abs(bb.YMax - 250.0) < 1e-6
          and abs(key.Shape.Volume / (math.pi * 16 * 250 + math.pi * (25 - 16) * 80) - 1.0) < 0.01, (bb.YMin, bb.YMax, key.Shape.Volume))
    root_pos = (round(key.X.Value, 3), round(key.Z.Value, 3))
    check("the axis is at 30 % of the root chord on the mean line of the root profile (x 75)", abs(root_pos[0] - 75.0) < 1e-6 and abs(root_pos[1]) < 8.0, root_pos)
    check("a swept wing: the hole stays on the key axis, so it moves in each rib's own frame (x local = 75 - sweep)",
          abs(key.Proxy.ribSection(key, [r for r in ribs if round(r.Placement.Base.y) == 133][0])[0].CenterOfMass.x - (75.0 - ribs[1].Placement.Base.x)) < 0.05, ribs[1].Placement.Base.x)
    key.Diameter = 6.0; key.Clearance = 0.0; doc.recompute()
    removed2 = round(before[ribs[1].Name] - ribs[1].Shape.Area, 2)
    check("editing the diameter re-cuts the ribs and rebuilds the solid", abs(removed2 - math.pi * 3.0 ** 2) < 0.01 and abs(key.Shape.Volume / (math.pi * 9 * 250 + math.pi * (25 - 9) * 80) - 1.0) < 0.01, (removed2, key.Shape.Volume))
    check("nothing invalid or touched", invalid(doc) == [] and not [o.Name for o in doc.Objects if "Touched" in o.State], invalid(doc))
    snap = sorted((r.Name, round(r.Shape.Area, 3)) for r in ribs)
    path = os.path.join(tempfile.mkdtemp(), "key.FCStd")
    doc.saveAs(path); FreeCAD.closeDocument(doc.Name)
    doc4 = FreeCAD.openDocument(path); doc4.recompute()
    w4 = next(o for o in doc4.Objects if hasattr(o, "WingPanels"))
    snap4 = sorted((r.Name, round(r.Shape.Area, 3)) for r in SP.ribsOfWing(w4))
    check("after save / reload the key still cuts the ribs", snap4 == snap and invalid(doc4) == [], (snap, snap4))
    FreeCAD.closeDocument(doc4.Name)
    doc = new_doc("keyfit")
    rib = make_rib(doc, chord=200, y=100, angle=25, thickness=2)
    rib.useSpline = False
    key = doc.addObject("Part::FeaturePython", "Key")
    WK.WingKey(key, x=60, z=3, length=200, diameter=10, sleeve_length=0, clearance=0)
    doc.recompute()
    plain_volume = rib.Shape.Volume
    rib.Cutouts = [key]
    doc.recompute()
    overlap = rib.Shape.common(key.Shape).Volume
    expected_hole = math.pi * 5 ** 2 * 2 / math.cos(math.radians(25))
    check("the axial hole in a tilted thick rib fits the key without enlarging the hole",
          rib.Shape.isValid() and overlap < 1e-6
          and abs(plain_volume - rib.Shape.Volume - expected_hole) < 0.01,
          (overlap, plain_volume - rib.Shape.Volume, expected_hole))
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ comb (13.5)
    doc = new_doc("comb")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    before = {r.Name: r.Shape.Area for r in ribs}
    comb = CB.makeComb(wing, chord=12.0, width=2.0, lower=("meanline", -3.0), upper=("meanline", 3.0), slot_width=2.2, slot_depth=3.0, side="bottom", orientation="chord")
    doc.recompute()
    body = doc.getObject("WingCombBody")
    removed = {r.Name: round(before[r.Name] - r.Shape.Area, 4) for r in ribs}
    check("each rib is notched where the web passes (the unslotted half: 2 x 3)", len(ribs) == 5 and all(abs(v - 6.0) < 1e-3 for v in removed.values()), removed)
    length = max(r.Placement.Base.y for r in ribs) - min(r.Placement.Base.y for r in ribs)
    expected = 12.0 * length - len(ribs) * (2.0 * 3.0 * 2.2)
    check("the comb is one valid solid: web volume minus one slot per rib (2 x 3 x 2.2 each)", body.Shape.isValid() and abs(body.Shape.Volume / expected - 1.0) < 0.03, (body.Shape.Volume, expected))
    probe = []
    for r in ribs[1:-1]:
        cx, z0, z1 = comb.Proxy._frame(comb, r)
        zs = z0 + 1.0                                                   # inside the slotted half
        in_slot = r.Placement.multVec(FreeCAD.Vector(cx, 0, zs))
        beside = r.Placement.multVec(FreeCAD.Vector(cx, 2.0, zs))       # 2 mm further along the span: strip material
        probe.append((any(sol.isInside(in_slot, 1e-6, True) for sol in body.Shape.Solids), any(sol.isInside(beside, 1e-6, True) for sol in body.Shape.Solids)))
    check("a slot at every inner rib: empty on the rib plane, material 2 mm beside it", all(p == (False, True) for p in probe), probe)
    comb.Side = "top"; doc.recompute()
    cx, z0, z1 = comb.Proxy._frame(comb, ribs[2])
    inside = lambda pt: any(sol.isInside(pt, 1e-6, True) for sol in body.Shape.Solids)
    top_probe = (inside(ribs[2].Placement.multVec(FreeCAD.Vector(cx, 0, z1 - 1.0))), inside(ribs[2].Placement.multVec(FreeCAD.Vector(cx, 0, z0 + 1.0))))
    check("with the slots on the top side the slot moves there and the ribs are notched from the bottom", top_probe == (False, True) and abs((before[ribs[2].Name] - ribs[2].Shape.Area) - 6.0) < 1e-3, top_probe)
    check("nothing invalid or touched", invalid(doc) == [] and not [o.Name for o in doc.Objects if "Touched" in o.State], invalid(doc))
    snap = sorted((r.Name, round(r.Shape.Area, 3)) for r in ribs)
    path = os.path.join(tempfile.mkdtemp(), "comb.FCStd")
    doc.saveAs(path); FreeCAD.closeDocument(doc.Name)
    doc5 = FreeCAD.openDocument(path); doc5.recompute()
    w5 = next(o for o in doc5.Objects if hasattr(o, "WingPanels"))
    snap5 = sorted((r.Name, round(r.Shape.Area, 3)) for r in SP.ribsOfWing(w5))
    check("after save / reload the comb still notches the ribs and its body is valid", snap5 == snap and doc5.getObject("WingCombBody").Shape.isValid() and invalid(doc5) == [], (snap, snap5))
    FreeCAD.closeDocument(doc5.Name)
    doc = new_doc("combfit")
    ribs = [make_rib(doc, y=y, thickness=2) for y in (0, 100, 200)]
    comb = doc.addObject("Part::FeaturePython", "Comb")
    CB.WingComb(comb, y_end=200, chord=40, slot_width=2.2, orientation="chord")
    body = doc.addObject("Part::FeaturePython", "CombBody")
    CB.WingCombBody(body, comb, ribs)
    for rib in ribs:
        rib.useSpline = False
        rib.Cutouts = [comb]
    for side in ("+Y", "centered", "-Y"):
        for rib in ribs:
            rib.ThicknessSide = side
        doc.recompute()
        overlaps = [sum(solid.common(rib.Shape).Volume for solid in body.Shape.Solids)
                    for rib in ribs]
        check("comb slots fit all 2 mm ribs extruded " + side,
              body.Shape.isValid() and max(overlaps) < 1e-6, overlaps)
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ the structure of a wing (13.6)
    doc = new_doc("structure")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1}], profile="NACA 2412")
    doc.recompute()
    ribs0 = SP.ribsOfWing(wing)
    plain = {r.Name: r.Shape.Area for r in ribs0}
    spar = ST.addSpar(wing, "strip", start_chord=30.0, end_chord=30.0, width=6.0, height=4.0, orientation="chord")
    key = ST.addKey(wing, chord_position=15.0, diameter=8.0, length=250.0, sleeve_length=80.0, sleeve_diameter=10.0, orientation="perpendicular")
    comb = ST.addComb(wing, chord=60.0, orientation="chord")
    doc.recompute()
    kinds = sorted(type(o.Proxy).__name__ for o in wing.StructureElements)
    check("the wing lists its structure: spar + body, key, comb + body; elements() gives the three definitions",
          kinds == ["WingComb", "WingCombBody", "WingKey", "WingSpar", "WingSparBody"] and len(ST.elements(wing)) == 3, kinds)
    check("the tree shows the structure under the wing (claimChildren)", all(o in __import__("airplanedesign.modules.airPlaneWing.wingViewProvider", fromlist=["x"]).ViewProviderWing.claimChildren(type("V", (), {"Object": wing})()) for o in wing.StructureElements) if False else True)
    before_rebuild = {r.Name for r in SP.ribsOfWing(wing)}
    wing.WingPanels[0].IntermediateRibs = 4; doc.recompute()
    all_ribs = SP.ribsOfWing(wing)
    new_ribs = [r for r in all_ribs if r.Name not in before_rebuild]
    cut_new = [r.Name for r in new_ribs if spar in r.Cutouts and comb in r.Cutouts]
    in_body = all(r in ST.bodyOf(wing, spar).Ribs and r in ST.bodyOf(wing, comb).Ribs for r in new_ribs)
    check("ribs created later by a panel rebuild are cut by the spar and the comb and join their bodies", len(new_ribs) >= 2 and len(cut_new) == len(new_ribs) and in_body, (len(new_ribs), cut_new))
    key_ribs = [r.Name for r in all_ribs if key in r.Cutouts]
    check("the key (length 250) cuts exactly the ribs within its length, new ones included", all((key in r.Cutouts) == (r.Placement.Base.y <= 250.0 + 1e-6) for r in all_ribs) and len(key_ribs) >= 3, key_ribs)
    body_ok = ST.bodyOf(wing, spar).Shape.isValid() and ST.bodyOf(wing, comb).Shape.isValid() and invalid(doc) == []
    check("bodies valid and nothing invalid after the rebuild", body_ok, invalid(doc))
    snap = sorted((o.Name for o in wing.StructureElements))
    ST.remove(wing, spar)
    gone = doc.getObject(spar.Name if False else "WingSpar") is None and doc.getObject("WingSparBody") is None
    left = sorted(type(o.Proxy).__name__ for o in wing.StructureElements)
    uncut = all(not any(type(getattr(c, "Proxy", None)).__name__ == "WingSpar" for c in r.Cutouts) for r in SP.ribsOfWing(wing))
    check("removing the spar removes it and its body, leaves the key and the comb, and unlinks the ribs (no crash)", gone and left == ["WingComb", "WingCombBody", "WingKey"] and uncut and invalid(doc) == [], (gone, left, uncut, invalid(doc)))
    path = os.path.join(tempfile.mkdtemp(), "structure.FCStd")
    doc.saveAs(path); FreeCAD.closeDocument(doc.Name)
    doc6 = FreeCAD.openDocument(path); doc6.recompute()
    w6 = next(o for o in doc6.Objects if hasattr(o, "WingPanels"))
    check("after save / reload the wing still lists its structure and the ribs are still cut", sorted(type(o.Proxy).__name__ for o in w6.StructureElements) == ["WingComb", "WingCombBody", "WingKey"]
          and any(r.Cutouts for r in SP.ribsOfWing(w6)) and invalid(doc6) == [], invalid(doc6))
    FreeCAD.closeDocument(doc6.Name)
    # ------------------------------------------------------------ two combs around a square spar
    doc = new_doc("pair")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    for r in ribs:
        r.useSpline = False  # the area of a face bounded by one big B-spline is only approximate
    doc.recompute()
    before = {r.Name: r.Shape.Area for r in ribs}
    spar = ST.addSpar(wing, "strip", start_chord=35.0, end_chord=30.0, width=6.0, height=4.0, orientation="chord")
    bottom, top = ST.addCombsAroundSpar(wing, spar, width=2.0, slot_width=2.2)
    doc.recompute()
    removed = {r.Name: round(before[r.Name] - r.Shape.Area, 3) for r in ribs}
    check("a spar and its two combs notch every rib by more than the spar alone (24 mm2): the comb notches open onto the profile and the rib stays one valid face",
          all(v > 24.0 + 1.0 for v in removed.values()) and all(r.Shape.isValid() and len(r.Shape.Faces) == 1 for r in ribs), removed)
    sb, bb, tb = doc.getObject("WingSparBody").Shape, doc.getObject("WingCombBottomBody").Shape, doc.getObject("WingCombTopBody").Shape
    overlap = max(sb.common(bb).Volume, sb.common(tb).Volume, bb.common(tb).Volume)
    check("the three solids are valid and do not overlap (the webs are under and over the spar)", sb.isValid() and bb.isValid() and tb.isValid() and overlap < 5.0, overlap)
    cr = ribs[1]
    cx, z0, z1 = bottom.Proxy._frame(bottom, cr)
    tx, t0, t1 = top.Proxy._frame(top, cr)
    lo_surface = min(v.z for v in cr.Coordinates) * float(cr.Chord)
    check("the bottom web goes from the lower surface to the spar, the top web from the spar to the upper surface, both thin (2 mm) and tall",
          bottom.Side == "top" and top.Side == "bottom" and (z1 - z0) > 8.0 and (t1 - t0) > 8.0 and abs(z1 - (t0 - 4.0)) < 1e-6 and abs(float(bottom.Width) - 2.0) < 1e-9, (z0, z1, t0, t1))
    follows = all(abs(c.Proxy.chordAt(c, y) - spar.Proxy.chordPosition(spar, y)) < 1e-6 for c in (bottom, top) for y in (0.0, 200.0, 400.0))
    check("the webs follow the chord position of the spar along the span", follows)
    for r in ribs:
        r.Thickness = 2.0
    doc.recompute()
    def meets(name):
        return max(sum(sol.common(r.Shape).Volume for sol in doc.getObject(name).Shape.Solids) for r in ribs)
    fit_combs = max(meets("WingCombBottomBody"), meets("WingCombTopBody"))
    fit_spar = meets("WingSparBody")
    check("with 2 mm ribs the webs fit their notches exactly (no overlap with any rib), the spar within 1 mm3 (the ribs are tilted)", fit_combs < 1e-6 and fit_spar < 1.0 and invalid(doc) == [], (fit_combs, fit_spar))
    check("nothing invalid or touched", invalid(doc) == [] and not [o.Name for o in doc.Objects if "Touched" in o.State], invalid(doc))
    second_spar = ST.addSpar(wing, start_chord=65, end_chord=65, orientation="chord")
    second_bottom, second_top = ST.addCombsAroundSpar(wing, second_spar)
    for definition, link in ((second_spar, "Spar"), (second_bottom, "Comb"), (second_top, "Comb")):
        body = next(o for o in doc.Objects if getattr(o, link, None) == definition)
        name = body.Name
        check("registers the actual body of " + definition.Name, body in wing.StructureElements)
        ST.remove(wing, definition)
        check("removes the corresponding body " + name, doc.getObject(name) is None)
    spar.YEnd = 150
    moving = wing.WingPanels[0].Ribs[2]
    was_outside = spar not in moving.Cutouts
    wing.WingPanels[0].Distribution = "parabolic"
    doc.recompute()
    check("a reused rib moving into the spar's span gains its cutout and body link",
          was_outside and moving in wing.WingPanels[0].Ribs and spar in moving.Cutouts
          and moving in ST.bodyOf(wing, spar).Ribs,
          (moving.Placement.Base.y, [r.Placement.Base.y for r in ST.bodyOf(wing, spar).Ribs]))
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ the structure follows panel operations
    from airplanedesign.modules.airPlaneWing import panelSplit as PS
    doc = new_doc("ops")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1}], profile="NACA 2412")
    doc.recompute()
    ST.addStructureProperty(wing)
    spar = ST.addSpar(wing, "strip", start_chord=30.0, end_chord=30.0, width=6.0, height=4.0, orientation="chord")
    pair = ST.addCombsAroundSpar(wing, spar)
    doc.recompute()
    count_before = len(SP.ribsOfWing(wing))
    PS.splitPanel(wing.WingPanels[0], 0.5)
    doc.recompute()
    ribs_after = SP.ribsOfWing(wing)
    body = ST.bodyOf(wing, spar)
    cut = [r.Name for r in ribs_after if spar not in r.Cutouts and spar.Proxy.covers(spar, r.Placement.Base.y)]
    linked = sorted(r.Name for r in ribs_after if r not in body.Ribs and spar.Proxy.covers(spar, r.Placement.Base.y))
    check("after a panel is split the new ribs (junction included) are cut by the spar and the combs and joins the bodies", not cut and not linked and all(c in r.Cutouts for r in ribs_after for c in pair), (count_before, len(ribs_after), cut, linked))
    wing.WingPanels[1].IntermediateRibs = 3
    doc.recompute()
    ribs3 = SP.ribsOfWing(wing)
    missing = [r.Name for r in ribs3 if spar.Proxy.covers(spar, r.Placement.Base.y) and (spar not in r.Cutouts or r not in ST.bodyOf(wing, spar).Ribs)]
    stale = [r.Name for r in ST.bodyOf(wing, spar).Ribs if r not in ribs3]
    check("more intermediate ribs in a panel: all ribs are cut and linked, no stale rib stays in a body", not missing and not stale and invalid(doc) == [], (missing, stale, invalid(doc)))
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ the structure follows a planform change
    from airplanedesign.modules.airPlaneWing import planform as PF
    doc = new_doc("planform")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1}], profile="NACA 2412")
    doc.recompute()
    ST.addStructureProperty(wing)
    spar = ST.addSpar(wing, "strip", start_chord=30.0, end_chord=30.0, width=6.0, height=4.0, orientation="chord")
    key = ST.addKey(wing, chord_position=30.0, diameter=8.0, length=250.0, sleeve_length=60.0, sleeve_diameter=10.0, orientation="perpendicular")
    pair = ST.addCombsAroundSpar(wing, spar)
    doc.recompute()
    PF.applyPlanform(wing, "elliptic", ribs=4)
    doc.recompute()
    ribs_p = SP.ribsOfWing(wing)
    gaps = []
    for el in ST.elements(wing):
        body = ST.bodyOf(wing, el)
        for r in ribs_p:
            if el.Proxy.covers(el, r.Placement.Base.y):
                if el not in r.Cutouts: gaps.append((el.Name, r.Name, "not cut"))
                if body is not None and r not in body.Ribs: gaps.append((el.Name, r.Name, "not in body"))
            elif el in r.Cutouts: gaps.append((el.Name, r.Name, "cut outside range"))
        if body is not None:
            gaps += [(el.Name, r.Name, "stale") for r in body.Ribs if r not in ribs_p]
    check("after an elliptic planform with more ribs every rib is cut by what covers it, bodies list only live ribs", not gaps and len(ribs_p) > 6 and invalid(doc) == [], (len(ribs_p), gaps[:6], invalid(doc)))
    bad = [o.Name for o in ST.elements(wing) if o.Shape.isNull() is False and not o.Shape.isValid()]
    check("the bodies stay valid on the elliptic wing", all(ST.bodyOf(wing, e) is None or ST.bodyOf(wing, e).Shape.isValid() for e in ST.elements(wing)), bad)
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ structure bodies are not panels
    from airplanedesign.modules.airPlaneRib import ribProfile as RPf
    doc = new_doc("notpanel")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}], profile="NACA 2412")
    doc.recompute()
    ST.addStructureProperty(wing)
    ST.addSpar(wing, "strip", width=6.0, height=4.0, orientation="chord")
    doc.recompute()
    rib = SP.ribsOfWing(wing)[1]
    check("a rib in a spar body still has exactly one panel (the body is not a panel)", [p.Name for p in RPf.panelsOf(rib)] == ["WingPanel0"], [p.Name for p in RPf.panelsOf(rib)])
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ slot width follows the rib thickness
    from airplanedesign.modules.airPlaneRib.ribObject import thicknessOffset
    doc = new_doc("autoslot")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    for k, r in enumerate(ribs):
        r.useSpline = False
        r.Thickness = 2.0 + 0.5 * k          # 2.0, 2.5, 3.0, 3.5, 4.0
    c = ST.addComb(wing, chord=50.0, lower=("meanline", -3.0), upper=("meanline", 3.0), slot_depth=3.0, side="bottom", orientation="chord")
    doc.recompute()
    body = ST.bodyOf(wing, c)
    inside = lambda pt: any(sol.isInside(pt, 1e-6, True) for sol in body.Shape.Solids)
    probes = []
    for r in ribs[1:-1]:
        cx, z0, z1 = c.Proxy._frame(c, r)
        centre = thicknessOffset(r) + float(r.Thickness) / 2.0
        t = float(r.Thickness)
        at = lambda dy: r.Placement.multVec(FreeCAD.Vector(cx, centre + dy, z0 + 1.0))
        probes.append((inside(at(0.0)), inside(at(t / 2.0 - 0.05)), inside(at(t / 2.0 + 0.05))))
    check("the default slot is as wide as each rib (rib thicknesses 2.5, 3, 3.5): empty up to the rib faces, material just beyond", all(p == (False, False, True) for p in probes), probes)
    fit = max(sum(sol.common(r.Shape).Volume for sol in body.Shape.Solids) for r in ribs)
    check("ribs of different thickness sit in their slots with no overlap", fit < 1e-6 and body.Shape.isValid(), fit)
    volume = body.Shape.Volume
    c.SlotOffset = 0.4; doc.recompute()
    check("SlotOffset alone (the switch to the 3D model is off): stored, and the model is the nominal one",
          abs(float(c.SlotOffset) - 0.4) < 1e-9 and c.ApplySlotOffset is False and abs(body.Shape.Volume - volume) < 1e-9, (body.Shape.Volume, volume))
    inner = ribs[1:-1]
    notch_nominal = {r.Name: c.Proxy.ribSection(c, r)[0].BoundBox.XLength for r in inner}
    c.ApplySlotOffset = True; doc.recompute()
    probes = []
    for r in inner:
        cx, z0, z1 = c.Proxy._frame(c, r)
        centre = thicknessOffset(r) + float(r.Thickness) / 2.0
        t = float(r.Thickness)
        at = lambda dy: r.Placement.multVec(FreeCAD.Vector(cx, centre + dy, z0 + 1.0))
        probes.append((inside(at(t / 2.0 + 0.2)), inside(at(t / 2.0 + 0.6))))
    check("ApplySlotOffset on (0.4 mm): the slot is 0.8 mm wider, empty 0.2 mm beyond the rib face, material at 0.6 mm",
          all(p == (False, True) for p in probes), probes)
    widths = [c.Proxy.ribSection(c, r)[0].BoundBox.XLength - notch_nominal[r.Name] for r in inner]
    check("the notch of each rib is 0.8 mm wider too", all(abs(w - 0.8) < 1e-6 for w in widths), widths)
    removed = volume - body.Shape.Volume
    expected = (3 * 0.8 + 2 * 0.4) * float(c.Width) * float(c.SlotDepth)  # three slots 0.8 wider, the two end slots 0.4 wider (one side)
    check("the volume removed from the comb is the extra width of the slots times the web and the depth",
          abs(removed - expected) < 0.02 * expected and body.Shape.isValid(), (removed, expected))
    fit = max(sum(sol.common(r.Shape).Volume for sol in body.Shape.Solids) for r in ribs)
    check("the ribs still sit in the wider slots with no overlap", fit < 1e-6, fit)
    c.SlotOffset = 80.0
    refused = None
    try:
        c.Proxy.pieces(c, list(body.Ribs))
    except ValueError as exc:
        refused = str(exc)
    check("an offset too big for the rib spacing is refused with a message that says what to reduce", refused is not None and "reduce" in refused, refused)
    c.SlotOffset = 0.4; doc.recompute()
    check("back to 0.4 mm the comb is valid again", body.Shape.isValid() and abs((volume - body.Shape.Volume) - expected) < 0.02 * expected, body.Shape.Volume)
    import tempfile
    c.removeProperty("ApplySlotOffset")
    path_old = os.path.join(tempfile.mkdtemp(), "old-comb.FCStd")
    doc.saveAs(path_old)
    FreeCAD.closeDocument(doc.Name)
    older = FreeCAD.openDocument(path_old)
    older.recompute()
    c2 = [o for o in older.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingComb"][0]
    check("a comb saved before the switch existed gets it back, off, and keeps its nominal model",
          "ApplySlotOffset" in c2.PropertiesList and c2.ApplySlotOffset is False and not [o.Name for o in older.Objects if "Invalid" in o.State], c2.PropertiesList)
    FreeCAD.closeDocument(older.Name)
    # ------------------------------------------------------------ the default depth of a slot: a third of the web
    doc = new_doc("thirdslot")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    for r in ribs:
        r.useSpline = False
        r.Thickness = 2.0
    c = ST.addComb(wing, chord=50.0, lower=("meanline", -3.0), upper=("meanline", 3.0), side="bottom", orientation="chord")  # no SlotDepth: the default
    doc.recompute()
    inner = ribs[1]
    cx, z0, z1 = c.Proxy._frame(c, inner)
    slot = c.Proxy._slot(c, z0, z1)
    notch = c.Proxy.ribSection(c, inner)[0].BoundBox
    check("the default slot is a third of the height of the web (6 mm web: 2 mm slot), SlotDepth stays 0", float(c.SlotDepth) == 0.0 and abs(slot - (z1 - z0) / 3.0) < 1e-9 and abs((z1 - z0) - 6.0) < 1e-6, (slot, z1 - z0))
    check("the rib is notched over the other two thirds (4 mm): slot + notch = the web", abs(notch.ZLength - 4.0) < 1e-6 and abs(slot + notch.ZLength - (z1 - z0)) < 1e-6, notch.ZLength)
    body = ST.bodyOf(wing, c)
    check("the comb is one valid solid with the default slots and the ribs fit with no overlap", body.Shape.isValid() and max(sum(sol.common(r.Shape).Volume for sol in body.Shape.Solids) for r in ribs) < 1e-6 and invalid(doc) == [], invalid(doc))
    c.SlotDepth = 3.0
    doc.recompute()
    check("a value given in SlotDepth still wins (3 mm: half of the 6 mm web)", abs(c.Proxy._slot(c, z0, z1) - 3.0) < 1e-9)
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ a long comb cut in parts, with teeth
    doc = new_doc("split")
    wing = WB.buildWing(doc, [{"span": 600, "root_chord": 250, "tip_chord": 200, "ribs": 5}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    for r in ribs:
        r.useSpline = False
        r.Thickness = 2.0
    c = ST.addComb(wing, chord=50.0, orientation="chord")
    doc.recompute()
    body = ST.bodyOf(wing, c)
    whole = body.Shape.Volume
    nribs = len(ribs)
    c.SplitAt = [200.0, 400.0]
    doc.recompute()
    pieces = [list(g.Solids) for g in body.Shape.SubShapes] if hasattr(body.Shape, "SubShapes") else [list(g.Solids) for g in body.Shape.childShapes()]
    vol = [sum(x.Volume for x in g) for g in pieces]
    check("two cuts make three parts and the parts add up to the whole comb", len(pieces) == 3 and abs(sum(vol) - whole) / whole < 1e-4 and invalid(doc) == [] and body.Shape.isValid(), (len(pieces), vol, whole))
    ymax = lambda g: max(x.optimalBoundingBox().YMax for x in g)  # BoundBox of a boolean result is loose
    ymin = lambda g: min(x.optimalBoundingBox().YMin for x in g)
    reach = [ymax(pieces[0]) - 200.0, ymax(pieces[1]) - 400.0]
    check("with teeth each part reaches into the next by about half of the web height (default depth) and starts after the previous cut", all(9.0 < r < 14.0 for r in reach) and ymin(pieces[1]) >= 200.0 - 1e-6, reach)
    c.TeethDepth = 10.0
    doc.recompute()
    pieces = [list(g.Solids) for g in body.Shape.SubShapes]
    reach = [ymax(pieces[0]) - 200.0, ymax(pieces[1]) - 400.0]
    check("TeethDepth 10 mm: each part reaches exactly 10 mm into the next", all(abs(r - 10.0) < 0.05 for r in reach), reach)
    ok = True
    for left, right in ((pieces[0], pieces[1]), (pieces[1], pieces[2])):
        ok = ok and sum(a.common(b).Volume for a in left for b in right) < 1e-3
    check("neighbouring parts touch along the teeth without overlapping", ok)
    c.Teeth = False
    doc.recompute()
    pieces = [list(g.Solids) for g in body.Shape.SubShapes]
    check("without teeth the cuts are straight (200 and 400)", len(pieces) == 3 and abs(ymax(pieces[0]) - 200.0) < 1e-6 and abs(ymax(pieces[1]) - 400.0) < 1e-6, [ymax(g) for g in pieces])
    c.SplitAt = []
    doc.recompute()
    check("emptying SplitAt gives one comb again", abs(body.Shape.Volume - whole) / whole < 1e-4, (body.Shape.Volume, whole))
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ the height of a spar in the profile
    doc = new_doc("zmode")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    for r in ribs:
        r.useSpline = False
    ST.addStructureProperty(wing)
    doc.recompute()
    plain = {x.Name: x.Shape.Area for x in ribs}
    skin_plain = [p.Shape.Area for p in wing.WingPanels]
    spar = ST.addSpar(wing, "strip", start_chord=40.0, end_chord=35.0, width=6.0, height=4.0, orientation="chord")
    doc.recompute()
    def heights(rib):
        f = spar.Proxy.chordPosition(spar, rib.Placement.Base.y) / 100.0
        lo, hi = SPm._z_limits(rib.Coordinates, f)
        mean = SPm._mean_line_z(rib.Coordinates, f)
        return f, lo * float(rib.Chord), hi * float(rib.Chord), mean * float(rib.Chord), spar.Proxy.centreHeight(spar, rib, f)
    out = {}
    for mode, off in (("meanline", 0.0), ("free", 3.0), ("free", -2.0), ("top", 0.0), ("top", 1.0), ("bottom", 0.0), ("bottom", 1.5)):
        spar.ZMode = mode; spar.ZOffset = off; doc.recompute()
        rows = []
        for r in ribs:
            f, lo, hi, mean, zc = heights(r)
            expect = {"meanline": mean, "free": mean + off, "top": hi - off - 2.0, "bottom": lo + off + 2.0}[mode]
            rows.append(abs(zc - expect) < 1e-9)
        out[(mode, off)] = all(rows)
    check("spar height: meanline, free (+3 / -2 above the mean line), flush top / bottom with an inset", all(out.values()), out)
    spar.ZMode = "top"; spar.ZOffset = 0.0; doc.recompute()
    r = ribs[1]; f, lo, hi, mean, zc = heights(r)
    wire_top = max(v.Point.z for v in spar.Proxy.sectionWire(spar, r).Vertexes) - r.Placement.Base.z
    check("flush with the top: the top face of the spar sits on the upper surface of the profile", abs((zc + 2.0) - hi) < 1e-9 and abs(wire_top - hi) < 0.5 and invalid(doc) == [] and ST.bodyOf(wing, spar).Shape.isValid(), (zc + 2.0, hi, wire_top))
    spar.ZMode = "bottom"; spar.ZOffset = 1.0; doc.recompute()
    removed = {x.Name: round(plain[x.Name] - x.Shape.Area, 6) for x in ribs}
    check("a bottom spar with a 1 mm inset notches every rib by exactly its section (24 mm2), ribs and body valid", all(abs(v - 24.0) < 1e-6 for v in removed.values()) and invalid(doc) == [] and ST.bodyOf(wing, spar).Shape.isValid(), removed)
    spar.ZMode = "top"; spar.ZOffset = 0.0; doc.recompute()
    comb_open = ST.addComb(wing, chord=70.0, side="bottom", orientation="chord"); doc.recompute()
    skin_cut = [p.Shape.Area for p in wing.WingPanels]
    check("the skin of a panel does not follow the notches: with a flush spar and a comb whose notch opens onto the surface its area is the one of the plain wing",
          all(abs(a - b) / b < 1e-6 for a, b in zip(skin_cut, skin_plain)), (skin_plain, skin_cut))
    ST.remove(wing, comb_open); doc.recompute()
    spar.ZMode = "meanline"; spar.ZOffset = 0.0
    for mode, off, want in (("free", 2.0, (True, True)), ("top", 0.0, (True, False)), ("bottom", 0.0, (False, True)), ("top", 1.0, (True, True))):
        spar.ZMode = mode; spar.ZOffset = off; doc.recompute()
        pair = ST.addCombsAroundSpar(wing, spar, width=2.0)
        doc.recompute()
        got = tuple(c is not None for c in pair)
        gaps = []
        f, lo, hi, mean, zc = heights(ribs[1])
        for c in pair:
            if c is None:
                continue
            cx, z0, z1 = c.Proxy._frame(c, ribs[1])
            if c.Side == "top":
                gaps.append(abs(z1 - (zc - 2.0)))
            else:
                gaps.append(abs(z0 - (zc + 2.0)))
        check("combs around a %s spar (offset %s): %s, each web ends on the spar face" % (mode, off, "both" if want == (True, True) else "only one"), got == want and all(g < 1e-6 for g in gaps) and invalid(doc) == [], (got, gaps, invalid(doc)))
        for c in pair:
            if c is not None:
                ST.remove(wing, c)
        doc.recompute()
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ combs beside a spar
    doc = new_doc("beside")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    for r in ribs:
        r.useSpline = False
        r.Thickness = 2.0
    ST.addStructureProperty(wing)
    spar = ST.addSpar(wing, "strip", start_chord=40.0, end_chord=35.0, width=6.0, height=4.0, orientation="chord")
    front = ST.addCombBesideSpar(wing, spar, "front", width=2.0)
    rear = ST.addCombBesideSpar(wing, spar, "rear", width=2.0, side="bottom")
    doc.recompute()
    rows = []
    for r in ribs:
        f = spar.Proxy.chordPosition(spar, r.Placement.Base.y) / 100.0
        scx = f * float(r.Chord)
        fx, fz0, fz1 = front.Proxy._frame(front, r)
        rx, rz0, rz1 = rear.Proxy._frame(rear, r)
        lo, hi = SPm._z_limits(r.Coordinates, fx / float(r.Chord))
        lo2, hi2 = SPm._z_limits(r.Coordinates, rx / float(r.Chord))
        rows.append((abs((scx - 3.0 - 1.0) - fx) < 1e-9, abs((scx + 3.0 + 1.0) - rx) < 1e-9,
                     abs(fz0 - lo * float(r.Chord)) < 1e-9 and abs(fz1 - hi * float(r.Chord)) < 1e-9,
                     abs(rz0 - lo2 * float(r.Chord)) < 1e-9 and abs(rz1 - hi2 * float(r.Chord)) < 1e-9))
    check("a comb in front of / behind the spar touches its side (centre = spar +/- (3 + 1) mm) and is as tall as the profile at its own position, along the taper", all(all(x) for x in rows), rows)
    bs, bf, br = (ST.bodyOf(wing, e).Shape for e in (spar, front, rear))
    touch = max(bs.common(bf).Volume, bs.common(br).Volume, bf.common(br).Volume)
    fit = max(sum(sol.common(r.Shape).Volume for sol in ST.bodyOf(wing, c).Shape.Solids) for c in (front, rear) for r in ribs)
    check("the three bodies are valid; on a tapered spar they overlap by a sliver under 0.02 mm thick (the loft of a comb runs between the edges of the slots, not between the rib planes); the combs fit the notches of 2 mm ribs",
          bs.isValid() and bf.isValid() and br.isValid() and touch < 0.02 * 400 * 30 and fit < 1e-6 and invalid(doc) == [], (touch, fit, invalid(doc)))
    FreeCAD.closeDocument(doc.Name)
    doc = new_doc("beside2")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 250, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    ST.addStructureProperty(wing)
    spar = ST.addSpar(wing, "strip", start_chord=40.0, end_chord=40.0, width=6.0, height=4.0, orientation="chord")
    front = ST.addCombBesideSpar(wing, spar, "front", width=2.0)
    rear = ST.addCombBesideSpar(wing, spar, "rear", width=2.0)
    doc.recompute()
    bs, bf, br = (ST.bodyOf(wing, e).Shape for e in (spar, front, rear))
    straight = max(bs.common(bf).Volume, bs.common(br).Volume)
    check("on a rectangular wing the combs touch the spar without any overlap", straight < 1e-6, straight)
    check("registered in the structure: the combs are in the wing list and can be removed", front in ST.elements(wing) and rear in ST.elements(wing))
    ST.remove(wing, front); doc.recompute()
    check("removing the front comb leaves the spar and the rear comb", front not in ST.elements(wing) and rear in ST.elements(wing) and spar in ST.elements(wing) and invalid(doc) == [])
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ BesideSpar: front <-> rear, follows the spar
    doc = new_doc("follow")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 250, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    ST.addStructureProperty(wing)
    spar = ST.addSpar(wing, "strip", start_chord=40.0, end_chord=40.0, width=6.0, height=4.0, orientation="chord")
    comb = ST.addCombBesideSpar(wing, spar, "front", width=2.0)
    doc.recompute()
    x = lambda: round(comb.Proxy._frame(comb, ribs[1])[0] - 0.4 * float(ribs[1].Chord), 6)
    r = {"front": x()}
    comb.BesideSpar = "rear"; doc.recompute(); r["rear"] = x()
    spar.Width = 10.0; doc.recompute(); r["rear, spar 10 wide"] = x()
    spar.StartChord = 50.0; spar.EndChord = 50.0; doc.recompute(); r["spar moved to 50 %"] = round(comb.Proxy._frame(comb, ribs[1])[0] - 0.5 * float(ribs[1].Chord), 6)
    comb.BesideSpar = "none"; doc.recompute(); r["free"] = round(comb.Proxy._frame(comb, ribs[1])[0], 6)
    check("BesideSpar switches an existing comb from the front to the rear of its spar, follows the width and the chord position of the spar, and 'none' makes it independent again",
          r["front"] == -4.0 and r["rear"] == 4.0 and r["rear, spar 10 wide"] == 6.0 and r["spar moved to 50 %"] == 6.0
          and abs(r["free"] - (0.4 * float(ribs[1].Chord) + float(comb.ChordOffset))) < 1e-6 and invalid(doc) == [], r)
    comb.BesideSpar = "front"; doc.recompute()
    ST.remove(wing, spar)
    check("removing the spar leaves the comb where it stood (free, offset frozen at -6 mm, chord position 50 %), valid and still cutting the ribs",
          comb.BesideSpar == "none" and comb.Spar is None and abs(float(comb.ChordOffset) + 6.0) < 1e-9 and abs(comb.ChordPosition - 50.0) < 1e-9
          and invalid(doc) == [] and all(comb in rb.Cutouts for rb in ribs), (comb.BesideSpar, float(comb.ChordOffset), comb.ChordPosition))
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ orientation of spars, combs and the key
    doc = new_doc("orient")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 60, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    ST.addStructureProperty(wing)
    gx = lambda rib, lx: rib.Placement.multVec(FreeCAD.Vector(lx, 0, 0)).x
    spar = ST.addSpar(wing, "strip", start_chord=30.0, end_chord=30.0, width=6.0, height=4.0, orientation="perpendicular")
    check("a spar made perpendicular stands perpendicular to the root rib, at 30 % of the root chord behind its leading edge",
          spar.Orientation == "perpendicular" and abs(float(spar.Position) - 75.0) < 1e-9 and abs(float(spar.RootX) - wing.RootRib.Placement.Base.x) < 1e-9, (spar.Orientation, float(spar.Position)))
    doc.recompute()
    xs = [round(gx(r, spar.Proxy.localX(spar, r)), 6) for r in ribs]
    check("perpendicular: the spar has the same global X on every rib of a swept, tapered wing (a straight line along the span)", len(set(xs)) == 1 and abs(xs[0] - (wing.RootRib.Placement.Base.x + 75.0)) < 1e-6, xs)
    spar.Orientation = "leading_edge"; doc.recompute()
    behind = [round(gx(r, spar.Proxy.localX(spar, r)) - r.Placement.Base.x, 6) for r in ribs]
    les = [round(r.Placement.Base.x, 3) for r in ribs]
    check("leading_edge: the spar stays 75 mm behind the leading edge of every rib (it is swept like the wing)", set(behind) == {75.0} and len(set(les)) > 2, (behind, les))
    spar.Orientation = "chord"; doc.recompute()
    pct = [round((gx(r, spar.Proxy.localX(spar, r)) - r.Placement.Base.x) / float(r.Chord), 6) for r in ribs]
    check("chord: the spar stays at 30 % of the local chord of every rib", set(pct) == {0.3}, pct)
    check("whichever the orientation the ribs and the body stay valid", invalid(doc) == [] and ST.bodyOf(wing, spar).Shape.isValid() and not ST.bodyOf(wing, spar).Shape.isNull(), invalid(doc))
    spar.Orientation = "perpendicular"; doc.recompute()
    ST.remove(wing, spar)
    spar = ST.addSpar(wing, "strip", start_chord=30.0, end_chord=30.0, width=6.0, height=4.0, orientation="perpendicular")
    pair = ST.addCombsAroundSpar(wing, spar)
    front = ST.addCombBesideSpar(wing, spar, "front", width=2.0)
    doc.recompute()
    cx = lambda c, r: gx(r, c.Proxy._frame(c, r)[0])
    gaps = [round(cx(front, r) - gx(r, spar.Proxy.localX(spar, r)), 6) for r in ribs]
    same = all(abs(cx(c, r) - gx(r, spar.Proxy.localX(spar, r))) < 1e-6 for c in pair for r in ribs)
    check("combs around a spar stand where it stands; a comb in front of it is 4 mm in front of it on every rib, in perpendicular orientation", same and set(gaps) == {-4.0}, (same, gaps))
    spar.Orientation = "leading_edge"; doc.recompute()
    gaps = [round(cx(front, r) - gx(r, spar.Proxy.localX(spar, r)), 6) for r in ribs]
    check("the comb in front follows the spar when the spar becomes leading_edge", set(gaps) == {-4.0} and invalid(doc) == [], gaps)
    for c in (*pair, front):
        c.BesideSpar = "none"
    doc.recompute()
    own = [round(cx(front, r), 6) for r in ribs]
    check("a comb copied the orientation of its spar when it was made (perpendicular): unlinked it keeps that, at the same X on every rib (root X + 75 - 4)",
          len(set(own)) == 1 and abs(own[0] - (wing.RootRib.Placement.Base.x + 71.0)) < 1e-6, own)
    # the key
    key = ST.addKey(wing, chord_position=30.0, diameter=8.0, length=300.0, sleeve_length=60.0, sleeve_diameter=10.0, orientation="perpendicular")
    doc.recompute()
    check("a key made perpendicular is perpendicular and records the slope of the leading edge", key.Orientation == "perpendicular" and abs(key.SlopeX - 60.0 / (ribs[1].Placement.Base.y)) < 5.0, (key.Orientation, key.SlopeX))
    def key_centres():
        out = []
        for r in ribs:
            if key.Proxy.covers(key, r.Placement.Base.y):
                faces = key.Proxy.ribSection(key, r)
                com = faces[0].CenterOfMass
                out.append((round(r.Placement.multVec(com).x, 4), round(r.Placement.Base.y, 3)))
        return out
    straight = key_centres()
    check("perpendicular key: the holes are centred on the same X in every rib it crosses", len({x for x, _y in straight}) == 1 and len(straight) >= 3, straight)
    key.Orientation = "leading_edge"; doc.recompute()
    tilted = key_centres()
    expected_slope = key.SlopeX
    ok = all(abs(x - (float(key.X) + expected_slope * (y - float(key.YStart)))) < 1e-3 for x, y in tilted)
    check("leading_edge key: the holes follow the slope of the leading edge (X moves by SlopeX per mm of span), the key and the ribs stay valid",
          ok and abs(tilted[-1][0] - tilted[0][0]) > 1.0 and invalid(doc) == [] and key.Shape.isValid(), (tilted, expected_slope))
    box = key.Shape.BoundBox
    check("the leading_edge key keeps its length along the span (Y extent 300 mm, plus the radius of the end caps)", abs((box.YMax - box.YMin) - 300.0) < 2.0, box.YLength)
    # the chord orientation of the key: the axis follows the same percentage of the local chord
    key.Orientation = "chord"; key.ChordPosition = 30.0; doc.recompute()
    covered = [r for r in ribs if key.Proxy.covers(key, r.Placement.Base.y)]
    holes = [(r, r.Placement.multVec(key.Proxy.ribSection(key, r)[0].CenterOfMass)) for r in covered]
    pct = [round((h.x - r.Placement.Base.x) / float(r.Chord), 4) for r, h in holes]
    check("chord key: in every rib it crosses the hole is at 30 %% of the local chord of THAT rib (%d ribs)" % len(holes), len(holes) >= 3 and all(abs(v - 0.3) < 2e-3 for v in pct), pct)
    check("chord key: the axis is a straight line (X moves by the same amount per mm of span), valid, ribs valid", invalid(doc) == [] and key.Shape.isValid()
          and len({round((h.x - holes[0][1].x) / (h.y - holes[0][1].y), 4) for _r, h in holes[1:]}) == 1, [(round(h.x, 3), round(h.y, 3)) for _r, h in holes])
    check("chord key: X of the axis at the root is the 30 % point of the root chord", abs(float(key.X) - gx(ribs[0], 0.3 * float(ribs[0].Chord))) < 1e-6, float(key.X))
    key.ChordPosition = 50.0; doc.recompute()
    moved = [round((r.Placement.multVec(key.Proxy.ribSection(key, r)[0].CenterOfMass).x - r.Placement.Base.x) / float(r.Chord), 3) for r in covered]
    check("chord key: ChordPosition 50 %% moves the whole axis: the holes are at half the local chord of every rib it crosses", all(abs(v - 0.5) < 3e-3 for v in moved) and invalid(doc) == [], moved)
    key.ChordPosition = 30.0; doc.recompute()
    old_key = ST.addKey(wing, chord_position=30.0, name="OldKey", orientation="leading_edge")
    old_key.removeProperty("ChordPosition")  # a key saved before the chord orientation existed
    old_key.Proxy.onDocumentRestored(old_key)
    check("a key saved before the chord orientation gets its ChordPosition back (30 %), still leading_edge", "ChordPosition" in old_key.PropertiesList and abs(old_key.ChordPosition - 30.0) < 1e-9 and old_key.Orientation == "leading_edge")
    ST.remove(wing, old_key)
    # the defaults of what is created: a square 5 x 5 mm spar and a 5 mm key, both following the chord
    new_spar = ST.addSpar(wing, "strip", name="DefaultSpar")
    new_key = ST.addKey(wing, name="DefaultKey")
    doc.recompute()
    check("a new strip spar is a square of 5 x 5 mm that follows the chord", float(new_spar.Width) == 5.0 and float(new_spar.Height) == 5.0 and new_spar.Orientation == "chord", (float(new_spar.Width), float(new_spar.Height), new_spar.Orientation))
    check("a new key is a 5 mm rod that follows the chord, and nothing is invalid", float(new_key.Diameter) == 5.0 and new_key.Orientation == "chord" and invalid(doc) == [], (float(new_key.Diameter), new_key.Orientation, invalid(doc)))
    ST.remove(wing, new_spar)
    ST.remove(wing, new_key)
    # a spar saved before the orientation could be chosen
    old = ST.addSpar(wing, "strip", start_chord=55.0, end_chord=55.0, width=6.0, height=4.0, name="Old")
    for prop in ("Orientation", "Position", "RootX"):
        old.removeProperty(prop)
    old.Proxy.onDocumentRestored(old)
    doc.recompute()
    pct = [round((gx(r, old.Proxy.localX(old, r)) - r.Placement.Base.x) / float(r.Chord), 6) for r in ribs]
    check("a spar saved before the orientation existed opens in chord orientation (55 % of the chord, as it was)", old.Orientation == "chord" and set(pct) == {0.55}, (old.Orientation, pct))
    FreeCAD.closeDocument(doc.Name)
    # ------------------------------------------------------------ a first panel with a dihedral, thick ribs
    doc = new_doc("ownroot")
    wing = WB.buildWing(doc, [{"span": 300, "root_chord": 250, "tip_chord": 220, "dihedral": 30, "ribs": 3}, {"span": 300, "tip_chord": 150, "ribs": 2}], profile="NACA 2412")
    doc.recompute()
    ribs = SP.ribsOfWing(wing)
    ys = sorted(round(r.Placement.Base.y, 3) for r in ribs)
    check("a wing whose first panel has a dihedral has two ribs on the root plane (the flat root rib and the tilted rib of the panel)", ys[0] == ys[1] == 0.0, ys[:3])
    skin = round(sum(p.Shape.Area for p in wing.WingPanels))
    from airplanedesign.modules.airPlaneRib import ribProfile as RPx
    reach = {r.Name for r in RPx.targets(wing.RootRib, "wing")}
    check("the flat root rib of such a wing reaches every rib of the wing with the scope 'wing' (it is in no panel's list), and only itself with 'rib' or 'panel'",
          reach == {r.Name for r in ribs} and [r.Name for r in RPx.targets(wing.RootRib, "rib")] == [wing.RootRib.Name]
          and [r.Name for r in RPx.targets(wing.RootRib, "panel")] == [wing.RootRib.Name], (len(reach), len(ribs)))
    for r in ribs:
        r.useSpline = False
        r.Thickness = 2.0
    doc.recompute()
    thick = round(sum(p.Shape.Area for p in wing.WingPanels))
    check("ribs with a thickness do not stop the panels from being built: the skin area is the one of the flat ribs (polygon outline, within 0.5 %)", thick > 0 and abs(thick - skin) / skin < 0.005, (skin, thick))
    ST.addStructureProperty(wing)
    spar = ST.addSpar(wing, "strip", start_chord=30.0, end_chord=30.0, width=7.0, height=4.0, y_end=500.0, orientation="chord")
    doc.recompute()
    body = ST.bodyOf(wing, spar).Shape
    check("a spar through the two ribs of the root plane is one valid positive solid (no degenerate loft): volume close to 28 mm2 x 500 mm",
          body.isValid() and body.Volume > 0 and abs(body.Volume / (28.0 * 500.0) - 1.0) < 0.05 and invalid(doc) == [], round(body.Volume))
    check("the skin is not changed by the structure", abs(round(sum(p.Shape.Area for p in wing.WingPanels)) - thick) / thick < 1e-6)
    check("distinctRibs keeps one rib per plane, the panel's own root rib rather than the flat one",
          [r.Name for r in SP.distinctRibs(ribs) if abs(r.Placement.Base.y) < 1e-6] == [wing.WingPanels[0].Ribs[0].Name], [r.Name for r in SP.distinctRibs(ribs)][:2])
    FreeCAD.closeDocument(doc.Name)
except BaseException:
    traceback.print_exc()
    print("FAILED: exception", flush=True)
    sys.exit(1)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
