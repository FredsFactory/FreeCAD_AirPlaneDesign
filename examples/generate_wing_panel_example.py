"""Generate ``examples/WingPanel-example.FCStd`` (run with ``freecadcmd``).

The worked example of ``docs/WING_PANEL_TUTORIAL.md``: a plane with a
two-panel NACA 2412 wing built the way the workbench builds it
(``wizardBuild.buildWing`` on top of ``createWingSkeleton`` +
``buildSegmentPanel``): panel 1, span 400, chord 250 -> 200, sweep 30,
2 intermediate ribs; panel 2, span 300, chord 200 -> 120, sweep 50,
dihedral 60, TipTwist -3, 1 intermediate rib. Prints ``ALL OK``.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import FreeCAD

from airplanedesign.modules.airPlanePlane.planeObject import Plane
from airplanedesign.modules.airPlanePlane.planeViewProvider import ViewProviderPlane
from airplanedesign.modules.airPlaneWing import wizardBuild as WB

OUT = os.path.join(ROOT, "examples", "WingPanel-example.FCStd")

doc = FreeCAD.newDocument("WingPanelExample")
plane = doc.addObject("App::DocumentObjectGroupPython", "plane")
plane.Group = []
Plane(plane)
if plane.ViewObject is not None:
    ViewProviderPlane(plane.ViewObject)
plane.Label = "WingPanelExamplePlane"
plane.fuselageLength, plane.fuselageHeight, plane.fuselageWidth = 1000.0, 120.0, 100.0

rows = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "tip_chord": 120, "sweep": 50, "dihedral": 60, "twist": -3, "ribs": 1},
]
wing = WB.buildWing(doc, rows, profile="NACA 2412", name="Wing", attach_to=plane)
doc.recompute()

panels = list(wing.WingPanels)
invalid = [o.Name for o in doc.Objects if "Invalid" in o.State]
ok = (
    len(panels) == 2
    and [len(p.Ribs) for p in panels] == [4, 3]
    and all(not p.Shape.isNull() for p in panels)
    and not invalid
)
print("panels=%d ribs=%s invalid=%s" % (len(panels), [len(p.Ribs) for p in panels], invalid), flush=True)
if not ok:
    print("FAILED", flush=True)
    sys.exit(1)
doc.saveAs(OUT)
print("saved %s" % OUT, flush=True)
print("ALL OK", flush=True)