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

# the fuselage after the maintainer's tests of 2026-12-31: spinner diameter, formers on the wing, made again, outside the fuselage, thicker
# former, flexible stringers through the computed sections, building tabs, manufacturing
import runpy

import Part

from airplanedesign.modules.airPlaneFuselage import formerView
from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO
from airplanedesign.modules.airPlaneFuselage import fuselageStructure as FS

example = runpy.run_path(os.path.join(ROOT, "examples", "complete-aircraft.py"), run_name="example")
made = example["build"]()
doc = FreeCAD.getDocument(made["document"])
doc.UndoMode = 1
d, fuselage = doc.Name, made["fuselage"]
body = doc.getObject(fuselage)
spun = A.set_fuselage(fuselage, {"spinner": 60, "spinner_diameter": 40}, document=d)
spinner = FO.spinnerObjects(body)[0]
check("the diameter of the spinner is the one given", spun["ok"] and spun["spinner_diameter"] == 40 and abs(spinner.Shape.BoundBox.YLength - 40) < 0.5, (spun.get("error"), spinner.Shape.BoundBox.YLength))
check("a negative diameter is refused", not A.set_fuselage(fuselage, {"spinner_diameter": -1}, document=d)["ok"] and FO.spinnerDiameterOf(body) == 40)
outside = A.create_fuselage_structure(fuselage, {"formers": [5000.0]}, document=d)
check("a former beyond the tail is refused, with where it would go", not outside["ok"] and not FS.formersOf(body) and "5000" in outside["error"], outside.get("error"))
fitted = A.create_fuselage_structure(fuselage, {"formers": [200.0, 320.0, 5000.0], "fit_ends": True}, document=d)
length = FO.stationsOf(body)[-1]["x"]
check("... and moved inside when asked", fitted["ok"] and not fitted["invalid"] and max(f["x"] + f["thickness"] for f in fitted["formers"]) <= length, fitted.get("error"))
check("the rim of a former is 20 mm", all(f["border"] == 20 for f in fitted.get("formers", [])))
one = A.describe_fuselage_structure(fuselage, document=d)["stringers"][0]
path = FS._paths(body, FS.stringerValues(doc.getObject(one["name"])))[0]
check("a flexible stringer goes through more places than the formers", len(path) > len(FS.formersOf(body)), (len(path), len(FS.formersOf(body))))
again = A.regenerate_fuselage_formers(fuselage, document=d)
check("the formers are made again, the stringers stay", again["ok"] and not again["invalid"] and len(again["stringers"]) == 2 and len(again["formers"]) >= 4
      and all(f["x"] + f["thickness"] <= length for f in again["formers"]), again.get("error"))
undos = doc.UndoCount
moved, former = {"ok": False}, None
for former in (f for f in again.get("formers", []) if not f["motor"]):
    for edge in ("leading", "trailing"):
        moved = A.move_fuselage_former_to_wing(former["name"], edge, document=d)
        if moved["ok"]:
            break
    if moved["ok"]:
        break
check("a former is put on an edge of the wing, one undo step", moved["ok"] and doc.UndoCount == undos + 1, moved.get("error"))
check("an unknown edge is refused", not A.move_fuselage_former_to_wing(former["name"], "middle", document=d)["ok"])
target = doc.getObject(former["name"])
volume = target.Shape.Volume
thick = A.set_fuselage_former(target.Name, {"reinforcement": "thick"}, document=d)
check("a thicker former is thicker", thick["ok"] and target.Shape.Volume > 1.5 * volume, (thick.get("error"), volume, target.Shape.Volume))
doubled = A.set_fuselage_former(target.Name, {"reinforcement": "doubler"}, document=d)
check("its 2D view shows the former and the doubler behind", doubled["ok"] and {behind for behind, _w in formerView.outlinesOf(target.Shape)} == {False, True}, doubled.get("error"))
before = A.describe_fuselage_structure(fuselage, document=d)["formers"]
stations = FO.stationsOf(body)
segment = max(range(1, len(stations) - 1), key=lambda i: stations[i + 1]["x"] - stations[i]["x"])
A.set_fuselage_segment_formers(fuselage, segment, {"count": 0}, document=d)
empty, undos = len(FS.formersOf(body)), doc.UndoCount
one_more = A.make_fuselage_segment_former(fuselage, segment, document=d)
check("a former is made in a segment, one undo step", one_more["ok"] and len(FS.insideSegment(body, segment)) == 1 and len(FS.formersOf(body)) == empty + 1 and doc.UndoCount == undos + 1, one_more.get("error"))
twice = A.make_fuselage_segment_former(fuselage, segment, document=d)
check("a second one is refused: the segment has one", not twice["ok"] and len(FS.formersOf(body)) == empty + 1 and doc.UndoCount == undos + 1, twice.get("error"))
remade = A.make_fuselage_segment_former(fuselage, segment, replace=True, document=d)
check("... and made again when asked, not added", remade["ok"] and len(FS.formersOf(body)) == empty + 1, remade.get("error"))
target = doc.getObject(next(f["name"] for f in remade.get("formers", before) if f["name"] == FS.formersOf(body)[1].Name))
tabbed = A.set_fuselage_building_tabs(fuselage, True, 15.0, document=d)
under = body.Placement.Base.z + min(s["z"] - s["height"] / 2 for s in FO.stationsOf(body)) - FS.TAB_BELOW
foot = target.Shape.common(Part.makeBox(4000, 2000, 1.0, FreeCAD.Vector(-2000, -1000, under))).BoundBox.YLength
stem = target.Shape.common(Part.makeBox(4000, 2000, 1.0, FreeCAD.Vector(-2000, -1000, under + FS.TAB_FOOT + 0.5))).BoundBox.YLength
check("a building tab is an upside down T: the foot twice as wide as the stem", tabbed["ok"] and abs(foot - 30) < 0.1 and abs(stem - 15) < 0.1, (tabbed.get("error"), foot, stem))
other = A.set_fuselage_manufacturing(fuselage, "print3d", document=d)
check("another method is kept, without files nor tabs", other["ok"] and other["manufacturing"]["method"] == "print3d"
      and not A.export_fuselage_parts(fuselage, tempfile.mkdtemp(), document=d)["ok"] and not A.set_fuselage_building_tabs(fuselage, True, document=d)["ok"])
