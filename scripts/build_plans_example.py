"""Build the example of roadmap 8.3.5: an aircraft (wing, stabiliser, fin) read off the three views of ONE sheet, as the tutorial does by hand.

    freecadcmd scripts/build_plans_example.py [sheet.jpg] [output.FCStd]
    (default: examples/planes/cap10_3vues.jpg -> examples/planes/cap10_from_plans.FCStd)

The sheet is the three-view drawing of a CAP 10B (top view with the nose to the left, nose-on view, profile with the nose to the left). It is cut in three
images, which are added as the plans of the aircraft (top, side = the nose-on view, front = the profile), calibrated on the span (top and nose-on view) and on
the nose-to-tail length the top view gives (profile), aligned on the root leading edge of the wing; then the points a person would click are turned into
the tables of the wing, the stabiliser and the fin and the three surfaces are built. The pixel positions below are those of THIS sheet (in the three cut images).
"""
import os
import sys
import tempfile

import FreeCAD
from PySide import QtGui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign.modules.airPlanePlane import planeCommand as PLC
from airplanedesign.modules.airPlanePlans import planCommand as PC
from airplanedesign.modules.airPlanePlans import planScale as PS
from airplanedesign.modules.airPlanePlans import planTrace as PT
from airplanedesign.modules.airPlaneWing import airPlaneWingWizard as AW

V = FreeCAD.Vector
paths_given = [a for a in sys.argv if a.lower().endswith((".jpg", ".png", ".fcstd"))]
SHEET = next((a for a in paths_given if not a.lower().endswith(".fcstd")), os.path.join(ROOT, "examples", "planes", "cap10_3vues.jpg"))
OUT = next((a for a in paths_given if a.lower().endswith(".fcstd")), os.path.join(ROOT, "examples", "planes", "cap10_from_plans.FCStd"))

SPAN_MM = 8060.0  # the real span of the CAP 10B

# the three views on the sheet: box in the sheet (pixels), then in each cut image the pixels of what is clicked
CUTS = {"top": (46, 490, 1706, 2418), "side": (520, 153, 2432, 742), "front": (76, 2754, 1713, 3366)}
SPAN_TOP = ((555, 4), (555, 1921))  # the two wing tips in the top view
SPAN_NOSE_ON = ((3, 283), (1897, 283))  # the two wing tips in the nose-on view
NOSE_TAIL_TOP = ((9, 957), (1650, 957))  # nose and tail of the fuselage in the top view: the length the profile is calibrated on
NOSE_TAIL_PROFILE = ((16, 290), (1619, 290))
ROOT_LE_TOP = (422, 965)  # the root leading edge of the wing: the origin of the model
AXIS_NOSE_ON = (950, 360)  # the axis of the aircraft at the wing root, in the nose-on view
WING_TOP = [(422, 965), (777, 965), (422, 490), (774, 490), (483, 8), (624, 8)]  # root, junction, tip: leading edge then trailing edge
WING_SIDE = [(950, 360), (1425, 324), (1898, 280)]  # the same stations in the nose-on view: the dihedral
STAB_TOP = [(1301, 965), (1490, 965), (1327, 625), (1447, 625)]
FIN_PROFILE = [(1290, 367), (1589, 367), (1382, 237), (1469, 237)]
WING_LEVEL_PROFILE = 383  # the height of the wing in the profile: Z = 0


def cut(sheet, folder):
    image = QtGui.QImage(sheet)
    paths = {}
    for view, (x0, y0, x1, y1) in CUTS.items():
        paths[view] = os.path.join(folder, view + ".png")
        image.copy(x0, y0, x1 - x0, y1 - y0).save(paths[view])
    return paths


def calibrate(doc, plane, pixels, real):
    PC.calibrate(doc, plane, PS.worldOf(plane, pixels[0]), PS.worldOf(plane, pixels[1]), real)


def main():
    folder = tempfile.mkdtemp(prefix="apd_cap10_")
    paths = cut(SHEET, folder)
    doc = FreeCAD.newDocument("CAP10_from_plans")
    doc.UndoMode = 1
    aircraft = PLC.createPlane(doc)
    aircraft.Label = "CAP 10B"
    plans = {view: PC.addPlan(doc, view, paths[view], aircraft) for view in ("top", "side", "front")}
    doc.recompute()
    calibrate(doc, plans["top"], SPAN_TOP, SPAN_MM)
    calibrate(doc, plans["side"], SPAN_NOSE_ON, SPAN_MM)
    fuselage = PS.measure(PS.worldOf(plans["top"], NOSE_TAIL_TOP[0]), PS.worldOf(plans["top"], NOSE_TAIL_TOP[1]))
    calibrate(doc, plans["front"], NOSE_TAIL_PROFILE, fuselage)  # the profile follows the length the top view gives
    doc.recompute()
    aircraft.fuselageLength = fuselage
    # the origin of the model is the root leading edge of the wing; the nose-on view has its axis there; the profile has its nose where the top view has it
    nose = PS.worldOf(plans["top"], NOSE_TAIL_TOP[0]) - PS.worldOf(plans["top"], ROOT_LE_TOP)  # the nose, seen from the origin
    PS.moveTo(plans["top"], PS.worldOf(plans["top"], ROOT_LE_TOP), V(0, 0, 0))
    PS.moveTo(plans["side"], PS.worldOf(plans["side"], AXIS_NOSE_ON), V(0, 0, 0))
    PS.moveTo(plans["front"], PS.worldOf(plans["front"], (NOSE_TAIL_PROFILE[0][0], WING_LEVEL_PROFILE)), V(nose.x, 0, 0))
    doc.recompute()

    def world(plane, points):
        return [PS.worldOf(plane, p) for p in points]

    surfaces = []
    rows, report = PT.planformRows(world(plans["top"], WING_TOP), world(plans["side"], WING_SIDE))
    surfaces.append(("Wing", None, rows, report, "NACA 2412"))
    rows, report = PT.planformRows(world(plans["top"], STAB_TOP))
    surfaces.append(("Stabiliser", "stabiliser", rows, report, "NACA 0009"))
    rows, report = PT.planformRows(world(plans["front"], FIN_PROFILE), axis="z")
    surfaces.append(("Fin", "fin", rows, report, "NACA 0009"))
    for name, role, rows, report, profile in surfaces:
        origin = report["origin"]
        spec = {"rows": rows, "profile": profile, "planform": None, "name": name, "role": role,
                "placement": PT.surfacePlacement(role or "wing", origin) if (role or origin.Length > 1e-6) else None}
        AW.createFromSpec(doc, spec, aircraft)
        print("%s: %s, root leading edge at (%.0f, %.0f, %.0f) mm" % (name, ", ".join("span %.0f chord %.0f>%.0f" % (r["span"], r["root_chord"], r["tip_chord"]) for r in rows), origin.x, origin.y, origin.z), flush=True)
    doc.recompute()
    bad = [o.Name for o in doc.Objects if not o.isValid()]
    print("invalid objects:", bad, flush=True)
    doc.saveAs(OUT)
    print("saved", OUT, flush=True)
    return not bad


sys.exit(0 if main() else 1)
