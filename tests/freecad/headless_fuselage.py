"""Run with ``freecadcmd`` (separate process). Roadmap step 8.7.1: the fuselage, a loft through its stations.

Volume and wetted area against analytic shapes, every kind of section, refusals that leave nothing behind, one undo step, save and reopen,
the facade, the station table and the scaling of the model. Prints ``ALL OK``."""
import json
import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

from airplanedesign import automation as A
from airplanedesign.core import fuselage as F
from airplanedesign.modules.airPlaneFuselage import assembly
from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO
from airplanedesign.modules.airPlaneFuselage import fuselageStructure as FS
from airplanedesign.modules.airPlaneWing import wingFrame as WF
from airplanedesign.undo import undoStep

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def refused(call):
    try:
        call()
    except ValueError:
        return True
    return False


def close(a, b, rel=1e-3):
    return abs(a - b) <= rel * abs(b)


doc = FreeCAD.newDocument("fus")
doc.UndoMode = 1


def make(stations, **kw):
    made = A.create_fuselage(options=dict(stations=stations, **kw), document="fus")
    assert made["ok"], made
    return made


cylinder = make([{"x": 0, "width": 100, "shape": "round"}, {"x": 500, "width": 100, "shape": "round"}])
check("a cylinder: volume and wetted area", close(cylinder["volume"], math.pi * 50**2 * 500) and close(cylinder["wetted_area"], 2 * math.pi * 50 * 500)
      and cylinder["length"] == 500, cylinder)
cone = make([{"x": 0, "width": 0}, {"x": 300, "width": 100, "shape": "round"}], ruled=True)
check("a cone with a point at the nose", close(cone["volume"], math.pi * 50**2 * 300 / 3) and close(cone["wetted_area"], math.pi * 50 * math.hypot(50, 300)), cone)
oval = make([{"x": 0, "width": 60, "height": 120}, {"x": 400, "width": 60, "height": 120}])
check("an elliptic tube, taller than wide", close(oval["volume"], math.pi * 30 * 60 * 400), oval)
box = make([{"x": 0, "width": 80, "height": 100, "shape": "rectangle", "corner_radius": 10}, {"x": 200, "width": 80, "height": 100, "shape": "rectangle", "corner_radius": 10}])
area = 80 * 100 - (4 - math.pi) * 100
perimeter = 2 * (60 + 80) + 2 * math.pi * 10
check("a rounded box", close(box["volume"], area * 200) and close(box["wetted_area"], perimeter * 200), (box["volume"], box["wetted_area"]))
square = F.parseOutline("square\n0 0\n10 0\n10 10\n0 10\n0 0\n")
tube = make([{"x": 0, "width": 40, "height": 30, "shape": "outline", "outline": square}, {"x": 100, "width": 40, "height": 30, "shape": "outline", "outline": square}])
check("a free outline is stretched to the size of the station", close(tube["volume"], 40 * 30 * 100), tube["volume"])
round_outline = [[0.5 * math.cos(a), 0.5 * math.sin(a)] for a in [2 * math.pi * i / 36 for i in range(36)]]
mixed = make([{"x": 0, "width": 0}, {"x": 60, "width": 80, "shape": "round"}, {"x": 150, "width": 100, "height": 130, "shape": "rectangle", "corner_radius": 25},
              {"x": 300, "width": 90, "height": 110, "shape": "outline", "outline": round_outline}, {"x": 500, "width": 20, "height": 40, "z": 30}])
body = doc.getObject(mixed["fuselage"])
bound = body.Shape.optimalBoundingBox()
check("sections of every kind make one valid solid, not twisted", body.Shape.isValid() and len(body.Shape.Solids) == 1 and not mixed["invalid"] and mixed["volume"] > 0
      and abs(bound.YMax + bound.YMin) < 0.5 and bound.YLength < 115, (mixed["volume"], bound))

