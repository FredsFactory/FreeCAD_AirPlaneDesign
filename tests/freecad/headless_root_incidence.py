"""Run with ``freecadcmd`` (separate process). Roadmap step 8.0.3: the incidence of the root rib of a wing.

* ``RootIncidence`` on the first panel sets the angle of the root rib (nose up, degrees); the ribs between the root and
  the tip rib interpolate from it to ``TipTwist``; the next panels are untouched (their root is the previous tip);
* 0 gives exactly the wing without it; undo / redo, save / reload and an old document (no property) are right;
* splitting or merging the first panel keeps the angle of every station (and a split of a twisted panel no longer
  loses its twist);
* the facade function ``set_root_incidence``.

Prints ``ALL OK``."""
import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneWing.panelSplit as PS
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign import automation as A

V = FreeCAD.Vector
failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def pitch(rib):
    """Angle of the chord line of the rib, degrees, nose up positive (the convention of ``TipTwist``)."""
    te = rib.Placement.Rotation.multVec(V(1, 0, 0))
    return -math.degrees(math.atan2(te.z, te.x))


def angles(wing):
    seen = {r.Name: r for p in wing.WingPanels for r in p.Ribs}
    return [round(pitch(r), 6) + 0.0 for r in sorted(seen.values(), key=lambda r: r.Placement.Base.y)]


def near(a, b, tol=1e-4):
    return len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


ROWS = [{"span": 400, "root_chord": 250, "tip_chord": 200, "twist": 4, "ribs": 3}, {"span": 400, "tip_chord": 150, "twist": 6, "ribs": 3}]


def fresh(name):
    doc = FreeCAD.newDocument(name)
    doc.UndoMode = 1
    wing = WB.buildWing(doc, ROWS, profile="NACA 2412")
    doc.recompute()
    return doc, wing


doc, wing = fresh("inc")
first, second = wing.WingPanels
base = angles(wing)
check("no incidence: the angles are those of the tip twists alone (0, then 1 degree per 100 mm up to 4, then 6 at the tip)",
      near(base, [0, 1, 2, 3, 4, 4.5, 5, 5.5, 6]), base)
check("every panel has the property, at 0", all("RootIncidence" in p.PropertiesList and float(p.RootIncidence) == 0 for p in wing.WingPanels))

doc.openTransaction("incidence")
first.RootIncidence = 3
doc.commitTransaction()
doc.recompute()
inc = angles(wing)
check("incidence 3 degrees: the root rib is at 3, the tip rib of the panel still at its TipTwist (4)", abs(inc[0] - 3) < 1e-4 and abs(inc[4] - 4) < 1e-4, inc)
check("the ribs between interpolate linearly from 3 to 4", near(inc[:5], [3, 3.25, 3.5, 3.75, 4]), inc[:5])
check("the next panel is untouched (it starts from the tip twist of the first)", near(inc[4:], base[4:]), inc[4:])
check("nothing invalid", not invalid(doc), invalid(doc))
doc.undo()
doc.recompute()
check("one undo restores the wing without incidence", near(angles(wing), base) and float(first.RootIncidence) == 0, angles(wing))
doc.redo()
doc.recompute()
check("one redo gives the incidence back", near(angles(wing), inc) and abs(float(first.RootIncidence) - 3) < 1e-9)

first.RootIncidence = -2
doc.recompute()
check("a negative incidence (nose down) is allowed", abs(angles(wing)[0] + 2) < 1e-4, angles(wing)[0])
second.RootIncidence = 9
doc.recompute()
check("an incidence typed on a panel that is not the first is ignored (the junction rib has one angle)", near(angles(wing)[4:], base[4:]), angles(wing)[4:])
second.RootIncidence = 0
first.RootIncidence = 3
doc.recompute()

# ---- save / reload, and an old document without the property
path = os.path.join(tempfile.mkdtemp(), "inc.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
again = FreeCAD.openDocument(path)
again.recompute()
w2 = next(o for o in again.Objects if "WingPanels" in o.PropertiesList)
check("save / reload: incidence and angles are kept, nothing invalid", near(angles(w2), inc) and abs(float(w2.WingPanels[0].RootIncidence) - 3) < 1e-9 and not invalid(again))
FreeCAD.closeDocument(again.Name)

doc, wing = fresh("old")
for p in wing.WingPanels:
    p.removeProperty("RootIncidence")  # a document saved before 8.0.3
path = os.path.join(tempfile.mkdtemp(), "old.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
old = FreeCAD.openDocument(path)
old.recompute()
w3 = next(o for o in old.Objects if "WingPanels" in o.PropertiesList)
check("an old document gets the property back, at 0, and keeps its angles exactly", all("RootIncidence" in p.PropertiesList for p in w3.WingPanels) and near(angles(w3), base), angles(w3))
FreeCAD.closeDocument(old.Name)

# ---- splitting the first panel
doc, wing = fresh("split")
wing.WingPanels[0].RootIncidence = 2
doc.recompute()
before = angles(wing)
PS.splitPanel(wing.WingPanels[0], 0.5)
doc.recompute()
after = angles(wing)
check("splitting the first panel keeps the angle of every station (it used to drop the twist of the root half)", near(after, before) and not invalid(doc), (before, after))
check("the new first panel holds the incidence, the old one starts from the junction twist",
      abs(float(wing.WingPanels[0].RootIncidence) - 2) < 1e-9 and float(wing.WingPanels[1].RootIncidence) == 0, [float(p.RootIncidence) for p in wing.WingPanels])

# ---- merging the first panel into the next
panel = wing.WingPanels[0]
PS.mergePanelIntoNext(panel)
doc.removeObject(panel.Name)
doc.recompute()
check("merging the first panel: the next one becomes the first and keeps the incidence at the root", abs(float(wing.WingPanels[0].RootIncidence) - 2) < 1e-9
      and abs(angles(wing)[0] - 2) < 1e-4 and not invalid(doc), (angles(wing), [float(p.RootIncidence) for p in wing.WingPanels]))
FreeCAD.closeDocument(doc.Name)

# ---- facade
doc, wing = fresh("facade")
done = A.set_root_incidence(wing.Name, 1.5, document="facade")
check("the facade sets the incidence of the wing in one undo step", done["ok"] and abs(angles(wing)[0] - 1.5) < 1e-4 and not done["invalid"], done)
doc.undo()
doc.recompute()
check("one undo of the facade call", abs(angles(wing)[0]) < 1e-4, angles(wing)[0])
for label, answer in (("an unknown wing", A.set_root_incidence("nope", 1.0, document="facade")),
                      ("an absurd angle", A.set_root_incidence(wing.Name, 120.0, document="facade")),
                      ("not a number", A.set_root_incidence(wing.Name, "up", document="facade"))):
    check("%s: refused with a message" % label, answer["ok"] is False and answer["error"], answer)
check("a refused request changes nothing", abs(angles(wing)[0]) < 1e-4)
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
