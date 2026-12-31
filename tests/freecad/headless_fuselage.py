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
import Part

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
# the axis of the aircraft on the top view (roadmap 8.7.10): the widths are measured from it, wherever the plan is and however it leans
lean = math.radians(3.0)
turned = lambda x, y: [x * math.cos(lean) - y * math.sin(lean), 200 + x * math.sin(lean) + y * math.cos(lean)]
on_axis = A.fuselage_from_outlines([[0, 40], [500, 40]], [[0, -40], [500, -40]], [turned(0, 50), turned(250, 50), turned(501, 50)], axis=[turned(0, 0), turned(500, 0)], document="lines")
widths = [s["width"] for s in on_axis.get("stations", [])]
check("with the axis, the width is twice the distance from it, on a plan moved and turned", on_axis["ok"] and widths and all(abs(w - 100) < 0.1 for w in widths), (on_axis.get("error"), widths))
check("an axis clicked from the tail to the nose is refused", not A.fuselage_from_outlines([[0, 40], [500, 40]], [[0, -40], [500, -40]], [[0, 50], [500, 50]], axis=[[500, 0], [0, 0]], document="lines")["ok"])
check("outlines clicked the wrong way round are refused", not A.fuselage_from_outlines([[500, 1], [0, 1]], [[0, 0], [500, 0]], [[0, 1], [500, 1]], document="lines")["ok"])
from airplanedesign.modules.airPlaneFuselage import fuselageTrace

thirds = fuselageTrace.outlinesOf([FreeCAD.Vector(x, y, z) for x, y, z in ((0, 9, 5), (1, 9, 6), (0, 9, -5), (1, 9, -6), (0, 3, 9), (1, 4, 9))])
check("the clicks are read a third per outline", thirds == ([(0, 5), (1, 6)], [(0, -5), (1, -6)], [(0, 3), (1, 4)]), thirds)
FreeCAD.closeDocument("lines")

# ---------------------------------------------------------------- the surfaces on the fuselage (8.7.2)
import re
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
# not compared with the volume saved: reopened in the session that saved it, with a QApplication, the surfaces come back a little moved
check("saved and opened again, the seats are there", body.Shape.isValid() and len(body.Shape.Solids) == 1 and body.Shape.Volume < body.FuselageVolume.Value - 1000,
      (body.Shape.Volume, volume, body.FuselageVolume.Value))
FreeCAD.closeDocument(doc.Name)

# ---------------------------------------------------------------- formers and stringers (8.7.6, 8.7.4b)
made = runpy.run_path(os.path.join(ROOT, "examples", "complete-aircraft.py"), run_name="example")["build"]()
doc = FreeCAD.getDocument(made["document"])
doc.UndoMode = 1
body = doc.getObject(made["fuselage"])
undos = doc.UndoCount
built = A.create_fuselage_structure(body.Name, document=doc.Name)
check("formers and stringers are created, one undo step", built["ok"] and not built["invalid"] and doc.UndoCount == undos + 1, built)
formers, stringers = FS.formersOf(body), FS.stringersOf(body)
check("a solid motor former of 4 mm, at least three lightened formers of 3 mm, two pairs of flexible 5 x 5", len(formers) >= 4 and formers[0].Motor
      and formers[0].Thickness == 4 and str(formers[0].Lightening) == "none" and all(o.Thickness == 3 and str(o.Lightening) == "opening" for o in formers[1:])
      and [o.Label for o in formers][:2] == ["C0", "C1"] and len(stringers) == 2 and all(len(o.Shape.Solids) == 2 and not o.Rigid for o in stringers), built["formers"])


def overlap():
    return sum(f.Shape.common(s.Shape).Volume for f in FS.formersOf(body) for s in FS.stringersOf(body))


def holds():
    return [f.Label for f in FS.formersOf(body) if not all(f.Shape.distToShape(piece)[0] < 0.6 for st in FS.stringersOf(body) for piece in st.Shape.Solids)]


def sound():
    return [o.Label for o in FS.formersOf(body) + FS.stringersOf(body) if not o.Shape.isValid() or "Invalid" in o.State or o.Shape.Volume <= 0]


check("every part is sound", not sound(), sound())
check("the stringers sit in the notches without going into the formers", overlap() < 60.0, overlap())
check("and every former holds them", not holds(), holds())
skin = FS._solid(body)


