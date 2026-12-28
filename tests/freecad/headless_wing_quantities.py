"""Run with ``freecadcmd`` (separate process). Roadmap step 8.0.6: the planform quantities of a BUILT wing, read from its
ribs, against the analytic values of the rows it was built from; the facade function; nothing is written in the document.
Prints ``ALL OK``."""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign import automation as A
from airplanedesign.core.surface import surface_quantities
from airplanedesign.modules.airPlaneWing import wingQuantities as WQ

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


ROWS = [{"span": 600, "root_chord": 250, "tip_chord": 200, "ribs": 3}, {"span": 400, "tip_chord": 150, "ribs": 2}]
doc = FreeCAD.newDocument("q")
made = A.create_wing({"rows": ROWS, "profile": "NACA 2412"}, document="q")
wing = made["wing"]
got = A.wing_quantities(wing, document="q")
expected = surface_quantities([(0, 250), (600, 200), (1000, 150)])
check("the facade answers in JSON with the quantities", got["ok"] and set(expected) <= set(got["quantities"]), got)
q = got["quantities"]
check("area, span, taper, aspect ratio and MAC of the built wing are those of its rows",
      all(abs(q[k] - expected[k]) < 1e-6 * max(1.0, abs(expected[k])) for k in ("area", "span", "semi_span", "taper", "aspect_ratio", "mac", "mac_y", "mean_chord")),
      {k: (q[k], expected[k]) for k in expected if abs(q[k] - expected[k]) > 1e-6 * max(1.0, abs(expected[k])) and k != "symmetric"})
check("the area is the one the wizard shows (planformArea, now computed by the same core)", abs(q["area"] / 2 - WB.planformArea(ROWS)) < 1e-6, (q["area"], WB.planformArea(ROWS)))
check("the area is the sum of the trapezoids: 600 x (250 + 200) / 2 + 400 x (200 + 150) / 2", abs(q["area"] / 2 - (600 * 225 + 400 * 175)) < 1e-6, q["area"])
half = A.wing_quantities(wing, symmetric=False, document="q")["quantities"]
check("a half-surface: half the area and the span of the half", abs(half["area"] * 2 - q["area"]) < 1e-6 and abs(half["span"] - 1000) < 1e-9, half)

swept = WB.buildWing(doc, [{"span": 500, "root_chord": 200, "tip_chord": 100, "sweep": 80, "ribs": 2}], profile="NACA 2412", name="Swept")
doc.recompute()
qs = A.wing_quantities(swept.Name, document="q")["quantities"]
ref = surface_quantities([(0, 200, 0), (500, 100, 80)])
check("the sweep of the panel is read from the ribs: the leading edge of the MAC", abs(qs["mac_x_le"] - ref["mac_x_le"]) < 1e-6 and qs["mac_x_le"] > 0, (qs["mac_x_le"], ref["mac_x_le"]))

before = [(o.Name, tuple(o.PropertiesList)) for o in doc.Objects]
touched = [o.Name for o in doc.Objects if "Touched" in o.State]
A.wing_quantities(wing, document="q")
check("computing the quantities writes nothing and touches nothing", before == [(o.Name, tuple(o.PropertiesList)) for o in doc.Objects]
      and touched == [o.Name for o in doc.Objects if "Touched" in o.State])

panels = WQ.panelQuantities(doc.getObject(wing))
check("one line per panel: its span, its area (both sides) and its taper are those of its row",
      [(p["span"], p["area"], p["taper"]) for p in panels] == [(600.0, 600 * 450.0, 0.8), (400.0, 400 * 350.0, 0.75)], panels)
check("the panels add up to the wing: area and share", abs(sum(p["area"] for p in panels) - q["area"]) < 1e-6 and abs(sum(p["share"] for p in panels) - 1) < 1e-12, panels)
one_side = WQ.panelQuantities(doc.getObject(wing), symmetric=False)
check("for a half-surface the areas are those of one side", [p["area"] * 2 for p in one_side] == [p["area"] for p in panels], one_side)

wide = A.create_wing({"rows": [{"span": 600, "root_chord": 250, "tip_chord": 250, "ribs": 19}], "profile": "NACA 2412", "planform": "elliptic", "name": "Elliptic"}, document="q")
qe = A.wing_quantities(wide["wing"], symmetric=False, document="q")["quantities"]
exact = math.pi * 250 * 600 / 4
check("an elliptic planform with 21 ribs: half area within 0.5 percent of pi c0 s / 4 (%.3f %%)" % (100 * (qe["area"] / exact - 1)), abs(qe["area"] / exact - 1) < 5e-3, (qe["area"], exact))

V = FreeCAD.Vector


def projected_area(w):
    """Independent truth from the 3D ribs: the chord lines (leading edge to trailing edge) projected on XY."""
    seen = {r.Name: r for p in w.WingPanels for r in p.Ribs}
    ribs = sorted(seen.values(), key=lambda r: r.Placement.Base.y)
    wid = [abs(r.Placement.multVec(V(float(r.Chord), 0, 0)).x - r.Placement.Base.x) for r in ribs]
    return sum((b.Placement.Base.y - a.Placement.Base.y) * (wa + wb) / 2 for a, b, wa, wb in zip(ribs, ribs[1:], wid, wid[1:]))


for label, extra, tolerance in (("flat", {}, 1e-9), ("dihedral 100 mm (a height gained: Y does not change)", {"dihedral": 100}, 1e-9),
                                ("twist 3 degrees at the tip", {"twist": 3}, 1e-3), ("twist 10 degrees at the tip", {"twist": 10}, 5e-3),
                                ("dihedral 150 + twist 5 + sweep 40", {"dihedral": 150, "twist": 5, "sweep": 40}, 2e-3)):
    row = {"span": 500, "root_chord": 200, "tip_chord": 120, "ribs": 4, **extra}
    w = WB.buildWing(doc, [row], profile="NACA 2412", name="Dih")
    doc.recompute()
    area = A.wing_quantities(w.Name, symmetric=False, document="q")["quantities"]["area"]
    truth = projected_area(w)
    check("%s: the area is within %.2g of the strictly projected area of the 3D ribs (%.4f %%)" % (label, tolerance, 100 * (area / truth - 1)),
          abs(area / truth - 1) <= tolerance and area >= truth - 1e-6, (area, truth))

bad = A.wing_quantities("nope", document="q")
check("an unknown wing is refused with a message", bad["ok"] is False and bad["error"], bad)

old = FreeCAD.openDocument(os.path.join(ROOT, "examples", "Plane-example.FCStd"))
legacy = A.wing_quantities("Wing", document=old.Name)
check("a wing of an older format is refused with a message that says what to do", legacy["ok"] is False and "convert" in legacy["error"], legacy)
FreeCAD.closeDocument(old.Name)
ex = FreeCAD.openDocument(os.path.join(ROOT, "examples", "HawkerTempest.FCStd"))
real = A.wing_quantities("Wing", document=ex.Name)
check("HawkerTempest wing 1 (an older wing: its root is defined by the edge sketches, no rib there) is refused rather than given a wrong area",
      real["ok"] is False and "root" in real["error"], real)
fin = A.wing_quantities("Wing001", document=ex.Name)
check("HawkerTempest wing 2 (built along another axis: ribs all at Y = 0) is refused with a message that names the frame of 8.0.1b",
      fin["ok"] is False and "8.0.1b" in fin["error"], fin)
FreeCAD.closeDocument(ex.Name)
FreeCAD.closeDocument("q")
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