# ---------------------------------------------------------------- refusals and undo
count, undos = len(doc.Objects), doc.UndoCount
wrong = ([], [{"x": 0, "width": 10}], [{"x": 0, "width": 0}, {"x": 10, "width": 0}], [{"x": 10, "width": 10}, {"x": 5, "width": 10}],
         [{"x": 0, "width": 10, "height": 0}, {"x": 5, "width": 10}], [{"x": 0, "width": 10}, {"x": 5, "width": 0}, {"x": 9, "width": 10}],
         [{"x": 0, "width": 10, "shape": "egg"}, {"x": 5, "width": 10}], [{"x": 0, "width": 10, "colour": 1}, {"x": 5, "width": 10}])
answers = [A.create_fuselage(options={"stations": s}, document="fus") for s in wrong]
check("wrong stations are refused, nothing made", not any(a["ok"] for a in answers) and len(doc.Objects) == count and doc.UndoCount == undos, answers)
check("a flat or short outline is refused", refused(lambda: F.parseOutline("0 0\n1 0\n")) and refused(lambda: F.parseOutline("0 0\n1 0\n2 0\n")))
before = A.describe_fuselage(body.Name, "fus")
refusal = A.set_fuselage(body.Name, {"stations": [{"x": 0, "width": 10}]}, "fus")
check("a refused change leaves the fuselage as it was", not refusal["ok"] and A.describe_fuselage(body.Name, "fus") == before and doc.UndoCount == undos)
changed = A.set_fuselage(body.Name, {"stations": before["stations"][:3], "position": [-100, 0, 5]}, "fus")
check("a change is one undo step", changed["ok"] and changed["length"] == 150 and changed["position"] == [-100, 0, 5] and doc.UndoCount == undos + 1, changed)
doc.undo()
doc.recompute()
check("undo takes it back", A.describe_fuselage(body.Name, "fus") == before)

path = os.path.join(tempfile.mkdtemp(), "fus.FCStd")
doc.saveAs(path)
name = body.Name
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(path)
doc.UndoMode = 1
body = doc.getObject(name)
body.touch()
doc.recompute()
again = A.describe_fuselage(name, doc.Name)
check("saved and opened again, the fuselage is the same", again["ok"] and again["stations"] == before["stations"] and close(again["volume"], before["volume"], 1e-6) and not again["invalid"], again)
check("the facade answers in JSON", bool(json.dumps(again)))

# ---------------------------------------------------------------- the table
from airplanedesign.modules.airPlaneFuselage import fuselagePanel

dock = fuselagePanel.FuselagePanel()


def settle():
    for _i in range(3):
        app.processEvents()


dock.showFuselage(body)
settle()
count = len(FO.stationsOf(body)) - 1
check("the panel lists the segments and has its five tabs", dock.list.count() == count and dock.tabs.count() == 5, (dock.list.count(), count))
dock.list.setCurrentRow(1)
start = FO.stationsOf(body)[1]["x"]
length, total = FO.stationsOf(body)[2]["x"] - start, FO.stationsOf(body)[-1]["x"]
undos = doc.UndoCount
dock.length.setText("%g" % (length + 20))
dock.length.editingFinished.emit()
settle()
check("a new length moves what is behind, one undo step", abs(FO.stationsOf(body)[-1]["x"] - total - 20) < 1e-6 and doc.UndoCount == undos + 1, FO.stationsOf(body)[-1]["x"])
dock.edits["start_width"].setText("150")
dock.edits["start_width"].editingFinished.emit()
settle()
check("a section value changes the fuselage", FO.stationsOf(body)[1]["width"] == 150 and body.Shape.isValid())
dock.edits["end_width"].setText("-5")
dock.edits["end_width"].editingFinished.emit()
settle()
check("a refused value is explained and put back", dock.message.text() and FO.stationsOf(body)[2]["width"] >= 0 and dock.edits["end_width"].text() != "-5")
dock.insertSegment()
settle()
check("Insert cuts the segment in two", dock.list.count() == count + 1)
dock.deleteSegment()
settle()
check("Delete takes one out", dock.list.count() == count)
total = FO.stationsOf(body)[-1]["x"]
here = FO.stationsOf(body)[2]["x"] - FO.stationsOf(body)[1]["x"]
dock.duplicateSegment()
settle()
check("Duplicate adds a segment of the same length", dock.list.count() == count + 1 and abs(FO.stationsOf(body)[-1]["x"] - total - here) < 1e-6 and body.Shape.isValid())
dat = os.path.join(tempfile.mkdtemp(), "o.dat")
with open(dat, "w") as handle:
    handle.write("o\n0 0\n1 0\n1 1\n0 1\n")