def outside():
    return [f.Label for f in FS.formersOf(body) if f.Shape.copy().transformed(body.Placement.inverse().toMatrix()).cut(skin).Volume > 0.01 * f.Shape.Volume]


check("no former sticks out of the fuselage", not outside(), outside())

# a stringer: flat or round, rigid or flexible
one = stringers[0]
anchors = len(FS._paths(body, FS.stringerValues(one))[0])
check("a flexible stringer is anchored on the formers", anchors >= len(formers) - 1, (anchors, len(formers)))
done = A.set_fuselage_stringer(one.Name, {"rigid": True}, document=doc.Name)
check("a rigid one is straight from end to end", done["ok"] and len(FS._paths(body, FS.stringerValues(one))[0]) == 2 and not sound() and overlap() < 60.0, (done.get("error"), sound(), overlap()))
done = A.set_fuselage_stringer(one.Name, {"rigid": False, "section": "round", "diameter": 6}, document=doc.Name)
check("a round one, flexible", done["ok"] and not sound() and overlap() < 80.0 and not holds(), (done.get("error"), sound(), overlap(), holds()))
done = A.add_fuselage_stringer(body.Name, {"angle_start": 90, "width": 8, "thickness": 2}, document=doc.Name)
check("a flat one on the top line, one only", done["ok"] and len(done["stringers"]) == 3 and len(done["stringers"][-1]["lengths"]) == 1 and not sound(), (done, sound()))
done = A.delete_fuselage_stringer(done["stringers"][-1]["name"], document=doc.Name)
check("and it can be deleted", done["ok"] and len(FS.stringersOf(body)) == 2, done)

# lightening, by former and by segment
C2 = FS.formersOf(body)[2]
solid_volume = None
volumes = {}
for kind in FS.LIGHTENINGS:
    done = A.set_fuselage_former(C2.Name, {"lightening": kind}, document=doc.Name)
    volumes[kind] = C2.Shape.Volume if done["ok"] else None
    check("former lightened: %s" % kind, done["ok"] and C2.Shape.isValid() and len(C2.Shape.Solids) == 1, (done.get("error"), len(C2.Shape.Solids)))
check("each takes wood away", all(volumes[k] < 0.95 * volumes["none"] for k in FS.LIGHTENINGS[1:]), volumes)
check("cross pieces and holes leave more than the plain opening", volumes["crossbars"] > volumes["opening"] and volumes["holes"] > volumes["opening"], volumes)
check("lightened by hand, it is its own", C2.Own)
from airplanedesign.core import fuselage as CF

segments = CF.segmentsOf(FO.stationsOf(body))
i = max(range(len(segments)), key=lambda k: segments[k]["length"])
before, undos = len(FS.formersOf(body)), doc.UndoCount
there = len(FS.insideSegment(body, i))
done = A.set_fuselage_segment_formers(body.Name, i, {"count": 2, "lightening": "holes"}, document=doc.Name)
check("a segment takes a number of formers between its ends, one undo step", done["ok"] and len(FS.insideSegment(body, i)) == 2
      and len(FS.formersOf(body)) == before - there + 2 and doc.UndoCount == undos + 1, (done.get("error"), there, len(FS.formersOf(body)), before))
check("with its lightening", all(str(o.Lightening) == "holes" for o in FS.segmentFormers(body, i) if not o.Own) and not sound(), sound())
refused_change = A.set_fuselage_former(C2.Name, {"x": formers[0].X + 1}, document=doc.Name)
check("a former on the motor former is refused, nothing changed", not refused_change["ok"] and abs(C2.X - formers[0].X) > 2 and not sound(), (refused_change, sound()))
check("a second structure is refused", not A.create_fuselage_structure(body.Name, document=doc.Name)["ok"])
count = len(FS.formersOf(body))
added = A.add_fuselage_former(body.Name, (formers[0].X + FS.formersOf(body)[1].X) / 2, document=doc.Name)
check("a former can be added", added["ok"] and len(added["formers"]) == count + 1, added.get("error"))
done = A.delete_fuselage_former(added["formers"][1]["name"], document=doc.Name)
check("and deleted", done["ok"] and len(done["formers"]) == count, done.get("error"))
folder = tempfile.mkdtemp()
files = A.export_fuselage_parts(body.Name, folder, document=doc.Name)
text = open(files["files"][0]).read() if files["ok"] else ""
check("the DXF files hold every former, the list the stringers", files["ok"] and all(re.search(r"\n%s[a-h]? " % o.Label, text) for o in FS.formersOf(body))
      and "flexible" in open(files["files"][1]).read(), files)

