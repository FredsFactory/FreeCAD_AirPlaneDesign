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

# ---------------------------------------------------------------- aircraft, structure, manufacturing (0.8.4, 0.8.6)
import tempfile


def answered(answer):
    return answer["ok"] and jsonable(answer) and not answer.get("invalid")


def turned_down(doc, call):
    """The request is refused in JSON and leaves no object and no undo step behind."""
    before = (len(doc.Objects), doc.UndoCount)
    answer = call()
    return answer["ok"] is False and isinstance(answer["error"], str) and (len(doc.Objects), doc.UndoCount) == before


made = A.build_aircraft({"new_document": True, "span": 1200, "moving": {"wing": ["aileron"], "stabiliser": "elevator", "fin": "allmoving"}}, document="plane")
check("build_aircraft makes the plane, its surfaces and their moving parts", answered(made) and sorted(made["surfaces"]) == ["fin", "stabiliser", "wing"] and not made["warnings"], made)
doc = FreeCAD.getDocument("plane")
doc.UndoMode = 1
check("an unknown field of the spec, or a plane that is not one, is refused", turned_down(doc, lambda: A.build_aircraft({"wingspan": 1}, document="plane"))
      and turned_down(doc, lambda: A.build_aircraft({}, plane="nope", document="plane")))
wing = made["surfaces"]["wing"]
kinds = [e["type"] for e in A.list_structure(wing, document="plane")["elements"]]
check("list_structure reads the aileron", kinds == ["ControlSurface"], kinds)

count = doc.UndoCount
spar = A.add_spar(wing, {"start_chord": 25, "end_chord": 25}, document="plane")
check("add_spar: one element, its body, one undo step", answered(spar) and len(spar["bodies"]) == 1 and doc.UndoCount == count + 1, (spar, doc.UndoCount - count))
others = [A.add_key(wing, document="plane"), A.add_comb(wing, {"orientation": "trailing_edge"}, document="plane"), A.add_lightening(wing, {"count": 2}, document="plane"),
          A.add_control_surface(wing, "flap", document="plane")]
check("add_key, add_comb, add_lightening, add_control_surface", all(answered(a) for a in others) and len(others[3]["bodies"]) == 3, others)
listed = A.list_structure(wing, document="plane")
check("list_structure gives every element with its settings, in JSON", listed["ok"] and jsonable(listed) and len(listed["elements"]) == 6
      and listed["elements"][1]["properties"]["StartChord"] == 25.0, listed)
changed = A.set_structure(wing, spar["element"], {"StartChord": 35.0}, document="plane")
check("set_structure writes a setting", answered(changed) and changed["properties"]["StartChord"] == 35.0, changed)
doc.undo()
check("... and one undo takes it back", doc.getObject(spar["element"]).StartChord == 25.0)
check("an unknown option, property, element or kind is refused, nothing made", turned_down(doc, lambda: A.add_spar(wing, {"colour": "red"}, document="plane"))
      and turned_down(doc, lambda: A.set_structure(wing, spar["element"], {"Colour": 1}, document="plane"))
      and turned_down(doc, lambda: A.remove_structure(wing, "nope", document="plane"))
      and turned_down(doc, lambda: A.add_control_surface(wing, "spoiler", document="plane"))
      and turned_down(doc, lambda: A.add_all_moving(wing, document="plane")))
gone = A.remove_structure(wing, spar["element"], document="plane")
check("remove_structure", answered(gone) and doc.getObject(spar["element"]) is None, gone)

check("no tabs and no files before the traditional build is chosen", turned_down(doc, lambda: A.make_building_tabs(wing, document="plane"))
      and A.export_parts(wing, document="plane")["ok"] is False)
folder = tempfile.mkdtemp()
count = doc.UndoCount
chosen = A.set_manufacturing(wing, "traditional", {"TabHeight": 8.0}, folder, document="plane")
check("set_manufacturing: method, setting and folder in one undo step", chosen["ok"] and jsonable(chosen) and chosen["method"] == "traditional" and chosen["settings"]["TabHeight"] == 8.0
      and chosen["export_folder"] == folder and doc.UndoCount == count + 1, (chosen, doc.UndoCount - count))