dock.importOutline("start", dat)
settle()
check("an outline for one end of a segment", FO.stationsOf(body)[dock.currentSegment()]["shape"] == "outline" and body.Shape.isValid(), dock.message.text())
segments = A.list_fuselage_segments(body.Name, doc.Name)
set_ = A.set_fuselage_segment(body.Name, 1, {"length": 60, "start_height": 90}, doc.Name)
split = A.split_fuselage_segment(body.Name, 1, doc.Name)
twice = A.duplicate_fuselage_segment(body.Name, 1, doc.Name)
gone = A.delete_fuselage_segment(body.Name, 1, doc.Name)
check("the facade edits the segments", all(a["ok"] for a in (segments, set_, split, twice, gone)) and set_["segments"][1]["length"] == 60
      and len(split["segments"]) == len(set_["segments"]) + 1 and len(twice["segments"]) == len(split["segments"]) + 1 and len(gone["segments"]) == len(split["segments"])
      and bool(json.dumps(gone)), (segments.get("error"), set_.get("error"), split.get("error"), twice.get("error"), gone.get("error")))
refused_segment = A.set_fuselage_segment(body.Name, 99, {"length": 5}, doc.Name)
check("an unknown segment or a length of zero is refused", not refused_segment["ok"] and not A.set_fuselage_segment(body.Name, 0, {"length": 0}, doc.Name)["ok"])
dock.shutdown()

# ---------------------------------------------------------------- one panel for the wing and the fuselage
from airplanedesign.modules.airPlaneWing import wingDock as WD

wing = doc.getObject(A.create_wing({"rows": [{"span": 400, "root_chord": 200, "tip_chord": 150, "sweep": 20, "dihedral": 0, "twist": 0, "ribs": 2}]}, document=doc.Name)["wing"])
panel = WD.WingDock()
panel.followSelection([wing])
settle()
check("a selected wing: the page of the wing", panel.pages.currentWidget() is panel.wingPage and panel.wing is wing)
panel.followSelection([body])
settle()
check("a selected fuselage: the page of the fuselage, in the same panel", panel.showingFuselage() and panel.fuselagePanel.obj is body and panel.wing is None and panel.fuselagePanel.list.count() > 0)
panel.followSelection([])
panel.refresh()
settle()
check("it stays when nothing is selected", panel.showingFuselage())
panel.followSelection([wing])
settle()
check("and the wing comes back when it is selected again", panel.pages.currentWidget() is panel.wingPage and panel.wing is wing)
panel.fuselagePanel.shutdown()
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- on an aircraft
plane = A.build_aircraft({"new_document": True}, document="plane")
doc = FreeCAD.getDocument("plane")
doc.UndoMode = 1
made = A.create_fuselage(plane["plane"], document="plane")
body = doc.getObject(made.get("fuselage", "")) if made["ok"] else None
check("the fuselage of an aircraft is in its group", body is not None and made["fuselage"] in A.describe_plane(plane["plane"], "plane")["fuselage_objects"], made)
span = 2 * max(r.Placement.Base.y for r in doc.Objects if type(getattr(r, "Proxy", None)).__name__ == "WingRib")
aircraft = doc.getObject(plane["plane"])
check("its length is that of the aircraft and its nose where the wizard puts it", made["ok"] and close(made["length"], float(aircraft.fuselageLength), 1e-6)
      and close(made["position"][0], -0.3 * span, 1e-3), (made.get("length"), float(aircraft.fuselageLength), span, made.get("position")))
check("a second fuselage is refused", not A.create_fuselage(plane["plane"], document="plane")["ok"])
from airplanedesign.modules.airPlanePlans import modelScale as MS