# the panel
from airplanedesign.modules.airPlaneFuselage import fuselagePanel

page = fuselagePanel.FuselagePanel()
page.showFuselage(body)
settle()
check("the panel lists the formers and stringers", page.formerList.count() == len(FS.formersOf(body)) and page.stringerList.count() == 2)
page.showPart(FS.formersOf(body)[1])
settle()
page.setFormerValue("lightening", "rectangle")
settle()
check("a former is lightened from the panel", str(FS.formersOf(body)[1].Lightening) == "rectangle" and FS.formersOf(body)[1].Own, page.message.text())
rows = page.formerList.count()
page.addFormer()
settle()
check("the panel adds a former", page.formerList.count() == rows + 1, page.message.text())
page.deleteFormer()
settle()
check("and removes it", page.formerList.count() == rows, page.message.text())
page.showPart(FS.stringersOf(body)[0])
settle()
page.setStringerValue("section", "flat")
page.setStringerValue("rigid", True)
settle()
check("a stringer is changed from the panel", str(FS.stringersOf(body)[0].Section) == "flat" and FS.stringersOf(body)[0].Rigid, page.message.text())
page.addStringer()
settle()
check("the panel adds a stringer", page.stringerList.count() == 3, page.message.text())
page.deleteStringer()
settle()
check("and removes it", page.stringerList.count() == 2, page.message.text())
page.message.setText("")
count = page.formerList.count()
page.formerList.setCurrentRow(1)
page.duplicateFormer()
settle()
check("the toolbar duplicates a former, which becomes the chosen one", page.formerList.count() == count + 1 and page.currentFormer and not page.message.text(), page.message.text())
x = doc.getObject(page.currentFormer).X
page.moveFormer("back")
settle()
check("and moves it back", doc.getObject(page.currentFormer).X > x, (x, page.message.text()))
page.deleteFormer()
settle()
check("and deletes it", page.formerList.count() == count, page.message.text())
page.formerList.setCurrentRow(0)
check("the drilling is offered for the motor former only", not page.formerEdits["motor_holes"].isHidden() and page.formerEdits["holes_width"].isHidden())
page.formerList.setCurrentRow(1)
check("not for the others", page.formerEdits["motor_holes"].isHidden())
page.buildingTabs(True)
settle()
check("the building tabs are put", all(o.Tab for o in FS.formersOf(body) if not o.Motor), page.message.text())
page.buildingTabs(False)
settle()
formers = FS.formersOf(body)
for key, value in (("start", formers[1].X - 1), ("end", formers[2].X + 10), ("depth", 25)):
    page.hatchEdits[key].setText("%g" % value)
page.makeHatch()
settle()
check("the hatch is made from the panel", FS.hatchOf(body) is not None and page.removeHatchButton.isEnabled(), page.message.text())
page.deleteHatch()
settle()
check("and deleted", FS.hatchOf(body) is None, page.message.text())
from airplanedesign.modules.airPlaneFuselage import canopy as CANOPY
from airplanedesign.modules.airPlaneFuselage import fuselageTrace as FT

stations = FO.stationsOf(body)
length = stations[-1]["x"]
tops = [(s["x"], s["z"] + s["height"] / 2.0) for s in stations]
top = lambda at: next(a[1] + (b[1] - a[1]) * (at - a[0]) / (b[0] - a[0]) for a, b in zip(tops, tops[1:]) if at <= b[0])
base = body.Placement.Base
clicked = [FreeCAD.Vector(base.x + length * k, 0, base.z + top(length * k) + h) for k, h in ((0.2, 2), (0.26, 25), (0.32, 32), (0.38, 22), (0.45, 3))]
points, width = FT.canopyOf(body, clicked + [FreeCAD.Vector(0, -30, 0), FreeCAD.Vector(0, 30, 0)])
check("the clicks of the canopy give its line and its width", len(points) == 5 and close(width, 60, 1e-6) and close(points[0][0], length * 0.2, 1e-6), (points, width))
FS.setCanopy(body, points, width)
settle()
check("the panel shows the canopy", CANOPY.canopyOf(body) is not None and page.canopyWidth.text() == "60" and page.removeCanopyButton.isEnabled(), page.canopyWidth.text())
page.canopyWidth.setText("50")
page._onCanopy()
settle()
check("its width is changed from the panel", close(CANOPY.canopyOf(body).Width, 50, 1e-6), page.message.text())
page.deleteCanopy()
settle()
check("and it is deleted", CANOPY.canopyOf(body) is None, page.message.text())
page.shutdown()

