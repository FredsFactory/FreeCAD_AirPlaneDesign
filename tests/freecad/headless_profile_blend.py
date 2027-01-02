"""Run with ``freecadcmd`` (separate process). Roadmap step 7.5: the ribs between the root rib and the
tip rib of a panel take a profile blended between theirs.

* equal profiles at both ends: nothing changes (the ribs keep exactly the profile of the panel);
* a different profile on the tip rib: the ribs between follow it, the camber of each one is the
  weighted mean (NACA 2412 -> 4412: 2 % -> 4 %), the thickness stays 12 %;
* editing the root or the tip rib reshapes the ribs between at the next recompute; giving both ends the
  same airfoil again brings the exact profile back, also for a ``.dat`` file (no stale coordinates);
* save / reload keeps the links; chained panels blend between their own ends; ``Distribution``
  drives the fraction.

Prints ``ALL OK`` at the end."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):  # console session
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneRib.ribProfile as RP
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign.core import blend

failures = []
ROWS = [
    {"span": 600, "root_chord": 250, "tip_chord": 200, "ribs": 3},
    {"span": 400, "tip_chord": 150, "ribs": 1},
]
DAT = os.path.join(ROOT, "freecad", "AirPlaneDesign", "wingribprofil")


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def new_wing(profile="NACA 2412", rows=ROWS):
    doc = FreeCAD.newDocument("b%d" % len(FreeCAD.listDocuments()))
    wing = WB.buildWing(doc, rows, profile=profile)
    doc.recompute()
    return doc, wing


def points(rib):
    return [(v.x, v.z) for v in rib.Coordinates]


def camber_thickness(rib):
    pts = points(rib)
    upper, lower = blend._split(pts)
    return (max((z + blend._z_at(lower, x)) / 2 for x, z in upper), max(z - blend._z_at(lower, x) for x, z in upper))


def set_profile(rib, **changes):
    spec = RP.specOfRib(rib)
    spec.update(changes)
    RP.apply(rib, spec, "rib", chord=False)


def inner(panel):
    return list(panel.Ribs[1:-1])


def settled(doc):
    return not [o.Name for o in doc.Objects if "Invalid" in o.State or "Touched" in o.State]


# ---- 1. equal profiles: nothing changes ----------------------------------------------------------
doc, wing = new_wing()
p0, p1 = wing.WingPanels
mid = inner(p0)
check("panel 0 has 3 intermediate ribs, panel 1 has 1", len(mid) == 3 and len(inner(p1)) == 1, (len(mid), len(inner(p1))))
check("every intermediate rib is linked to the root and the tip rib of its panel, at its station",
      all(r.BlendRoot is p0.Ribs[0] and r.BlendTip is p0.Ribs[-1] for r in mid)
      and [round(r.BlendFraction, 6) for r in mid] == [round(p0.Proxy._ribFraction(p0, i), 6) for i in (1, 2, 3)],
      [(r.BlendRoot and r.BlendRoot.Name, r.BlendFraction) for r in mid])
check("same profile at both ends: the ribs keep exactly the profile of the panel and are not marked blended",
      all(not r.Blended and blend.same_profile(points(r), points(p0.Ribs[0])) for r in mid), [r.Blended for r in mid])
check("nothing invalid or touched after the first recompute", settled(doc))
volume_equal = round(p0.Shape.Volume, 3)

# ---- 2. a different profile on the tip rib ----------------------------------------------------
tip = p0.Ribs[-1]
set_profile(tip, naca="4412")
doc.recompute()
camber_root, thickness_root = camber_thickness(p0.Ribs[0])
camber_tip, thickness_tip = camber_thickness(tip)
check("the tip rib is NACA 4412 now (4 % camber) and the root rib is still 2412 (2 %)",
      abs(camber_root - 0.02) < 2e-3 and abs(camber_tip - 0.04) < 2e-3, (camber_root, camber_tip))
expected = [camber_root + r.BlendFraction * (camber_tip - camber_root) for r in mid]
got = [camber_thickness(r)[0] for r in mid]
check("the camber of each rib between is the weighted mean of the two ends (2 % -> 4 %)",
      all(abs(g - e) < 2.5e-3 for g, e in zip(got, expected)) and got == sorted(got), (got, expected))
check("their thickness stays 12 % and they are marked blended",
      all(abs(camber_thickness(r)[1] - 0.12) < 3e-3 and r.Blended for r in mid), [(camber_thickness(r)[1], r.Blended) for r in mid])
check("the panel is a valid solid and nothing is invalid or touched", p0.Shape.isValid() and settled(doc), p0.State)

# ---- 3. editing the root rib reshapes the ribs between ----------------------------------------------
before = got
set_profile(p0.Ribs[0], naca="0012")
doc.recompute()
after = [camber_thickness(r)[0] for r in mid]
check("editing the root rib (now symmetric) reshapes the ribs between at the next recompute (less camber everywhere)",
      all(a < b - 1e-3 for a, b in zip(after, before)) and abs(camber_thickness(p0.Ribs[0])[0]) < 2e-3, (before, after))

# ---- 4. the same airfoil at both ends brings the exact profile back ----------------------------------------
set_profile(p0.Ribs[0], naca="2412")
set_profile(tip, naca="2412")
doc.recompute()
check("root and tip are 2412 again: the ribs between have exactly that profile and are not blended any more",
      all(not r.Blended and blend.same_profile(points(r), points(p0.Ribs[0])) for r in mid), [r.Blended for r in mid])
check("and the panel has its original volume again", abs(round(p0.Shape.Volume, 3) - volume_equal) < 1e-3, (p0.Shape.Volume, volume_equal))
FreeCAD.closeDocument(doc.Name)

# ---- 5. a .dat profile: no stale coordinates ------------------------------------------------------------
doc, wing = new_wing(profile=os.path.join(DAT, "e205.dat"))
p0 = wing.WingPanels[0]
mid = inner(p0)
original = [points(r) for r in mid]
set_profile(p0.Ribs[-1], source="dat", dat=os.path.join(DAT, "e207.dat"))
doc.recompute()
check(".dat ribs: a different airfoil at the tip blends the ribs between (not the same coordinates as the root any more)",
      all(r.Blended and not blend.same_profile(points(r), points(p0.Ribs[0])) for r in mid), [r.Blended for r in mid])
set_profile(p0.Ribs[-1], source="dat", dat=os.path.join(DAT, "e205.dat"))
doc.recompute()
check(".dat ribs: the same airfoil again, the ribs between read it again (no stale blended coordinates)",
      all(not r.Blended and blend.same_profile(points(r), original[i]) for i, r in enumerate(mid)),
      [(r.Blended, blend.same_profile(points(r), original[i])) for i, r in enumerate(mid)])
FreeCAD.closeDocument(doc.Name)

# ---- 6. save / reload, chained panels, distribution ----------------------------------------------------------
doc, wing = new_wing()
p0, p1 = wing.WingPanels
set_profile(p1.Ribs[-1], naca="4412")  # the tip of the wing only: panel 1 blends between 2412 (junction) and 4412
doc.recompute()
mid1 = inner(p1)
check("a chained panel blends between its own two ends (the junction rib and the wing tip), not the root of the wing",
      all(r.BlendRoot is p1.Ribs[0] and r.BlendTip is p1.Ribs[-1] and r.Blended for r in mid1)
      and all(not r.Blended for r in inner(p0)), [(r.BlendRoot.Name, r.BlendTip.Name, r.Blended) for r in mid1])
saved = [points(r) for r in mid1]
path = os.path.join(tempfile.mkdtemp(), "blend.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
again = FreeCAD.openDocument(path)
again.recompute()
w2 = [o for o in again.Objects if "WingPanels" in o.PropertiesList][0]
mid2 = inner(w2.WingPanels[1])
check("save / reload: the links are back and the blended profiles are identical, nothing invalid or touched",
      all(r.BlendRoot is not None and r.BlendTip is not None and r.Blended for r in mid2)
      and all(blend.same_profile(points(r), saved[i], 1e-9) for i, r in enumerate(mid2)) and settled(again),
      [(r.BlendRoot, r.Blended) for r in mid2])
panel = w2.WingPanels[0]
panel.Distribution = "parabolic"
again.recompute()
check("the fraction follows the panel's Distribution",
      all(abs(float(r.BlendFraction) - round(panel.Proxy._ribFraction(panel, i), 9)) < 1e-6 for i, r in enumerate(panel.Ribs) if 0 < i < len(panel.Ribs) - 1),
      [(r.BlendFraction, panel.Proxy._ribFraction(panel, i)) for i, r in enumerate(panel.Ribs)])
FreeCAD.closeDocument(again.Name)

# ---- 7. deleting what the blended ribs point at ---------------------------------------------------------
THREE = [
    {"span": 300, "root_chord": 250, "tip_chord": 200, "ribs": 2},
    {"span": 300, "tip_chord": 150, "ribs": 2},
    {"span": 200, "tip_chord": 100, "ribs": 1},
]


def blended_wing():
    doc, wing = new_wing(rows=THREE)
    set_profile(wing.WingPanels[1].Ribs[-1], naca="4412")  # the tip of panel 1 differs: its ribs between are blended
    doc.recompute()
    return doc, wing


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def remove(doc, panel):
    ok = panel.Proxy.prepareRemoval(panel)
    if ok:
        doc.removeObject(panel.Name)
        doc.recompute()
    return ok


doc, wing = blended_wing()
check("the setup has blended ribs", any(r.Blended for r in inner(wing.WingPanels[1])), [r.Blended for r in inner(wing.WingPanels[1])])
remove(doc, wing.WingPanels[1])  # the panel whose ribs are blended, merged into the next one
check("merging away a panel whose ribs are blended: 2 panels, nothing invalid, no orphan rib",
      len(wing.WingPanels) == 2 and not invalid(doc)
      and not [o.Name for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib"
               and o.Name not in {r.Name for p in wing.WingPanels for r in p.Ribs} | {wing.RootRib.Name}],
      (len(wing.WingPanels), invalid(doc)))
FreeCAD.closeDocument(doc.Name)

doc, wing = blended_wing()
remove(doc, wing.WingPanels[0])  # the panel BEFORE the blended one: its tip rib is the root rib of the blended panel
check("merging away the panel before a blended one: the blend now starts from the wing root rib, nothing invalid",
      len(wing.WingPanels) == 2 and not invalid(doc) and all(r.BlendRoot is wing.WingPanels[0].Ribs[0] for r in inner(wing.WingPanels[0])),
      (invalid(doc), [r.BlendRoot.Name if r.BlendRoot else None for r in inner(wing.WingPanels[0])]))
FreeCAD.closeDocument(doc.Name)

doc, wing = blended_wing()
remove(doc, wing.WingPanels[2])  # the tip panel
check("removing the tip panel of a wing with blended ribs: nothing invalid", len(wing.WingPanels) == 2 and not invalid(doc), invalid(doc))
doc.removeObject(wing.WingPanels[1].Ribs[-1].Name)  # a rib the blended ribs point at, deleted by hand
raised = None
try:
    doc.recompute()
except Exception as exc:  # noqa: BLE001
    raised = exc
check("deleting by hand the tip rib the blended ribs point at: recompute does not raise", raised is None, raised)
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