volume = made["volume"]
MS.scaleModel(doc.getObject(plane["plane"]), 0.5)
half = A.describe_fuselage(body.Name, "plane")
check("scaling the model scales the fuselage", close(half["volume"], volume / 8) and close(half["length"], made["length"] / 2) and close(half["position"][0], made["position"][0] / 2), (half["volume"], volume))
FreeCAD.closeDocument("plane")

# ---------------------------------------------------------------- from the outlines of the plans
doc = FreeCAD.newDocument("lines")
doc.UndoMode = 1
straight = A.fuselage_from_outlines([[10, 60], [510, 60]], [[10, -40], [510, -40]], [[10, 50], [510, 50]], document="lines")
check("straight outlines make an elliptic tube of two stations, placed on the plan", straight["ok"] and len(straight["stations"]) == 2 and straight["position"] == [10, 0, 10]
      and close(straight["volume"], math.pi * 50 * 50 * 500), straight)
bent = A.fuselage_from_outlines([[0, 0], [100, 60], [300, 70], [600, 20]], [[0, 0], [100, -50], [300, -60], [600, -5]], [[0, 0], [100, 45], [300, 55], [600, 3]], stations=6,
                                document="lines")
check("stations where the outlines bend, a point at a sharp nose", bent["ok"] and [s["x"] for s in bent["stations"]] == [0, 100, 300, 600] and bent["stations"][0]["width"] == 0
      and not bent["invalid"], bent)
few = F.stationsFromOutlines([[0, 0], [100, 60], [300, 70], [600, 20]], [[0, 0], [600, -5]], [[0, 0], [300, 55], [600, 3]], 3)[0]
check("no more stations than asked", len(few) == 3, few)
check("outlines clicked the wrong way round are refused", not A.fuselage_from_outlines([[500, 1], [0, 1]], [[0, 0], [500, 0]], [[0, 1], [500, 1]], document="lines")["ok"])
from airplanedesign.modules.airPlaneFuselage import fuselageTrace

thirds = fuselageTrace.outlinesOf([FreeCAD.Vector(x, y, z) for x, y, z in ((0, 9, 5), (1, 9, 6), (0, 9, -5), (1, 9, -6), (0, 3, 9), (1, 4, 9))])
check("the clicks are read a third per outline", thirds == ([(0, 5), (1, 6)], [(0, -5), (1, -6)], [(0, 3), (1, 4)]), thirds)
FreeCAD.closeDocument("lines")

# ---------------------------------------------------------------- the surfaces on the fuselage (8.7.2)
import runpy

os.environ.pop("COMPLETE_AIRCRAFT", None)
made = runpy.run_path(os.path.join(ROOT, "examples", "complete-aircraft.py"), run_name="example")["build"]()
doc = FreeCAD.getDocument(made["document"])
doc.UndoMode = 1
body, plane = doc.getObject(made["fuselage"]), doc.getObject(made["plane"])
wings = {str(w.Role): w for w in plane.Wings}
info = A.describe_fuselage(body.Name, doc.Name)
check("the complete aircraft example: every seat cut in one valid fuselage", made["ok"] and body.Shape.isValid() and len(body.Shape.Solids) == 1 and len(info["seats"]) == 3
      and not info["invalid"] and body.Shape.Volume < info["volume"] - 1000, (made, info.get("invalid"), body.Shape.Volume, info["volume"]))
inside = [s for s in (assembly.rootSection(w) for w in plane.Wings if str(w.Role) != "fin") if body.Shape.common(s.extrude(FreeCAD.Vector(0, 1, 0))).Volume > 1.0]
check("nothing of the fuselage is left where the wing and the stabiliser go", not inside, len(inside))


def rootBox(role):
    return assembly.rootSection(wings[role]).BoundBox


top, bottom = assembly._lines(body)
whole = body.Shape.Volume
undos = doc.UndoCount
for position, ok in (("high", lambda b, x: close(b.ZMax, top(x), 0.01)), ("low", lambda b, x: abs(b.ZMin - bottom(x)) < 0.5),
                     ("mid", lambda b, x: abs((b.ZMin + b.ZMax) / 2 - (top(x) + bottom(x)) / 2) < 0.5)):
    answer = A.assemble_aircraft(plane.Name, position, document=doc.Name)
    b = rootBox("wing")
    check("the wing %s" % position, answer["ok"] and ok(b, b.XMin + 0.3 * b.XLength) and body.Shape.isValid() and not answer["invalid"], (answer, b.ZMin, b.ZMax))
