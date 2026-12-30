"""Reading a planform off the plans (roadmap 8.3.3), in ``freecadcmd``: a wing of KNOWN dimensions (the example of the wizard) is turned into the points
a user would click on its top and side plans, read back with ``planformRows``, and the rows must be the known ones (a wing measured against known
dimensions); the refusals; the check of the stations of the side plan against the top plan; and the wing built from the rows has the dimensions it
was read from.

    freecadcmd tests/freecad/headless_plan_trace.py        # prints PASS / FAIL lines and ALL OK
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

from airplanedesign.modules.airPlanePlans import planImages as PI
from airplanedesign.modules.airPlanePlans import planTrace as PT
from airplanedesign.modules.airPlaneWing import panelEdit as PE
from airplanedesign.modules.airPlaneWing import wizardBuild as WB

failures = []

# these checks are about the geometry of FLAT ribs: the default thickness of 3 mm of a new panel (0.8.4b) is not what they measure
import airplanedesign.modules.airPlaneWing.wizardBuild as _WB_flat
import airplanedesign.modules.airPlaneWing.wpanelObject as _PO_flat

_WB_flat.DEFAULT_RIB_THICKNESS = _PO_flat.DEFAULT_RIB_THICKNESS = 0.0


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def near(a, b, tol=1e-6):
    return abs(a - b) < tol


V = FreeCAD.Vector
KNOWN = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": 0, "ribs": 2},
    {"span": 200, "root_chord": 150, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": 0, "ribs": 2},
]


def clicks(rows, origin=V(0, 0, 0)):
    """The points a user would click: the top plan (leading edge, trailing edge of each station) and the side plan (one point per station)."""
    top, side = [], []
    y, x, z = origin.y, origin.x, origin.z
    chord = rows[0]["root_chord"]
    top += [V(x, y, 0), V(x + chord, y, 0)]
    side.append(V(0, y, z))
    for row in rows:
        y += row["span"]
        x += row["sweep"]
        z += row["dihedral"]
        top += [V(x, y, 0), V(x + row["tip_chord"], y, 0)]
        side.append(V(0, y, z))
    return top, side


top, side = clicks(KNOWN)
rows, report = PT.planformRows(top, side)
check("a wing of known dimensions is read back: %d panels, spans %s" % (len(rows), [r["span"] for r in rows]), len(rows) == 3 and all(near(r["span"], k["span"]) for r, k in zip(rows, KNOWN)), rows)
check("... the root and tip chords", all(near(r["root_chord"], k["root_chord"]) and near(r["tip_chord"], k["tip_chord"]) for r, k in zip(rows, KNOWN)), rows)
check("... the sweep and the dihedral (from the side plan)", all(near(r["sweep"], k["sweep"]) and near(r["dihedral"], k["dihedral"]) for r, k in zip(rows, KNOWN)), rows)
check("... and the stations of the side plan agree with the top plan (no gap)", all(g < 1e-6 for g in report["station_y_gap"]) and len(report["station_y_gap"]) == 4, report)

# the same wing read from the top plan alone: no dihedral, and the plans are not at the origin (the plan was moved)
moved_top, _ = clicks(KNOWN, origin=V(120, 80, 0))
rows_top, report_top = PT.planformRows(moved_top)
check("without the side plan the dihedral is 0 and nothing is compared", all(r["dihedral"] == 0.0 for r in rows_top) and report_top["station_y_gap"] == [], (rows_top, report_top))
check("a plan that is not at the origin gives the same rows (only differences count)", all(near(a["span"], b["span"]) and near(a["sweep"], b["sweep"]) for a, b in zip(rows_top, rows)))

# ---- a side plan that is badly drawn shows in the report
bad_side = [V(0, p.y + (7.0 if i == 2 else 0.0), p.z) for i, p in enumerate(side)]
_, bad = PT.planformRows(top, bad_side)
check("a station of the side plan 7 mm off is reported (7 mm at station 3)", near(bad["station_y_gap"][2], 7.0) and near(bad["station_y_gap"][0], 0.0), bad)

# ---- a root clicked where the wing meets the fuselage is carried on to the axis of the aircraft
one = [{"span": 200.0, "root_chord": 300.0, "tip_chord": 280.0, "sweep": 10.0, "dihedral": 20.0, "twist": 0.0, "ribs": 2}]
carried, origin, rise = PT.toAxis(one, {"origin": V(50, 100, 0)}, 0.0, 10.0)
check("the first panel goes on to the axis along its own lines, and the root is on it", near(carried[0]["span"], 300) and near(carried[0]["root_chord"], 310) and near(carried[0]["tip_chord"], 280)
      and near(carried[0]["sweep"], 15) and near(carried[0]["dihedral"], 30) and near(rise, 10) and near((origin - V(45, 0, 0)).Length, 0) and one[0]["span"] == 200, (carried, origin, rise))
same, origin, rise = PT.toAxis(one, {"origin": V(50, 4, 0)}, 0.0, 10.0)
check("a root clicked on the axis keeps its panels", same == one and rise == 0.0 and near((origin - V(50, 0, 0)).Length, 0))

# ---- refusals
for name, points, extra in (
    ("an odd number of points", top[:-1], None),
    ("one station only", top[:2], None),
    ("a trailing edge in front of the leading edge", [top[0], V(top[0].x - 5, top[0].y, 0)] + top[2:], None),
    ("stations that go inward", top[:2] + top[4:6] + top[2:4], None),
    ("a side plan with a point missing", top, side[:-1]),
):
    try:
        PT.planformRows(points, extra)
        check("%s is refused" % name, False, "no error")
    except PI.PlanError as exc:
        check("%s is refused, with the reason" % name, bool(str(exc)), exc)

# ---- the labels the user is asked
labels = PT.stationLabels(3)
check("the user is asked 8 points for 3 panels, root first and the tip last", len(labels) == 8 and labels[0].startswith("Root") and labels[1].endswith("trailing edge") and labels[-1].startswith("Tip") and "Junction 2" in labels[5], labels)

# ---- a wing built from the rows has the dimensions it was read from
doc = FreeCAD.newDocument("trace")
wing = WB.buildWing(doc, rows)
doc.recompute()
built = PE.rowsOf(wing)
check("the wing built from the rows has the known dimensions (span, chords, sweep, dihedral)", all(near(b["span"], k["span"], 1e-3) and near(b["root_chord"], k["root_chord"], 1e-3) and near(b["tip_chord"], k["tip_chord"], 1e-3) and near(b["sweep"], k["sweep"], 1e-3) and near(b["dihedral"], k["dihedral"], 1e-3) for b, k in zip(built, KNOWN)), built)
check("... and nothing is invalid", not [o.Name for o in doc.Objects if not o.isValid()])
FreeCAD.closeDocument(doc.Name)

# ---- a fin is read on the front plan: the span goes up along Z, and the frame points up
fin_points = [V(1250, 0, 0), V(1470, 0, 0), V(1330, 0, 300), V(1450, 0, 300)]
fin_rows, fin_report = PT.planformRows(fin_points, axis="z")
check("a fin read with axis z: span 300 up, root chord 220, tip chord 120, sweep 80", len(fin_rows) == 1 and near(fin_rows[0]["span"], 300) and near(fin_rows[0]["root_chord"], 220) and near(fin_rows[0]["tip_chord"], 120) and near(fin_rows[0]["sweep"], 80), fin_rows)
check("... and the root leading edge is where the surface starts", near((fin_report["origin"] - V(1250, 0, 0)).Length, 0.0))
try:
    PT.planformRows([V(0, 0, 300), V(100, 0, 300), V(0, 0, 0), V(100, 0, 0)], axis="z")
    check("a fin clicked from the top down is refused", False, "no error")
except PI.PlanError:
    check("a fin clicked from the top down is refused", True)
check("a wing and a stabiliser are read on the top plan and the side plan, a fin on the front plan", PT.surfacePlans({"top": "T", "side": "S", "front": "F"}, "wing") == ("T", "S", "y") and PT.surfacePlans({"top": "T", "front": "F"}, "stabiliser") == ("T", None, "y") and PT.surfacePlans({"top": "T", "front": "F"}, "fin") == ("F", None, "z"))
try:
    PT.surfacePlans({"top": "T"}, "fin")
    check("a fin without a front plan is refused", False, "no error")
except PI.PlanError:
    check("a fin without a front plan is refused", True)
placement = PT.surfacePlacement("fin", V(1250, 40, 10))
check("a fin frame is turned up (local Y to global Z) at the clicked place, a stabiliser frame is only moved", near((placement.Rotation.multVec(V(0, 1, 0)) - V(0, 0, 1)).Length, 0.0, 1e-9) and near((placement.Base - V(1250, 0, 10)).Length, 0.0) and near(PT.surfacePlacement("stabiliser", V(1, 2, 3)).Rotation.Angle, 0.0) and near((PT.surfacePlacement("stabiliser", V(1, 2, 3)).Base - V(1, 2, 3)).Length, 0.0))

from airplanedesign.modules.airPlanePlane import planeCommand as PLC
from airplanedesign.modules.airPlaneWing import airPlaneWingWizard as AW
from airplanedesign.modules.airPlaneWing import wingFrame as WF

tail = FreeCAD.newDocument("tail_from_plans")
plane = PLC.createPlane(tail)
spec = {"rows": fin_rows, "profile": "NACA 0009", "planform": None, "name": "Fin", "role": "fin", "placement": placement}
fin, _warnings = AW.createFromSpec(tail, spec, plane)
tail.recompute()
frame = WF.frameOf(fin)
tip = fin.WingPanels[-1].Ribs[-1]
top_z = frame.Placement.multVec(tip.Shape.CenterOfMass).z  # the tip rib, in the model (not in the frame of the fin)
check("a fin built from the spec is a fin in a frame, one surface, pointing up from where it was read", fin.Role == "fin" and frame is not None and fin.Symmetric is False and near(top_z, 310.0, 1.0) and near(frame.Placement.Base.x, 1250.0), (fin.Role, top_z))
FreeCAD.closeDocument(tail.Name)

print("PLAN TRACE DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
