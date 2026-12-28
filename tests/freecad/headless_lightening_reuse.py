"""A lightening is made again only when something it depends on changes, in ``freecadcmd``: a change of an element of the list redoes that element and what is after it, not
what is before; a spar, which every lightening keeps its margin to, redoes them all.

    freecadcmd tests/freecad/headless_lightening_reuse.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD

import airplanedesign.modules.airPlaneStructure.ribLightening as RL
import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
import airplanedesign.modules.airPlaneWing.wpanelObject as PO

WB.DEFAULT_RIB_THICKNESS = PO.DEFAULT_RIB_THICKNESS = 0.0
failures = []
made = []  # the name of the element, each time the holes of a rib are really computed
_holes = RL.WingLightening.holes


def counted(self, obj, rib, face, obstacles=()):
    made.append(obj.Name)
    return _holes(self, obj, rib, face, obstacles)


RL.WingLightening.holes = counted


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


try:
    doc = FreeCAD.newDocument("lightening_reuse")
    wing = WB.buildWing(doc, [{"span": 600, "root_chord": 250, "tip_chord": 200, "ribs": 2}], profile="NACA 2412")
    doc.recompute()
    spar = ST.addSpar(wing, kind="strip", start_chord=30.0, end_chord=30.0, width=3.0, height=20.0)
    front = ST.addLightening(wing, chord_from=0.0, chord_to=40.0, count=1)
    rear = ST.addLightening(wing, chord_from=45.0, chord_to=85.0, count=1)
    doc.recompute()
    ribs = list(dict.fromkeys(r for p in wing.WingPanels for r in p.Ribs))

    def areas():
        return [r.Shape.Area for r in ribs]

    def recompute():
        del made[:]
        doc.recompute()
        return made.count(front.Name), made.count(rear.Name)

    start = areas()
    for r in ribs:
        r.touch()
    n = recompute()
    check("nothing changed: no hole is computed again, the ribs are the same", n == (0, 0) and areas() == start, n)
    rear.MinMaterial = 6.0
    n = recompute()
    check("the last element changes: only its holes are computed again", n[0] == 0 and n[1] > 0, n)
    check("... and the ribs keep more material", all(a > b for a, b in zip(areas(), start)), (start, areas()))
    rear.MinMaterial = 3.0
    recompute()
    check("back to the first value: the same ribs", all(abs(a - b) < 1e-6 for a, b in zip(areas(), start)), (start, areas()))
    front.MinMaterial = 6.0
    n = recompute()
    check("an element before changes: it and the ones after it are computed again", n[0] > 0 and n[1] > 0, n)
    spar.Width = 5.0
    n = recompute()
    check("the spar changes: every lightening is computed again", n[0] > 0 and n[1] > 0, n)
    reused = areas()
    RL._LAST.clear()
    for r in ribs:
        r.touch()
    recompute()
    check("the ribs are those of a computation from nothing", all(abs(a - b) < 1e-6 for a, b in zip(areas(), reused)), (reused, areas()))
    FreeCAD.closeDocument(doc.Name)
except Exception:  # noqa: BLE001 - freecadcmd returns 0 after an uncaught exception
    traceback.print_exc()
    failures.append("exception")

print("LIGHTENING REUSE DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
