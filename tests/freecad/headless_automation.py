"""Run with ``freecadcmd`` (separate process). Roadmap step 7.10: the automation facade works on real documents,
returns JSON, and a wrong request is an ``{"ok": False}`` answer, not an exception or a half applied change.
Prints ``ALL OK``."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD

from airplanedesign import automation as A

failures = []

# these checks are about the geometry of FLAT ribs: the default thickness of 3 mm of a new panel (0.8.4b) is not what they measure
import airplanedesign.modules.airPlaneWing.wizardBuild as _WB_flat
import airplanedesign.modules.airPlaneWing.wpanelObject as _PO_flat

_WB_flat.DEFAULT_RIB_THICKNESS = _PO_flat.DEFAULT_RIB_THICKNESS = 0.0


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def jsonable(x):
    try:
        json.dumps(x)
        return True
    except TypeError:
        return False


ROWS = [{"span": 600, "root_chord": 250, "tip_chord": 200, "ribs": 3}, {"span": 400, "tip_chord": 150, "ribs": 1}]
doc = FreeCAD.newDocument("auto")
doc.UndoMode = 1
made = A.create_wing({"rows": ROWS, "profile": "NACA 2412"}, document="auto")
check("create_wing builds the wing and answers in JSON", made["ok"] and made["document"] == "auto" and len(made["panels"]) == 2 and not made["invalid"] and jsonable(made), made)
wing = made["wing"]

listed = A.list_panels(wing, document="auto")
ribs0 = listed["panels"][0]["ribs"]
check("list_panels gives the ribs of each panel (5, then 3: the junction rib is shared), with chord and thickness", listed["ok"] and [len(p["ribs"]) for p in listed["panels"]] == [5, 3]
      and abs(ribs0[0]["chord"] - 250) < 1e-6 and jsonable(listed), [len(p["ribs"]) for p in listed["panels"]])

target = ribs0[2]["name"]
done = A.set_rib_thickness(target, 2.5, "rib", document="auto")
after = A.list_panels(wing, document="auto")["panels"][0]["ribs"]
check("set_rib_thickness (scope rib) changes that rib only", done["ok"] and done["changed"] == [target]
      and abs(after[2]["thickness"] - 2.5) < 1e-9 and all(abs(r["thickness"]) < 1e-9 for i, r in enumerate(after) if i != 2), (done, [r["thickness"] for r in after]))
doc.undo()
doc.recompute()
check("one undo restores the thickness of that rib",
      abs(A.list_panels(wing, document="auto")["panels"][0]["ribs"][2]["thickness"]) < 1e-9, doc.UndoNames)
doc.redo()
doc.recompute()
check("and one redo gives it back", abs(A.list_panels(wing, document="auto")["panels"][0]["ribs"][2]["thickness"] - 2.5) < 1e-9)

whole = A.set_rib_thickness(target, 1.5, "wing", side="centered", document="auto")
check("scope wing: refused, the thickness is set per panel (the ribs are as they were)",
      whole["ok"] is False and "per panel" in whole["error"] and abs(A.list_panels(wing, document="auto")["panels"][0]["ribs"][2]["thickness"] - 2.5) < 1e-9, whole)
panel_scope = A.set_rib_thickness(target, 1.5, "panel", side="centered", document="auto")
first_panel = A.list_panels(wing, document="auto")["panels"][0]
check("scope panel: the panel that owns the rib gets the thickness (and keeps it), the side is applied, the other panel is not touched",
      panel_scope["ok"] and first_panel["rib_thickness"] == 1.5 and all(abs(r["thickness"] - 1.5) < 1e-9 for r in first_panel["ribs"])
      and doc.getObject(target).ThicknessSide == "centered" and A.list_panels(wing, document="auto")["panels"][1]["rib_thickness"] == 0.0 and not panel_scope["invalid"], (first_panel["rib_thickness"], panel_scope))
every = [r["thickness"] for p in A.list_panels(wing, document="auto")["panels"] for r in p["ribs"]]

before = [r["thickness"] for p in A.list_panels(wing, document="auto")["panels"] for r in p["ribs"]]
for label, answer in (
    ("a rib that does not exist", A.set_rib_thickness("nope", 1.0, document="auto")),
    ("a negative thickness", A.set_rib_thickness(target, -2.0, document="auto")),
    ("a scope that does not exist", A.set_rib_thickness(target, 1.0, "galaxy", document="auto")),
    ("a thickness side that does not exist", A.set_rib_thickness(target, 1.0, side="up", document="auto")),
    ("a document that is not open", A.list_panels(wing, document="missing")),
    ("a wing that is not a wing", A.list_panels(target, document="auto")),
    ("a planform that does not exist", A.apply_planform(wing, "square", document="auto")),
    ("a spec without rows", A.create_wing({})),
):
    check("%s: refused with a message, nothing raised" % label, answer["ok"] is False and answer.get("error") and jsonable(answer), answer)
check("a refused request changes nothing", [r["thickness"] for p in A.list_panels(wing, document="auto")["panels"] for r in p["ribs"]] == before)

shaped = A.apply_planform(wing, "elliptic", document="auto")
check("apply_planform: elliptic planform, nothing invalid", shaped["ok"] and not shaped["invalid"] and jsonable(shaped), shaped)
checked = A.check_wing(wing, document="auto")
check("check_wing: a healthy wing has no problem", checked["ok"] and checked["problems"] == [] and jsonable(checked), checked)

sketch = doc.getObject(wing).LeadingEdgeSketch
doc.removeObject(sketch.Name)
broken = A.check_wing(wing, document="auto")
check("check_wing names the problem of a wing that lost a sketch", broken["ok"] and broken["problems"]
      and {"property", "message"} == set(broken["problems"][0]), broken)

check("API_VERSION is an integer", isinstance(A.API_VERSION, int))
FreeCAD.closeDocument("auto")
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
