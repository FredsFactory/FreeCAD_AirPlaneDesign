"""Abnormal data must be refused with a message, not with a crash deeper in the code, in ``freecadcmd``: a hull curve without edge, an empty sketch to continue, and
structure elements asked for a wing that has no root rib (nothing must be left in the document).

    freecadcmd tests/freecad/headless_degenerate_inputs.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import Part

import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
import airplanedesign.modules.airPlaneWing.wpanelCommand as PC
from airplanedesign.modules.airPlaneWing.wpanelObject import WingPanel

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def refused(name, expected, words, call):
    """``call`` raises ``expected`` with ``words`` in its message."""
    try:
        call()
    except Exception as exc:  # noqa: BLE001 - what is raised is what is checked
        check(name, isinstance(exc, expected) and words in str(exc), repr(exc))
    else:
        check(name, False, "nothing raised")


try:
    doc = FreeCAD.newDocument("degenerate_inputs")
    refused("a curve without edge cannot be extended", ValueError, "no edge",
            lambda: WingPanel._extendedPoint(Part.Shape(), FreeCAD.Vector(0, 10, 0), FreeCAD.Vector(0, 1, 0)))
    sketch = doc.addObject("Sketcher::SketchObject", "Empty")
    refused("an empty sketch cannot be continued", PC.PanelError, "empty", lambda: PC._chainEnd(sketch, FreeCAD.Vector()))

    wing = WB.buildWing(doc, [{"span": 300, "root_chord": 200, "tip_chord": 150, "ribs": 2}], profile="NACA 2412")
    doc.recompute()
    wing.RootRib = None
    wing.WingPanels = []
    before = [o.Name for o in doc.Objects]
    for label, add in (("spar", ST.addSpar), ("wing key", ST.addKey), ("comb", ST.addComb), ("lightening", ST.addLightening)):
        refused("a %s on a wing without root rib is refused with a message" % label, ValueError, "no root rib", lambda: add(wing))
        left = [o.Name for o in doc.Objects if o.Name not in before]
        check("... and no object is left in the document (%s)" % label, not left, left)
        for name in left:
            doc.removeObject(name)
    FreeCAD.closeDocument(doc.Name)
except Exception:  # noqa: BLE001 - freecadcmd returns 0 after an uncaught exception
    traceback.print_exc()
    failures.append("exception")

print("DEGENERATE INPUTS DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
