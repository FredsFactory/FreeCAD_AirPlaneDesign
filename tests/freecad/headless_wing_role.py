"""Run with ``freecadcmd`` (separate process). Roadmap step 8.0.1a: the role of a lifting surface.

* ``Wing.Role`` is *wing*, *stabiliser* or *fin*; a new wing is a *wing*; ``buildWing(role=...)`` and the facade set it;
* a document saved before the property gets it back, as *wing* (the migration): nothing else changes;
* the role does not change the geometry: the example documents give the same shapes with and without the property;
* save / reload, undo, a wrong role is refused before the document is touched.

Prints ``ALL OK``."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneWing.wingObject as WO
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign import automation as A

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


ROWS = [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}]


def snapshot(doc):
    out = {}
    for o in doc.Objects:
        if o.isDerivedFrom("Part::Feature") and not o.Shape.isNull():
            b = o.Shape.BoundBox
            out[o.Name] = [round(v, 4) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)] + [round(o.Shape.Volume, 3) if o.Shape.Solids else None]
    return out


def roles_of(doc):
    return sorted(str(o.Role) for o in doc.Objects if "WingPanels" in o.PropertiesList and "Role" in o.PropertiesList)


check("the roles are wing, stabiliser, fin", WO.ROLES == ("wing", "stabiliser", "fin"), WO.ROLES)
doc = FreeCAD.newDocument("role")
doc.UndoMode = 1
wing = WB.buildWing(doc, ROWS, profile="NACA 2412")
doc.recompute()
check("a new wing is a wing", wing.Role == "wing" and wing.getEnumerationsOfProperty("Role") == list(WO.ROLES), wing.Role)

for role in ("stabiliser", "fin"):
    made = WB.buildWing(doc, ROWS, profile="NACA 2412", role=role)
    check("buildWing(role=%r) names the surface" % role, made.Role == role)
objects = len(doc.Objects)
try:
    WB.buildWing(doc, ROWS, profile="NACA 2412", role="canard")
    refused = False
except WB.WizardError:
    refused = True
check("a wrong role is refused before the document is touched", refused and len(doc.Objects) == objects, (refused, len(doc.Objects), objects))

# ---- the role does not change the geometry
before = snapshot(doc)
done = A.set_wing_role(wing.Name, "fin", document="role")
doc.recompute()
check("the facade names the wing a fin (one undo step)", done["ok"] and wing.Role == "fin" and doc.UndoNames[0] == "Wing role", (done, doc.UndoNames))
check("the geometry is exactly the same with another role", snapshot(doc) == before)
doc.undo()
doc.recompute()
check("one undo gives the role back", wing.Role == "wing")
for label, answer in (("an unknown role", A.set_wing_role(wing.Name, "canard", document="role")), ("an unknown wing", A.set_wing_role("nope", "fin", document="role"))):
    check("%s: refused with a message" % label, answer["ok"] is False and answer["error"] and wing.Role == "wing", answer)
made_json = A.create_wing({"rows": ROWS, "profile": "NACA 2412", "role": "stabiliser"}, document="role")
check("create_wing and list_panels carry the role",
      made_json["ok"] and made_json["role"] == "stabiliser" and A.list_panels(made_json["wing"], document="role")["role"] == "stabiliser", made_json)
check("create_wing refuses a wrong role", A.create_wing({"rows": ROWS, "role": "canard"}, document="role")["ok"] is False)

# ---- save / reload
wing.Role = "stabiliser"
expected = roles_of(doc)
path = os.path.join(tempfile.mkdtemp(), "role.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
again = FreeCAD.openDocument(path)
again.recompute()
check("save / reload keeps the roles of the four wings", expected == ["fin", "stabiliser", "stabiliser", "stabiliser"] and roles_of(again) == expected, (expected, roles_of(again)))
FreeCAD.closeDocument(again.Name)

# ---- an old document: no property
doc = FreeCAD.newDocument("old")
wing = WB.buildWing(doc, ROWS, profile="NACA 2412")
doc.recompute()
ref = snapshot(doc)
wing.removeProperty("Role")  # a document saved before 8.0.1a
path = os.path.join(tempfile.mkdtemp(), "old.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
old = FreeCAD.openDocument(path)
old.recompute()
w = next(o for o in old.Objects if "WingPanels" in o.PropertiesList)
check("an old document gets the role back: a wing", "Role" in w.PropertiesList and w.Role == "wing", w.PropertiesList)
check("and its geometry is exactly the same", snapshot(old) == ref)
FreeCAD.closeDocument(old.Name)

# ---- the examples: with and without the property
real = WO.Wing.__dict__["_addRole"]  # the raw staticmethod: reading it through the class would unwrap it


def open_all(patched):
    WO.Wing._addRole = staticmethod(lambda obj, role="wing": None) if patched else real
    out = {}
    for name in sorted(os.listdir(os.path.join(ROOT, "examples"))):
        if name.endswith(".FCStd"):
            d = FreeCAD.openDocument(os.path.join(ROOT, "examples", name))
            d.recompute()
            out[name] = (snapshot(d), sorted(o.Name for o in d.Objects if "Invalid" in o.State), len(d.Objects), roles_of(d))
            FreeCAD.closeDocument(d.Name)
    return out


try:
    without = open_all(True)
    with_role = open_all(False)
finally:
    WO.Wing._addRole = real
check("%d example documents: identical shapes, invalid lists and object counts with and without the property" % len(with_role),
      all(without[k][:3] == with_role[k][:3] for k in with_role), [k for k in with_role if without[k][:3] != with_role[k][:3]])
NEW = "Tail-example.FCStd"  # built after 8.0.1a: it stores its roles (a fin, a stabiliser, a wing), it is not an older document
old_docs = {k: v for k, v in with_role.items() if k not in (NEW, "LightenedWing.FCStd")}  # built after this step: not older documents either
check("every wing of the older examples is a wing, and the old code path had none", sum(len(v[3]) for v in old_docs.values()) >= 7
      and all(set(v[3]) == {"wing"} for v in old_docs.values() if v[3]) and all(without[k][3] == [] for k in old_docs),
      {k: (v[3], without[k][3]) for k, v in old_docs.items()})
check("the tail example keeps the roles it was saved with, with or without the migration", with_role[NEW][3] == ["fin", "stabiliser", "wing"] and without[NEW][3] == ["fin", "stabiliser", "wing"], with_role[NEW][3])

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