tabs = A.make_building_tabs(wing, document="plane")
low = doc.getObject(tabs["object"]).Shape.optimalBoundingBox(False).ZMin
A.set_manufacturing(wing, settings={"TabHeight": 15.0}, document="plane")
check("make_building_tabs, and the tabs follow their settings", answered(tabs) and abs(low - doc.getObject(tabs["object"]).Shape.optimalBoundingBox(False).ZMin - 7.0) < 0.05,
      (low, doc.getObject(tabs["object"]).Shape.optimalBoundingBox(False).ZMin))
order = [e["name"] for e in A.list_structure(wing, document="plane")["elements"]]
moved = A.move_structure(wing, order[2], -2, document="plane")
check("move_structure moves an element by two places", answered(moved) and moved["elements"][:3] == [order[2], order[0], order[1]], (order, moved))
count = doc.UndoCount
copied = A.duplicate_structure(wing, order[2], document="plane")
check("duplicate_structure, one undo step", answered(copied) and copied["element"] != order[2] and doc.UndoCount == count + 1, (copied, doc.UndoCount - count))
check("a move out of the list is refused", turned_down(doc, lambda: A.move_structure(wing, order[0], -9, document="plane")))
written = A.export_parts(wing, document="plane")
check("export_parts writes the files in the folder", written["ok"] and jsonable(written) and written["folder"] == folder and written["files"] and all(os.path.exists(p) for p in written["files"]), written)
cleared = A.remove_building_tabs(wing, document="plane")
check("remove_building_tabs", cleared["ok"] and cleared["removed"] and not A.remove_building_tabs(wing, document="plane")["removed"], cleared)

read = A.aircraft_spec(made["plane"], document="plane")
check("aircraft_spec reads back what the plane was made with", read["ok"] and jsonable(read) and read["spec"]["span"] == 1200 and read["spec"]["moving"]["fin"] == "allmoving", read)
again = A.build_aircraft({"span": 1500}, plane=made["plane"], document="plane")
kept = A.aircraft_spec(made["plane"], document="plane")["spec"]
check("build_aircraft of an existing plane keeps what is not given", answered(again) and kept["span"] == 1500 and kept["moving"]["fin"] == "allmoving"
      and kept["moving"]["wing"] == ["aileron"] and kept["moving"]["stabiliser"] == "elevator", (again, kept))

count = doc.UndoCount
model = A.model_quantities(made["plane"], mass=1500, document="plane")
alone = A.wing_quantities(wing, document="plane")["quantities"]
check("model_quantities: the surfaces, the tail and the balance of the aircraft, nothing written", model["ok"] and jsonable(model) and doc.UndoCount == count
      and abs(model["wing"]["area"] - alone["area"]) < 1.0 and model["wing"]["volume"] > 0 and model["fuselage"] is None and model["balance"]["from_nose"] is None
      and 0.2 < model["tail"]["horizontal_volume"] < 1.2 and 0.01 < model["tail"]["vertical_volume"] < 0.15
      and 20 < model["balance"]["cg_percent"] < model["balance"]["neutral_point_percent"] < 70 and abs(model["loading"]["wing_loading"] - 1500 / (alone["area"] / 1e4)) < 1e-6, model)
body = A.create_fuselage(made["plane"], document="plane")
model = A.model_quantities(made["plane"], document="plane")
check("... with its fuselage, the centre of gravity is placed from the nose", body["ok"] and model["fuselage"]["volume"] > 0 and model["balance"]["from_nose"] > 0
      and model["loading"]["wing_loading"] is None, model)
count = doc.UndoCount
kept = A.set_model_data(made["plane"], mass=2000, static_margin=8, document="plane")
model = A.model_quantities(made["plane"], document="plane")
check("set_model_data keeps the mass and the margin on the plane, one undo step", kept["ok"] and jsonable(kept) and doc.UndoCount == count + 1 and model["loading"]["mass"] == 2000
      and model["balance"]["static_margin"] == 8, (kept, doc.UndoCount - count))
check("... and refuses what makes no sense", turned_down(doc, lambda: A.set_model_data(made["plane"], mass=-1, document="plane"))
      and turned_down(doc, lambda: A.set_model_data(made["plane"], static_margin=90, document="plane")))