check("one undo step each, the seats follow the wing", doc.UndoCount == undos + 3, doc.UndoCount - undos)
answer = A.assemble_aircraft(plane.Name, tail=True, document=doc.Name)
b = rootBox("fin")
check("the fin rests on the fuselage", answer["ok"] and abs(b.ZMin - min(top(b.XMin + b.XLength * i / 10.0) for i in range(11))) < 0.5, (answer, b.ZMin))
frame = WF.frameOf(wings["wing"])
before = body.Shape.CenterOfMass
with undoStep(doc, "move"):
    frame.Placement = FreeCAD.Placement(frame.Placement.Base + FreeCAD.Vector(60, 0, 0), frame.Placement.Rotation)
check("moving a wing moves its seat", (body.Shape.CenterOfMass - before).Length > 0.01 and body.Shape.isValid())
answer = A.assemble_aircraft(plane.Name, seats=False, document=doc.Name)
check("without the seats the fuselage is whole again", answer["ok"] and close(body.Shape.Volume, A.describe_fuselage(body.Name, doc.Name)["volume"], 1e-6) and body.Shape.Volume > whole)
check("a wrong position or a plane without fuselage is refused", not A.assemble_aircraft(plane.Name, "top", document=doc.Name)["ok"])
path = os.path.join(tempfile.mkdtemp(), "asm.FCStd")
A.assemble_aircraft(plane.Name, document=doc.Name)
volume, name = body.Shape.Volume, body.Name
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(path)
body = doc.getObject(name)
body.touch()
doc.recompute()
check("saved and opened again, the seats are there", body.Shape.isValid() and close(body.Shape.Volume, volume, 1e-4), (body.Shape.Volume, volume))
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- formers and stringers (8.7.6)
made = runpy.run_path(os.path.join(ROOT, "examples", "complete-aircraft.py"), run_name="example")["build"]()
doc = FreeCAD.getDocument(made["document"])
doc.UndoMode = 1
body = doc.getObject(made["fuselage"])
count, undos = len(doc.Objects), doc.UndoCount
built = A.create_fuselage_structure(body.Name, document=doc.Name)
obj = doc.getObject(built.get("structure", "")) if built["ok"] else None
settings = built.get("settings", {})
check("a motor former of 4 mm behind the nose and at least three of 3 mm", obj is not None and settings["motor"] > 10 and settings["motor_thickness"] == 4
      and len(settings["formers"]) >= 3 and all(t == 3 for _x, t in settings["formers"]) and built["formers"][0].startswith("C0"), built)
made_parts, stringers = FS.parts(obj)
check("every part is a valid solid, four stringers of 5 x 5", obj.Shape.isValid() and all(s.isValid() and s.Volume > 0 for _n, s, _v in made_parts + stringers)
      and len({n[:2] for n, _s, _v in stringers}) == 4 and not built["invalid"] and doc.UndoCount == undos + 1, (built["formers"], [n for n, _s, _v in stringers], built["invalid"]))