A.set_fuselage(body.Name, {"position": [body.Placement.Base.x, 0, body.Placement.Base.z + 5]}, document=doc.Name)
made = []
former_shape = FS._formerShapes


def counted(*args):
    made.append(1)
    return former_shape(*args)


counted.__name__ = former_shape.__name__
FS._formerShapes = counted
for _ in range(2):  # the first fills the cache under this name
    made.clear()
    body.touch()
    doc.recompute()
check("a recompute that changes nothing of the formers does not cut them again", not made and not sound(), (len(made), sound()))
one = FS.formersOf(body)[1]
thickness, volume = float(one.Thickness), one.Shape.Volume
one.Thickness = thickness + 1.0
doc.recompute()
check("a former that changes is cut again", made and one.Shape.Volume > volume, (len(made), volume, one.Shape.Volume))
one.Thickness = thickness
doc.recompute()
FS._formerShapes = former_shape
check("the structure follows the fuselage", all(abs(o.Placement.Base.z - body.Placement.Base.z) < 1e-6 for o in FS.formersOf(body) + FS.stringersOf(body)) and not sound())
path = os.path.join(folder, "structure.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(path)
body = next(o for o in doc.Objects if FO.isFuselage(o))
doc.recompute()
for o in FS.formersOf(body) + FS.stringersOf(body):
    o.touch()
doc.recompute()
check("saved and opened again, the structure builds", len(FS.stringersOf(body)) == 2 and len(FS.formersOf(body)) >= 4 and not sound(), sound())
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

# rounded rectangles ending in a small ellipse, much smaller: the loft used to cross itself there, and nothing could be cut at the tail
doc = FreeCAD.newDocument("tail")
unlike = [(0, 0, 0, 0, "ellipse", 0), (30, 52, 52, 1, "ellipse", 0), (70, 100, 98, -7, "ellipse", 0), (115, 152, 132, -22, "rectangle", 45), (180, 190, 148, -27, "rectangle", 50),
          (255.1, 204, 163.81, -30.95, "rectangle", 57.3), (591.6, 204, 175, -18.21, "rectangle", 61.2), (648.9, 198.8, 175.69, -15.32, "rectangle", 61.5), (895.7, 131.43, 149.38, -14.11, "rectangle", 46),
          (1089.2, 64.47, 148.61, -24.9, "rectangle", 22.6), (1166.8, 34.81, 131.34, -38.23, "rectangle", 12.2), (1224.8, 11.8, 12.9, 5.05, "ellipse", 0)]
solid = FO.buildShape([CF.station(x, w, h, z, shape, radius) for x, w, h, z, shape, radius in unlike])[0]
box = Part.makeBox(250, 22.54, 44, FreeCAD.Vector(1089.18, -11.27, -32.42))
cut = solid.cut(box)
check("sections of unlike shapes make a fuselage that can be cut at its tail", cut.isValid() and len(cut.Solids) == 1
      and abs(FO.meshVolume(solid) - FO.meshVolume(cut) - solid.common(box).Volume) < 0.05 * box.Volume and solid.common(box).Volume > 1000,  # from the meshes: OCC is percents off
      (cut.isValid(), len(cut.Solids), solid.Volume - cut.Volume, solid.common(box).Volume))
FreeCAD.closeDocument(doc.Name)

doc = FreeCAD.newDocument("ref")
from airplanedesign.modules.airPlanePlane.planeCommand import createPlane

p = createPlane(doc)
p.fuselageLength, p.fuselageWidth, p.fuselageHeight = 900, 90, 120
made = A.create_fuselage(p.Name, document="ref")
check("the reference dimensions of the plane are used", made["ok"] and made["length"] == 900 and made["stations"][2]["width"] == 90 and made["stations"][2]["height"] == 120, made)

# the spinner is read on its own; the outlines can be proposed from the drawing
at = lambda x: FreeCAD.Vector(x, 0, 0)
check("the spinner is measured between its tip and its back", fuselageTrace.spinnerLength([at(100), at(185)]) == 85 and fuselageTrace.spinnerLength([at(100), at(90)]) == 0)
from PySide import QtGui
from airplanedesign.modules.airPlanePlans import planImages as PI

drawn = FreeCAD.newDocument("drawn")
folder = tempfile.mkdtemp()
from airplanedesign.modules.airPlanePlane.planeCommand import createPlane as makePlane

made_plane = makePlane(drawn)


def drawing(name, lines):
    image = QtGui.QImage(1000, 400, QtGui.QImage.Format_ARGB32)
    image.fill(0xFFFFFFFF)
    for line in lines:
        for (xa, ya), (xb, yb) in zip(line, line[1:]):
            for i in range(2001):
                x, y = int(round(xa + (xb - xa) * i / 2000.0)), int(round(ya + (yb - ya) * i / 2000.0))
                for dy in (0, 1):
                    image.setPixel(x, y + dy, 0xFF000000)
    path = os.path.join(folder, name + ".png")
    image.save(path)
    return path


body_top, body_bottom = [(100, 200), (200, 150), (500, 145), (900, 190)], [(100, 200), (200, 250), (500, 255), (900, 210)]
antenna = [(400, 145), (401, 40)]
wing = [(350, 160), (420, 5), (480, 5), (520, 150)]
profile_plan = PI.addPlanImage(drawn, "front", drawing("front", [body_top, body_bottom, antenna]), 1000.0, plane=made_plane)
top_plan = PI.addPlanImage(drawn, "top", drawing("top", [body_top, body_bottom, wing]), 1000.0, plane=made_plane)


def world(plan, u, v):
    return list(plan.Placement.multVec(FreeCAD.Vector(u - 500, 200 - v, 0)))


ends = [world(profile_plan, 100, 200), world(profile_plan, 900, 200), world(top_plan, 100, 200), world(top_plan, 900, 200)]
found = A.propose_fuselage_outlines(made_plane.Name, ends, count=8, document="drawn")
heights = [a[1] - b[1] for a, b in zip(found.get("top", []), found.get("bottom", []))]
widths = [p[1] - found["axis"][0][1] for p in found.get("side", [])]
check("the outlines are found on the drawing, past an antenna and a wing", found["ok"] and len(heights) == 8 and max(heights) < 115 and max(heights) > 100 and 45 < max(widths) < 58, (found.get("error"), heights, widths))
FreeCAD.closeDocument("drawn")
read = A.fuselage_from_outlines([[0, 0], [100, 60], [600, 20]], [[0, 0], [100, -50], [600, -5]], [[0, 0], [100, 45], [600, 3]], spinner=60, document=FreeCAD.newDocument("clicked").Name)
check("the outlines and the spinner are set together", read["ok"] and read["spinner"] == 60 and not read["invalid"], read)

# the propeller spinner is apart from the fuselage, the front former of the cowl apart from the motor former
FreeCAD.newDocument("spinner")
spun = [(0, 1, 1), (83.8, 59.4, 103.4), (117.8, 170.2, 127.9), (305.6, 207, 158.8), (346.8, 210, 192.7), (448.5, 208.7, 231.8), (648.5, 206.1, 179.8), (854.2, 157.8, 154.8), (1172.6, 33.6, 155.2), (1218.9, 30.5, 121.6)]
spun = [{"x": x, "width": w, "height": h} for x, w, h in spun]
whole = A.create_fuselage(options={"stations": spun}, document="spinner")
made = A.set_fuselage(whole["fuselage"], {"spinner": 85}, document="spinner")
d = FreeCAD.getDocument("spinner")
body = d.getObject(whole["fuselage"])
part = FO.spinnerObjects(body)
check("the fuselage starts behind the spinner, which is an object of its own", made["ok"] and not made["invalid"] and len(part) == 1
      and abs(body.Shape.optimalBoundingBox().XMin - body.Placement.Base.x - 85) < 0.1 and abs(part[0].Shape.optimalBoundingBox().XMax - body.Placement.Base.x - 85) < 0.1
      and part[0].Shape.isValid() and 0 < part[0].Shape.Volume and made["wetted_area"] < whole["wetted_area"], (made, part))
cone = part[0].Shape.optimalBoundingBox()
at = [part[0].Shape.slice(FreeCAD.Vector(1, 0, 0), body.Placement.Base.x + x)[0].BoundBox for x in (10, 40, 84)]
check("the spinner is a body of revolution: round at every place, on one axis", abs(cone.YLength - cone.ZLength) < 0.05
      and all(abs(b.YLength - b.ZLength) < 0.05 and abs(b.Center.y) < 0.05 and abs(b.Center.z - cone.Center.z) < 0.05 for b in at), (cone, at))
built = A.create_fuselage_structure(whole["fuselage"], document="spinner")
formers = built.get("formers", [])
motor = next((f for f in formers if f["label"] == "C0"), None)
check("the front former of the cowl is at the spinner, apart from the motor former", built["ok"] and formers and abs(formers[0]["x"] - 85) < 0.1 and motor is not None and motor["x"] - formers[0]["x"] > 30
      and formers[0]["label"] != "C0", (built.get("error"), formers))
check("the stringers start at the motor former, not in the cowl", motor is not None and all(o.Shape.optimalBoundingBox().XMin >= body.Placement.Base.x + motor["x"] - 1.0 for o in FS.stringersOf(body)), [o.Shape.optimalBoundingBox().XMin for o in FS.stringersOf(body)])
check("a spinner covering a former is refused, nothing changed", not A.set_fuselage(whole["fuselage"], {"spinner": 200}, document="spinner")["ok"] and FO.spinnerOf(body) == 85)
cowl = FS.formersOf(body)[0]
A.delete_fuselage_former(cowl.Name, document="spinner")
gone = A.set_fuselage(whole["fuselage"], {"spinner": 0}, document="spinner")
check("no spinner (a glider): the whole nose again, the object removed", gone["ok"] and not FO.spinnerObjects(body) and abs(gone["volume"] - whole["volume"]) < 1.0, gone)
d.undo()
check("one undo brings the spinner back", FO.spinnerOf(body) == 85 and len(FO.spinnerObjects(body)) == 1)
saved = os.path.join(tempfile.mkdtemp(), "spinner.FCStd")
d.saveAs(saved)
FreeCAD.closeDocument(d.Name)
d = FreeCAD.openDocument(saved)
body = next(o for o in d.Objects if FO.isFuselage(o))
body.touch()
d.recompute()
check("the spinner is still there, and computes, in the document opened again", FO.spinnerOf(body) == 85 and len(FO.spinnerObjects(body)) == 1 and all("Invalid" not in o.State for o in d.Objects))

# a smooth fuselage: straight bands through many sections, so that the seats can be cut; the guard sees a cut that did not happen
close = [CF.station(x, w, h, z) for x, w, h, z in ((0, 0, 0, 0), (77, 89, 89, -9), (100, 127, 127, -25), (122, 139, 139, -30), (167, 194, 147, -31), (296, 208, 158, -30),
                                                   (442, 210, 235, 8), (603, 210, 206, -1), (966, 117, 150, -20), (1213, 28, 119, -19))]
solid = FO.buildShape(close, False)[0]
widths = {}
for s in close[1:-1]:
    wire = max(solid.slice(FreeCAD.Vector(1, 0, 0), s["x"]), key=lambda w: w.BoundBox.ZLength)
    widths[s["x"]] = (round(wire.BoundBox.YLength, 1), s["width"], round(wire.BoundBox.ZLength, 1), s["height"])
check("a smooth fuselage passes through every station", solid.isValid() and len(solid.Faces) > 4 and all(abs(a - b) < 0.3 and abs(c - d) < 0.3 for a, b, c, d in widths.values()), widths)
room = Part.makeBox(300, 500, 40, FreeCAD.Vector(350, -250, -100))  # across the belly, as a low wing
cut = solid.cut(room)
check("a room across it is cut, and the guard says nothing", solid.Volume - cut.Volume > 100000 and FO.seatFault(close, solid, [room], cut) is None, (solid.Volume - cut.Volume, FO.seatFault(close, solid, [room], cut)))
doc = FreeCAD.newDocument("edges")
made = doc.addObject("Part::FeaturePython", "Fuselage")
FO.Fuselage(made, close)
doc.recompute()
light = FO.computedEdges(made)
flat = [(round(e.Vertexes[0].Point.x - made.Placement.Base.x, 1), c) for e, c in zip(made.Shape.Edges, light) if e.BoundBox.XLength < 1e-3]
at_stations = {round(s["x"], 1) for s in close}
check("the edges of the computed sections are told from those of the stations", len(light) == len(made.Shape.Edges) and any(light)
      and all(c == (x not in at_stations) for x, c in flat), flat[:8])
made.Ruled = True
doc.recompute()
check("with straight lines there is no computed edge", not any(FO.computedEdges(made)))
FreeCAD.closeDocument(doc.Name)
check("the guard names the room that was not cut", FO.seatFault(close, solid, [room], solid) == 0, FO.seatFault(close, solid, [room], solid))

# the whole traditional build of the example (8.7.4b, 8.7.6, 8.7.14): formers, drilling, reinforcements, tabs, hatch, canopy
example = runpy.run_path(os.path.join(ROOT, "examples", "complete-aircraft.py"), run_name="example")
made = example["build"]()
doc = FreeCAD.getDocument(made["document"])
doc.UndoMode = 1
body = doc.getObject(made["fuselage"])
answer = example["detail"](made)
d, fuselage = doc.Name, body.Name
formers = {f["label"]: f for f in answer["formers"]}
motor = next(f for f in formers.values() if f["motor"])
holes = [w for f in doc.getObject(motor["name"]).Shape.Faces if abs(f.normalAt(0, 0).x) > 0.9 for w in f.Wires]
check("the example is built to the end, everything valid", answer["ok"] and not answer["invalid"] and answer["hatch"] and answer["canopy"], answer.get("invalid"))
check("the motor former is drilled: four screws and the centre", len(holes) == 2 * 6, len(holes))
check("doublers are glued where the wing and the tail are", any(len(doc.getObject(f["name"]).Shape.Solids) > 1 for f in formers.values() if f["reinforcement"] == "doubler"),
      [(f["label"], f["reinforcement"]) for f in formers.values()])
lowest = min(s["z"] - s["height"] / 2 for s in FO.stationsOf(body)) - FS.TAB_BELOW
feet = [round(doc.getObject(f["name"]).Shape.BoundBox.ZMin - body.Placement.Base.z - lowest, 2) for f in formers.values() if f["tab"]]
check("the building tabs end on one line", len(feet) >= 3 and all(abs(z) < 0.05 for z in feet), feet)
hatch = doc.getObject(answer["hatch"]["name"])
canopy = doc.getObject(answer["canopy"]["name"])
check("the hatch holds what is taken off the formers", hatch.Shape.Solids and hatch.Shape.isValid(), len(hatch.Shape.Solids))
check("the canopy stands on the fuselage", canopy.Shape.isValid() and canopy.Shape.BoundBox.ZMax > body.Shape.BoundBox.ZMin and canopy.Shape.Volume > 1000)
undos = doc.UndoCount
second = answer["formers"][3]["name"]
for name, call in (("duplicated", lambda: A.duplicate_fuselage_former(second, d)), ("moved", lambda: A.move_fuselage_former(second, "back", d))):
    result = call()
    check("a former is %s" % name, result["ok"] and not result["invalid"], result.get("error"))
check("one undo step each", doc.UndoCount == undos + 2, doc.UndoCount - undos)
written = A.export_fuselage_parts(fuselage, tempfile.mkdtemp(), document=d)
listing = open(written["files"][1], encoding="utf-8").read() if written["ok"] else ""
check("the parts of the hatch are written too", "Hatch" in listing, written.get("error"))
refusals = (A.set_fuselage_former(motor["name"], {"holes_width": 500}, d), A.set_fuselage_canopy(fuselage, [[1, 0], [2, 0]], 10, document=d),
            A.set_fuselage_hatch(fuselage, 10, 5, document=d), A.move_fuselage_former(motor["name"], "forward", d) if answer["formers"][0]["motor"] else {"ok": False})
check("impossible holes, canopy, hatch and moves are refused", not any(r["ok"] for r in refusals), refusals)
check("the hatch and the canopy are deleted", A.delete_fuselage_hatch(fuselage, d)["ok"] and A.delete_fuselage_canopy(fuselage, d)["canopy"] is None)
FreeCAD.closeDocument(doc.Name)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
os._exit(0 if not failures else 1)