target = os.path.join(tempfile.mkdtemp(), "q.csv")
saved = A.export_model_quantities(made["plane"], target, document="plane")
text = open(target, encoding="utf-8-sig").read() if saved["ok"] else ""
check("export_model_quantities writes the table", saved["ok"] and jsonable(saved) and "g/dm²" in text and len(text.splitlines()) > 30, saved)
area = model["wing"]["area"]
grown = A.build_aircraft({"span": 1800}, plane=made["plane"], document="plane")
doc.recompute()
check("a change of the model changes the quantities, and reading them touches nothing", grown["ok"] and A.model_quantities(made["plane"], document="plane")["wing"]["area"] > area * 1.1
      and not [o.Name for o in doc.Objects if "Touched" in o.State], [o.Name for o in doc.Objects if "Touched" in o.State])
from PySide import QtWidgets

from airplanedesign.modules.airPlaneAircraft import quantitiesPanel

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

window = quantitiesPanel.QuantitiesPanel(doc.getObject(made["plane"]))
rows = window.table.rowCount()
window.mass.setText("2500")
window._onData()
check("the window shows the table and keeps what is typed", rows > 30 and doc.getObject(made["plane"]).ModelMass == 2500, (rows, window.message.text()))
check("an unknown plane or a mass of zero is refused", turned_down(doc, lambda: A.model_quantities("nope", document="plane")) and turned_down(doc, lambda: A.model_quantities(made["plane"], mass=0, document="plane")))
FreeCAD.closeDocument("plane")

# ---------------------------------------------------------------- panels and ribs (0.8.1)
FreeCAD.newDocument("panels")
doc = FreeCAD.getDocument("panels")
doc.UndoMode = 1
wing = A.create_wing({"rows": ROWS, "profile": "NACA 2412"}, document="panels")["wing"]
first, second = [p["name"] for p in A.list_panels(wing, document="panels")["panels"]]
q = A.wing_quantities(wing, document="panels")
check("wing_quantities gives each panel, and they add up", q["ok"] and jsonable(q) and len(q["panels"]) == 2 and abs(sum(p["area"] for p in q["panels"]) - q["quantities"]["area"]) < 1.0, q)
count = doc.UndoCount
edited = A.set_panel(wing, second, {"span": 500, "tip_chord": 120, "twist": -2}, document="panels")
check("set_panel: span, tip chord and twist in one undo step", answered(edited) and abs(edited["geometry"]["span"] - 500) < 1e-6 and abs(edited["geometry"]["tip_chord"] - 120) < 1e-6
      and doc.UndoCount == count + 1, (edited, doc.UndoCount - count))
check("a refused value changes nothing, even after a good one", turned_down(doc, lambda: A.set_panel(wing, second, {"span": 700, "twist": 90}, document="panels"))
      and abs(A.set_panel(wing, second, {"twist": -2}, document="panels")["geometry"]["span"] - 500) < 1e-6)
split = A.insert_panel(first, document="panels")
check("insert_panel", answered(split) and len(split["panels"]) == 3, split)
copy = A.duplicate_panel(wing, second, document="panels")
check("duplicate_panel", answered(copy) and len(copy["panels"]) == 4, copy)
dropped = A.delete_panel(wing, copy["panel"], document="panels")
check("delete_panel", answered(dropped) and len(dropped["panels"]) == 3, dropped)
ribs = A.list_panels(wing, document="panels")["panels"][0]["ribs"]
profiled = A.set_rib(ribs[1]["name"], {"naca": "0012"}, document="panels")
check("set_rib changes the profile of one rib", answered(profiled) and profiled["changed"] == [ribs[1]["name"]] and doc.getObject(ribs[1]["name"]).NacaProfil == "0012", profiled)
check("a chord that follows the panel, an unknown panel or field are refused", turned_down(doc, lambda: A.set_rib(ribs[1]["name"], {"chord": 90}, document="panels"))
      and turned_down(doc, lambda: A.set_panel(wing, "nope", {"span": 1}, document="panels")) and turned_down(doc, lambda: A.set_panel(wing, first, {"colour": 1}, document="panels")))
FreeCAD.closeDocument("panels")
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
