"""Run with ``freecadcmd`` (separate process): a wing panel must survive degenerate ribs and a root rib without
``RibProfil``. One scenario per run (``SCENARIO`` environment variable), because a failure here can be a native
crash (SIGSEGV in ``BRepFill_CompatibleWires``) that takes the whole process down.

* ``profile``: the root rib has a NACA code and an empty ``RibProfil``; rebuilding the ribs (a change of ``Items``)
  must give ribs that all have a profile and a valid shape (the child rib must be given ``NacaProfil``, not only
  ``RibProfil``);
* ``loft``: ``makeSurfaceSolid`` must drop null / coincident sections and refuse to loft under two valid ones.

Prints ``ALL OK``."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui
import Part

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign.modules.airPlaneWing.panelGeometry import makeSurfaceSolid

SCENARIO = os.environ.get("SCENARIO", "profile")
failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def panels_of(wing):
    return list(wing.WingPanels)


def rib_problems(panel):
    """What is wrong with the ribs of a panel: no profile, null shape, invalid state."""
    problems = []
    for rib in panel.Ribs:
        if not (str(rib.RibProfil).strip() or str(rib.NacaProfil).strip()):
            problems.append("%s: no RibProfil and no NacaProfil" % rib.Name)
        if rib.Shape.isNull() or not rib.Shape.Edges:
            problems.append("%s: empty shape" % rib.Name)
        if "Invalid" in rib.State:
            problems.append("%s: invalid" % rib.Name)
    return problems


def scenario_profile():
    doc = FreeCAD.newDocument("degenerate_profile")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    panel = panels_of(wing)[0]
    check("setup: the panel starts with valid ribs", not rib_problems(panel), rib_problems(panel))

    root = panel.Base
    check("setup: the root rib carries a NACA code", bool(str(root.NacaProfil).strip()), root.NacaProfil)
    root.RibProfil = ""  # a root made by a script: only the NACA code is given
    doc.recompute()

    panel.Items = int(panel.Items) + 1  # rebuilds every rib from the root
    doc.recompute()
    check("the ribs were rebuilt", len(panel.Ribs) >= 4, len(panel.Ribs))
    problems = rib_problems(panel)
    check("every rebuilt rib has a profile and a valid shape (the NACA code is forwarded)", not problems, problems)
    check("the panel has a shape", not panel.Shape.isNull() and panel.Shape.Area > 0, panel.Shape.isNull())


def scenario_loft():
    doc = FreeCAD.newDocument("degenerate_loft")
    wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}], profile="NACA 2412")
    doc.recompute()
    ribs = [r.Shape for r in panels_of(wing)[0].Ribs]
    good = makeSurfaceSolid(ribs, False)
    check("setup: the normal loft gives a shape", good is not None and not good.isNull(), good)
    area = good.Area

    with_null = makeSurfaceSolid([ribs[0], Part.Shape()] + ribs[1:], False)
    check("a null section is dropped, not lofted", with_null is not None and abs(with_null.Area - area) < 1e-6 * max(area, 1), with_null)

    twice = makeSurfaceSolid([ribs[0], ribs[0].copy()], False)  # two coincident sections: the loft collapses
    check("two coincident sections: refused (None or empty), no crash", twice is None or twice.isNull() or twice.Area < 1e-6, twice)
    alone = makeSurfaceSolid([ribs[0]], False)
    check("a single section: refused (None or empty), no crash", alone is None or alone.isNull() or alone.Area < 1e-6, alone)


SCENARIOS = {"profile": scenario_profile, "loft": scenario_loft}
try:
    SCENARIOS[SCENARIO]()
except Exception as error:  # an exception is a failure, not a pass
    import traceback

    traceback.print_exc()
    check("scenario %s ran to the end" % SCENARIO, False, repr(error))

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