check("an unknown method is refused", not A.set_fuselage_manufacturing(fuselage, "carved", document=d)["ok"])
def formerSizes():
    return {o.Name: (round(o.Shape.Volume, 1), len(o.Shape.Solids)) for o in FS.formersOf(body)}


for point, more in ((1, 4.0), (len(FO.stationsOf(body)) - 2, 3.0)):  # a former whose section did not change is kept from before
    moved_points = FO.stationsOf(body)
    moved_points[point]["height"] += more
    FO.setStations(body, moved_points)
    reused = formerSizes()
    FS._formers.clear()
    FS._cache.clear()
    for o in FS.formersOf(body):
        o.touch()
    doc.recompute()
    check("after a point is moved the formers are those built from scratch (point %d)" % point, reused == formerSizes(), (reused, formerSizes()))
kept = tempfile.mkdtemp()
A.set_fuselage_manufacturing(fuselage, "traditional", kept, document=d)
written = A.export_fuselage_parts(fuselage, document=d)
check("the files go in the folder kept", written["ok"] and all(p.startswith(kept) for p in written["files"]), written.get("error"))
FreeCAD.closeDocument(d)

# ---------------------------------------------------------------- station helpers (JSON, document-free)
sched = A.station_schedule(4000.0, 2000.0, 20000.0, 5.0, -2.0, 20.0, 5)
check("station_schedule: five stations, root/tip chords, twist root to tip in degrees",
      sched["ok"] and len(sched["stations"]) == 5
      and sched["stations"][0]["chord_mm"] == 4000.0
      and sched["stations"][-1]["chord_mm"] == 2000.0
      and sched["stations"][0]["twist_deg"] == 5.0
      and sched["stations"][-1]["twist_deg"] == -2.0 and jsonable(sched), sched)
coords = A.section_coords_mm([(1.0, 0.0), (0.5, 0.05), (0.0, 0.0), (0.5, -0.05), (1.0, 0.0)], 4000.0)
check("section_coords_mm: quarter-chord origin, TE seam duplicate dropped",
      coords["ok"] and coords["points"] == [[3000.0, 0.0], [1000.0, 200.0], [-1000.0, 0.0], [1000.0, -200.0]]
      and jsonable(coords), coords)
point = A.station_point(14000.0, 3000.0, -6.0, -1.0, 1000.0, 0.0)
check("station_point: port frame maps (u, v) to global [x, y, z] in JSON, span on Y",
      point["ok"] and point["point"][1] == -14000.0 and jsonable(point), point)
mapped = A.station_points(14000.0, 3000.0, -6.0, -1.0, [(1000.0, 0.0), (0.0, 1000.0)])
check("station_points: every pair mapped, in order",
      mapped["ok"] and len(mapped["points"]) == 2
      and mapped["points"][0] == point["point"] and jsonable(mapped), mapped)
check("station helpers refuse bad input in JSON, not by raising",
      A.station_schedule(4000.0, 2000.0, 20000.0, 5.0, -2.0, 20.0, 1)["ok"] is False
      and A.section_coords_mm([(1.0, 0.0)], 0.0)["ok"] is False)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