overlap = sum(former.common(stringer).Volume for _n, former, _t in made_parts for _m, stringer, _l in stringers)
check("the stringers sit in the notches without going into the formers", overlap < 0.02 * sum(s.Volume for _n, s, _t in made_parts) and overlap < 30.0, overlap)
touching = [n for n, former, _t in made_parts if not any(former.distToShape(stringer)[0] < 0.2 for _m, stringer, _l in stringers)]
check("and every former holds them", not touching, touching)
skin = FS._body(body)
outside = [n for n, s, _v in made_parts if s.cut(skin).Volume > 0.01 * s.Volume]
check("no former sticks out of the fuselage", not outside, outside)
formers = settings["formers"]
added = A.set_fuselage_structure(obj.Name, {"formers": formers + [[(formers[-2][0] + formers[-1][0]) / 2, 3]]}, document=doc.Name)
check("a former can be added afterwards, one undo step", added["ok"] and len(added["settings"]["formers"]) == len(formers) + 1 and doc.UndoCount == undos + 2, added)
refused_change = A.set_fuselage_structure(obj.Name, {"formers": [[5, 3]]}, document=doc.Name)
check("a former ahead of the motor former is refused, nothing changed", not refused_change["ok"] and len(obj.FormerX) == len(formers) + 1 and not A.create_fuselage_structure(body.Name, document=doc.Name)["ok"])
folder = tempfile.mkdtemp()
files = A.export_fuselage_parts(obj.Name, folder, document=doc.Name)
text = open(files["files"][0]).read() if files["ok"] else ""
check("the DXF files hold every former, the list the stringers", files["ok"] and all(("\n%s " % n) in text for n in added["formers"]) and "L1" in open(files["files"][1]).read(), files)
from airplanedesign.modules.airPlaneFuselage import structurePanel

table = structurePanel.StructurePanel(obj)
rows = table.table.rowCount()
table.table.setCurrentCell(0, 0)
table.addFormer()
settle()
check("the table adds a former", table.table.rowCount() == rows + 1, table.message.text())
table.table.setCurrentCell(1, 0)
table.removeFormer()
settle()
check("and removes one", table.table.rowCount() == rows)
volume = obj.Shape.Volume
A.set_fuselage(body.Name, {"position": [body.Placement.Base.x, 0, body.Placement.Base.z + 5]}, document=doc.Name)
check("the structure follows the fuselage", abs(obj.Placement.Base.z - body.Placement.Base.z) < 1e-6 and obj.Shape.isValid())
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- a change that cannot be built is refused
made = runpy.run_path(os.path.join(ROOT, "examples", "complete-aircraft.py"), run_name="example")["build"]()
doc = FreeCAD.getDocument(made["document"])
doc.UndoMode = 1
body = doc.getObject(made["fuselage"])
A.create_fuselage_structure(body.Name, document=doc.Name)
before, volume, undos = FO.stationsOf(body), body.Shape.Volume, doc.UndoCount
sound = FO._seated


attempt = [False]


def fails(obj, solid):
    """Fails for the change being tried only, not when the shape of before is built again."""
    if attempt[0]:
        attempt[0] = False
        raise ValueError("no seat there")
    return sound(obj, solid)


FO._seated = fails
attempt[0] = True
wider = [dict(s, width=s["width"] * 1.1) for s in before]
refused_change = A.set_fuselage(body.Name, {"stations": wider}, document=doc.Name)
attempt[0] = True
moved_wing = A.assemble_aircraft(made["plane"], "high", document=doc.Name)
FO._seated = sound
check("a change whose seats cannot be cut is refused with its reason", not refused_change["ok"] and "no seat there" in refused_change["error"], refused_change)
check("and nothing is changed: stations, shape, undo list", FO.stationsOf(body) == before and close(body.Shape.Volume, volume, 1e-6) and doc.UndoCount == undos
      and "Invalid" not in body.State, (doc.UndoCount - undos, body.Shape.Volume, volume, body.State))
check("so is an assembly", not moved_wing["ok"] and doc.UndoCount == undos, moved_wing)
refused_change = A.set_fuselage(body.Name, {"stations": [dict(s, width=s["width"] * 0.02, height=s["height"] * 0.02) for s in before]}, document=doc.Name)
check("a fuselage too small for its structure is refused too", not refused_change["ok"] and FO.stationsOf(body) == before and doc.UndoCount == undos, refused_change)
FreeCAD.closeDocument(doc.Name)

doc = FreeCAD.newDocument("ref")
from airplanedesign.modules.airPlanePlane.planeCommand import createPlane

p = createPlane(doc)
p.fuselageLength, p.fuselageWidth, p.fuselageHeight = 900, 90, 120
made = A.create_fuselage(p.Name, document="ref")
check("the reference dimensions of the plane are used", made["ok"] and made["length"] == 900 and made["stations"][2]["width"] == 90 and made["stations"][2]["height"] == 120, made)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
os._exit(0 if not failures else 1)


