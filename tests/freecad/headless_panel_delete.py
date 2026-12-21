"""Run with ``freecadcmd`` (a separate process: the crash this guards against
kills FreeCAD). Builds a wing panel, then removes it the way the GUI does:
view provider ``onDelete`` (= ``Proxy.prepareDelete``) first, ``removeObject``
second. Prints ``REMOVED OK`` on success. Before roadmap step 7.4, skipping ``prepareDelete`` made
FreeCAD 26.3 segfault (exit code 139); set ``SKIP_PREPARE=1`` to check that it no longer does.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui
import Part

if not hasattr(FreeCADGui, "addLanguagePath"):  # console session
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneRib.ribObject as RO
import airplanedesign.modules.airPlaneWing.wingObject as WO
import airplanedesign.modules.airPlaneWing.wpanelObject as PO
from airplanedesign.paths import PROFILE_DIR

PO.ViewProviderWingRib = lambda vobj: None  # no view objects in a console session
V = FreeCAD.Vector

doc = FreeCAD.newDocument("delete_check")
wing = doc.addObject("Part::FeaturePython", "Wing")
WO.Wing(wing, [])
root = doc.addObject("Part::FeaturePython", "WingRootRib")
RO.WingRib(root, os.path.join(PROFILE_DIR, "naca", "naca2412.dat"), False, 0, 200.0, 0, 0, 0, 0, 0, 0)


def sketch(name, a, b):
    s = doc.addObject("Sketcher::SketchObject", name)
    s.addGeometry(Part.LineSegment(V(*a), V(*b)), False)
    return s


path = sketch("WingPath", (0, 0, 0), (0, 500, 0))
le = sketch("WingLeadingEdge", (0, 0, 0), (20, 500, 0))
te = sketch("WingTrailingEdge", (200, 0, 0), (120, 500, 0))
wing.RootRib, wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch = root, path, le, te
doc.recompute()
panel = doc.addObject("Part::FeaturePython", "WingPanel0")
PO.WingPanel(panel, root, path, None, le, te, 200, 100, 100, 0, 0, items=2, segment=0)
wing.WingPanels = [panel]
doc.recompute()
assert len(panel.Ribs) == 2, "the panel should have its two ribs"

wing.WingPanels = []
if os.environ.get("SKIP_PREPARE") != "1":
    panel.Proxy.prepareDelete(panel)
sys.stdout.flush()
doc.removeObject(panel.Name)
print("REMOVED OK")
