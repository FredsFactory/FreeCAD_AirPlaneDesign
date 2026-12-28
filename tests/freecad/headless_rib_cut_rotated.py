"""A spar or a comb cuts the ribs of a panel with a dihedral where it should (roadmap 8.1.x, found while recording the README animation).

``airPlaneAirFoil.process`` (the profiles read from a file) used to turn the face of the rib by its angle read in radians, so the cut-out
was made in the wrong place and the rib ended up mirrored and shifted (X from -155 to 37 mm instead of 35 to 228). The wing here is made
with the default profile file on purpose (``automation.create_wing``); a NACA wing was not affected.

    freecadcmd tests/freecad/headless_rib_cut_rotated.py        # prints PASS / FAIL lines and ALL OK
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

from airplanedesign import automation as A
import airplanedesign.modules.airPlaneStructure.structure as ST

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 5},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 5},
]
doc = FreeCAD.newDocument("rotated_cut")
made = A.create_wing({"rows": ROWS}, document=doc.Name)
doc.recompute()
wing = doc.getObject(made["wing"])
panels = list(wing.WingPanels)
tilted = panels[1].Ribs[1]
flat = panels[0].Ribs[1]
check("the panel with a dihedral has a tilted rib", abs(tilted.Placement.Rotation.Angle) > 0.05, tilted.Placement.Rotation)
check("the wing is made with a profile file", tilted.NacaProfil == "", tilted.NacaProfil)


def state(rib):
    box = rib.Shape.BoundBox
    return box.XMin, box.XMax, rib.Shape.Area


before = {rib.Name: state(rib) for rib in (flat, tilted)}
spar = ST.addSpar(wing, "strip", z_mode="top", width=5.0, height=5.0)
doc.recompute()
for label, rib in (("a flat rib", flat), ("a tilted rib", tilted)):
    x0, x1, _area = before[rib.Name]
    x0b, x1b, _area2 = state(rib)
    check("%s stays where it was (X %.1f..%.1f)" % (label, x0, x1), abs(x0b - x0) < 1.0 and abs(x1b - x1) < 1.0, (x0, x1, x0b, x1b))
    # where the spar is: the centre of its section (in the frame of the rib) must now be a hole in the rib, in the global frame
    centre = rib.Placement.multVec(spar.Proxy.ribSection(spar, rib)[0].CenterOfMass)
    check("%s has the notch of the spar at the spar (the point is no longer in the rib)" % label, not rib.Shape.isInside(centre, 1e-6, True), centre)

ST.addCombBesideSpar(wing, spar, "rear", side="top")
ST.addCombBesideSpar(wing, spar, "front", side="bottom")
doc.recompute()
x0, x1, _ = before[tilted.Name]
x0b, x1b, _area3 = state(tilted)
check("with the combs too, the tilted rib is still in place", abs(x0b - x0) < 1.0 and abs(x1b - x1) < 1.0, (x0, x1, x0b, x1b))
check("nothing is invalid", not [o.Name for o in doc.Objects if not o.isValid()])

print("ROTATED CUT DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
