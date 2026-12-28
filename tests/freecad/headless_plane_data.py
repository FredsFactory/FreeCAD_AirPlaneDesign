"""Run with ``freecadcmd`` (separate process). Roadmap step 8.0.5: the data of a ``Plane`` (decision in
``docs/DECISION_8.0.5_PLANE_DATA.md``: the type and the properties stay, the fuselage dimensions are reference values).

* every ``Plane`` of the example documents opens, recomputes, saves and reloads with the same type, fuselage dimensions,
  three-views file, wings and group;
* a plane saved without the four properties gets them back (0, 0, 0, empty);
* values typed in the task panel persist; a wing put in a frame stays in ``Wings``;
* ``describe_plane`` tells what a plane holds, read only, and refuses what is not a plane.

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

import airplanedesign.modules.airPlaneWing.wingFrame as WF
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign import automation as A
from airplanedesign.modules.airPlanePlane.planeObject import Plane

failures = []
PROPS = ("fuselageLength", "fuselageHeight", "fuselageWidth", "_3viewsFile", "Wings")


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def planes(doc):
    return [o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "Plane"]


def data(plane):
    return {"type": plane.TypeId, "length": float(plane.fuselageLength), "height": float(plane.fuselageHeight), "width": float(plane.fuselageWidth),
            "views": str(plane.getPropertyByName("_3viewsFile") or ""), "wings": [w.Name for w in plane.Wings], "group": [o.Name for o in plane.Group]}


def new_plane(doc, name="Plane"):
    """The way the command *Create a Plane* makes one."""
    a = doc.addObject("App::DocumentObjectGroupPython", name)
    a.Group = []
    Plane(a)
    return a


# ------------------------------------------------------------------------------------------ the examples
counted = 0
for name in sorted(os.listdir(os.path.join(ROOT, "examples"))):
    if not name.endswith(".FCStd"):
        continue
    doc = FreeCAD.openDocument(os.path.join(ROOT, "examples", name))
    found = planes(doc)
    if not found:
        FreeCAD.closeDocument(doc.Name)
        continue
    before = {p.Name: data(p) for p in found}
    doc.recompute()
    after_recompute = {p.Name: data(p) for p in found}
    copy = os.path.join(tempfile.mkdtemp(), "again.FCStd")
    doc.saveAs(copy)
    FreeCAD.closeDocument(doc.Name)
    again = FreeCAD.openDocument(copy)
    again.recompute()
    after_reload = {p.Name: data(p) for p in planes(again)}
    check("%s: the plane(s) open, recompute, save and reload with the same type, dimensions, views file, wings and group" % name,
          before == after_recompute == after_reload and all(d["type"] == "App::DocumentObjectGroupPython" for d in before.values()), (before, after_reload))
    for p in planes(again):
        described = A.describe_plane(p.Name, document=again.Name)
        d = data(p)
        check("%s / %s: describe_plane agrees with the document" % (name, p.Name),
              described["ok"] and [w["name"] for w in described["wings"]] == d["wings"] and described["group"] == d["group"]
              and described["fuselage"] == {"length": d["length"], "height": d["height"], "width": d["width"]} and described["three_views_file"] == d["views"], described)
        counted += 1
    FreeCAD.closeDocument(again.Name)
check("%d planes of the examples checked" % counted, counted >= 5, counted)

# ------------------------------------------------------------------------------------------ a new plane, typed values, a wing in a frame
doc = FreeCAD.newDocument("plane")
doc.UndoMode = 1
plane = new_plane(doc)
check("a new plane has the four properties and the wing list, at their defaults",
      all(p in plane.PropertiesList for p in PROPS) and data(plane)["length"] == 0 and data(plane)["views"] == "" and data(plane)["wings"] == [])
plane.fuselageLength, plane.fuselageHeight, plane.fuselageWidth = 1200.0, 150.0, 120.0  # what the task panel does
setattr(plane, "_3viewsFile", os.path.join(ROOT, "examples", "3-View-Hawker-Typhoon.jpg"))
wing = WB.buildWing(doc, [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 3}], profile="NACA 2412", name="Wing A", attach_to=plane, role="wing")
tail = WB.buildWing(doc, [{"span": 200, "root_chord": 150, "tip_chord": 90, "ribs": 2}], profile="NACA 0009", name="Fin", attach_to=plane, role="fin", frame=True)
doc.recompute()
check("a wing built in a frame stays in the Wings of the plane", [w.Label for w in plane.Wings] == ["Wing A", "Fin"] and WF.frameOf(tail) is not None, [w.Label for w in plane.Wings])
described = A.describe_plane(plane.Name, document="plane")
check("describe_plane: the wings with role, symmetry and frame",
      [(w["label"], w["role"], w["symmetric"], w["frame"] is not None) for w in described["wings"]] == [("Wing A", "wing", True, False), ("Fin", "fin", False, True)], described["wings"])
check("describe_plane: the reference dimensions and the views file",
      described["fuselage"] == {"length": 1200.0, "height": 150.0, "width": 120.0} and described["three_views_file"].endswith("3-View-Hawker-Typhoon.jpg"), described)
path = os.path.join(tempfile.mkdtemp(), "plane.FCStd")
doc.saveAs(path)
saved = data(plane)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(path)
doc.recompute()
check("typed values and the wings persist through save / reload", data(planes(doc)[0]) == saved and not [o.Name for o in doc.Objects if "Invalid" in o.State], (data(planes(doc)[0]), saved))

# ---- a plane saved before the properties existed
doc2 = FreeCAD.newDocument("oldplane")
old = new_plane(doc2)
for p in ("fuselageLength", "fuselageHeight", "fuselageWidth", "_3viewsFile"):
    old.removeProperty(p)
path2 = os.path.join(tempfile.mkdtemp(), "old.FCStd")
doc2.saveAs(path2)
FreeCAD.closeDocument(doc2.Name)
reopened = FreeCAD.openDocument(path2)
restored = planes(reopened)[0]
check("a plane saved without them gets the properties back: 0, 0, 0 and no views file",
      data(restored)["length"] == data(restored)["height"] == data(restored)["width"] == 0 and data(restored)["views"] == "", data(restored))
FreeCAD.closeDocument(reopened.Name)

# ---- refusals, and read only
wing = next(o for o in doc.Objects if WF.isWing(o))
for label, answer in (("a wing", A.describe_plane(wing.Name, document=doc.Name)), ("an unknown name", A.describe_plane("nope", document=doc.Name)),
                      ("a document that is not open", A.describe_plane("Plane", document="nope"))):
    check("describe_plane, %s: refused with a message" % label, answer["ok"] is False and answer["error"], answer)
before_group = data(planes(doc)[0])
A.describe_plane(planes(doc)[0].Name, document=doc.Name)
check("describe_plane writes nothing", data(planes(doc)[0]) == before_group and not [o.Name for o in doc.Objects if "Touched" in o.State])
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
