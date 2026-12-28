"""Scale the model 1:n (roadmap 8.3.4), in ``freecadcmd``: an aircraft with a two-panel wing, a spar, a comb and a key, scaled 1:5. The geometry (spans,
chords, sweep, dihedral, positions along the span, the frame) follows, the material (rib thickness, section of the spar, slots) keeps its value, and
scales too with ``materials``; ratios are kept (chord / span of each panel, chord positions in %); one undo step; refusals touch nothing.

    freecadcmd tests/freecad/headless_model_scale.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys

import FreeCAD

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:
    pass
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import airplanedesign.modules.airPlaneStructure.structure as ST
from airplanedesign.modules.airPlanePlane import planeCommand as PLC
from airplanedesign.modules.airPlanePlans import modelScale as MS
from airplanedesign.modules.airPlaneWing import panelEdit as PE
from airplanedesign.modules.airPlaneWing import wingFrame as WF
from airplanedesign.modules.airPlaneWing import wizardBuild as WB

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def near(a, b, tol=1e-6):
    return abs(a - b) < tol


# ---- the ratio typed by the user
check("1:5 is 0.2, 5 is 1:5, 2:1 is 2, 1/4 is 0.25, 1,5:1 is 1.5", all(near(MS.parseRatio(t), v) for t, v in (("1:5", 0.2), ("5", 0.2), ("2:1", 2.0), ("1/4", 0.25), ("1,5:1", 1.5))))
for bad in ("", "abc", "0", "1:0", "-2"):
    try:
        MS.parseRatio(bad)
        check("the scale %r is refused" % bad, False, "no error")
    except MS.ScaleError as exc:
        check("the scale %r is refused, with the reason" % bad, bool(str(exc)))


def build(tag):
    doc = FreeCAD.newDocument(tag)
    doc.UndoMode = 1
    plane = PLC.createPlane(doc)
    rows = [
        {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 3},
        {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": 0, "ribs": 2},
    ]
    wing = WB.buildWing(doc, rows, attach_to=plane)
    doc.recompute()
    spar = ST.addSpar(wing, "strip", y_start=20.0, y_end=600.0, width=6.0, height=4.0, clearance=0.3)
    comb = ST.addComb(wing, y_start=20.0, y_end=600.0, chord=60.0, width=2.0, slot_width=1.5, slot_depth=5.0, clearance=0.2)
    key = ST.addKey(wing, chord_position=30.0, length=300.0, sleeve_length=100.0, diameter=5.0)
    part = WF.wrapWing(wing, FreeCAD.Placement(FreeCAD.Vector(100, 50, 20), FreeCAD.Rotation()))
    plane.fuselageLength = 800.0
    doc.recompute()
    return doc, plane, wing, spar, comb, key, part


doc, plane, wing, spar, comb, key, part = build("scale_a")
before = [PE.geometryOf(wing, p) for p in wing.WingPanels]
thick = [float(p.RibThickness) for p in wing.WingPanels]
spar_w, spar_h, comb_slot, key_d = float(spar.Width), float(spar.Height), float(comb.SlotWidth), float(key.Diameter)
y_end, key_len, chord_pos = float(spar.YEnd), float(key.Length), float(comb.ChordPosition)

result = MS.scaleModel(plane, 0.2)
doc.recompute()
after = [PE.geometryOf(wing, p) for p in wing.WingPanels]
check("the geometry of each panel is 1/5 (span, chords, sweep, dihedral)", all(near(after[i][k], before[i][k] * 0.2, 1e-4) for i in range(2) for k in before[i]), (before, after))
check("... so the ratios are kept (chord / span of each panel)", all(near(after[i]["tip_chord"] / after[i]["span"], before[i]["tip_chord"] / before[i]["span"], 1e-6) for i in range(2)))
check("the spar and the comb run over 1/5 of the span", near(float(spar.YEnd), y_end * 0.2, 1e-6) and near(float(comb.YEnd), 600.0 * 0.2, 1e-6), (float(spar.YEnd), float(comb.YEnd)))
check("the key is 1/5 as long and its sleeve too", near(float(key.Length), key_len * 0.2, 1e-6) and near(float(key.SleeveLength), 20.0, 1e-6))
check("the chord positions (%) do not change", near(float(comb.ChordPosition), chord_pos))
check("the material keeps its value: rib thickness, section of the spar, slot of the comb, diameter of the key", all(near(float(p.RibThickness), t) for p, t in zip(wing.WingPanels, thick)) and near(float(spar.Width), spar_w) and near(float(spar.Height), spar_h) and near(float(comb.SlotWidth), comb_slot) and near(float(key.Diameter), key_d))
check("the frame of the wing is moved 1/5 of the way and the fuselage reference length is scaled", near((part.Placement.Base - FreeCAD.Vector(20, 10, 4)).Length, 0.0, 1e-6) and near(float(plane.fuselageLength), 160.0), (part.Placement.Base, float(plane.fuselageLength)))
check("the report counts the wing and its panels", result["wings"] == 1 and result["panels"] == 2 and result["changed"] > 5, result)
check("nothing is invalid after the recompute", not [o.Name for o in doc.Objects if not o.isValid()], [o.Name for o in doc.Objects if not o.isValid()])

# ---- one undo step takes everything back
doc.undo()
doc.recompute()
back = [PE.geometryOf(wing, p) for p in wing.WingPanels]
check("one undo restores the geometry, the structure, the frame and the fuselage", all(near(back[i][k], before[i][k], 1e-4) for i in range(2) for k in before[i]) and near(float(spar.YEnd), y_end) and near(part.Placement.Base.x, 100.0) and near(float(plane.fuselageLength), 800.0), (back, float(spar.YEnd)))

# ---- the material scales too when asked
MS.scaleModel(plane, 0.5, materials=True)
doc.recompute()
check("with materials: rib thickness, spar section, slot and rod diameter are halved too", all(near(float(p.RibThickness), t * 0.5) for p, t in zip(wing.WingPanels, thick)) and near(float(spar.Width), spar_w * 0.5) and near(float(spar.Height), spar_h * 0.5) and near(float(comb.SlotWidth), comb_slot * 0.5) and near(float(key.Diameter), key_d * 0.5))
FreeCAD.closeDocument(doc.Name)

# ---- a scale that would leave the limits of the edits changes nothing
doc, plane, wing, spar, comb, key, part = build("scale_b")
snap = [PE.geometryOf(wing, p) for p in wing.WingPanels]
try:
    MS.scaleModel(plane, 0.001)
    check("a scale that makes a span under 1 mm is refused", False, "no error")
except MS.ScaleError as exc:
    check("a scale that makes a span under 1 mm is refused, with the reason", bool(str(exc)), exc)
check("... and nothing was touched", all(near(PE.geometryOf(wing, p)[k], snap[i][k]) for i, p in enumerate(wing.WingPanels) for k in snap[i]) and near(float(spar.YEnd), 600.0))
check("a scale of 1 does nothing", MS.scaleModel(plane, 1.0)["changed"] == 0)
# a single wing can be scaled too
MS.scaleModel(wing, 2.0)
doc.recompute()
check("a wing alone can be scaled (x2)", near(PE.geometryOf(wing, wing.WingPanels[0])["span"], snap[0]["span"] * 2.0, 1e-4) and near(float(plane.fuselageLength), 800.0))
FreeCAD.closeDocument(doc.Name)

print("MODEL SCALE DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
