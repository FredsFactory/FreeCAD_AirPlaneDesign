"""The aircraft wizard without its interface (roadmap 0.8.4), in ``freecadcmd``: a spec becomes a plane with a wing, a stabiliser and a fin (or a V tail) at the
anchor points, the proportions fill what the plans do not give, what was read on the plans wins, the whole is ONE undo step, and a wrong spec builds nothing.

    freecadcmd tests/freecad/headless_aircraft_wizard.py        # prints PASS / FAIL lines and ALL OK
"""
import json
import os
import sys

import FreeCAD

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:
    pass
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign.modules.airPlaneAircraft import aircraftSpec as AS
from airplanedesign.modules.airPlaneWing import panelEdit as PE
from airplanedesign.modules.airPlaneWing import wingFrame as WF

failures = []

# these checks are about the geometry of FLAT ribs: the default thickness of 3 mm of a new panel (0.8.4b) is not what they measure
import airplanedesign.modules.airPlaneWing.wizardBuild as _WB_flat
import airplanedesign.modules.airPlaneWing.wpanelObject as _PO_flat

_WB_flat.DEFAULT_RIB_THICKNESS = _PO_flat.DEFAULT_RIB_THICKNESS = 0.0


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def near(a, b, tol=1e-3):
    return abs(a - b) < tol


V = FreeCAD.Vector


def tipOf(wing):
    """The centre of the tip rib of the last panel, in the model (the frame of the surface applied)."""
    rib = wing.WingPanels[-1].Ribs[-1]
    centre = rib.Shape.CenterOfMass
    frame = WF.frameOf(wing)
    return frame.Placement.multVec(centre) if frame is not None else centre


# ---- defaults and checks
spec = AS.newSpec()
spec["span"] = 1600.0
check("a new spec is valid as it is", AS.checkSpec(spec) == [], AS.checkSpec(spec))
rows = AS.defaultRows("wing", 1600.0)
check("the default wing is a trapezoid of half the target span, an aspect ratio of 7 (mean chord span / 7)", len(rows) == 1 and near(rows[0]["span"], 800.0) and near((rows[0]["root_chord"] + rows[0]["tip_chord"]) / 2.0, 1600.0 / 7.0, 0.01), rows)
check("the default tail surfaces are in proportion (stabiliser 35 % of the span, fin 14 %, V halves 20 %)", near(AS.defaultRows("stabiliser", 1600.0)[0]["span"], 280.0) and near(AS.defaultRows("fin", 1600.0)[0]["span"], 224.0) and near(AS.defaultRows("vtail", 1600.0)[0]["span"], 320.0))
for name, change in (("an empty name", {"name": " "}), ("a span of 5 mm", {"span": 5}), ("an unknown tail", {"tail": "t"}), ("a V angle of 5 degrees", {"tail": "v", "vangle": 5}), ("a surface without profile", {"profiles": {"wing": "", "stabiliser": "NACA 0009", "fin": "NACA 0009"}})):
    bad = dict(AS.newSpec(), **change)
    check("%s is refused with a reason" % name, bool(AS.checkSpec(bad)), AS.checkSpec(bad))

# ---- a conventional aircraft from the defaults
doc = FreeCAD.newDocument("aircraft_a")
doc.UndoMode = 1
spec["name"], spec["description"] = "Trainer", "A high-wing trainer"
result = AS.buildAircraft(doc, spec)
doc.recompute()
plane, surfaces = result["plane"], result["surfaces"]
check("the plane has its name and its description, and holds the three surfaces", plane.Label == "Trainer" and plane.Description == "A high-wing trainer" and set(surfaces) == {"wing", "stabiliser", "fin"} and len(plane.Wings) == 3, (plane.Label, list(surfaces)))
check("the roles are wing, stabiliser, fin; the fin is one surface, the others a half and its mirror image", surfaces["wing"].Role == "wing" and surfaces["stabiliser"].Role == "stabiliser" and surfaces["fin"].Role == "fin" and surfaces["fin"].Symmetric is False and surfaces["wing"].Symmetric is True)
half = sum(PE.geometryOf(surfaces["wing"], p)["span"] for p in surfaces["wing"].WingPanels)
check("the wing is as wide as the target span (half span x 2 = 1600 mm)", near(2 * half, 1600.0, 0.5), 2 * half)
points = AS.pointsOf(spec)
stab_frame, fin_frame = WF.frameOf(surfaces["stabiliser"]), WF.frameOf(surfaces["fin"])
check("the stabiliser frame is at its anchor point and not turned, the fin frame points up from its own", near((stab_frame.Placement.Base - V(points["stabiliser"][0], 0, points["stabiliser"][1])).Length, 0.0) and near(stab_frame.Placement.Rotation.Angle, 0.0) and near((fin_frame.Placement.Rotation.multVec(V(0, 1, 0)) - V(0, 0, 1)).Length, 0.0, 1e-9) and WF.frameOf(surfaces["wing"]) is not None and near(WF.frameOf(surfaces["wing"]).Placement.Base.Length, 0.0) and near(WF.frameOf(surfaces["wing"]).Placement.Rotation.Angle, 0.0))
fin_tip = tipOf(surfaces["fin"])
check("the tip of the fin is above its root by its height (224 mm)", near(fin_tip.z, 224.0, 1.0), fin_tip)
check("the fuselage length is from the nose to the end of the tail", near(float(plane.fuselageLength), points["stabiliser"][0] + AS.defaultRows("stabiliser", 1600.0)[0]["root_chord"] + 0.3 * 1600.0, 1.0), float(plane.fuselageLength))
from airplanedesign.modules.airPlanePlans import planImages as PI
check("the aircraft shows in its tree the FRAMES of its three surfaces (not the surfaces inside them), and each surface still belongs to the aircraft", WF.frameOf(surfaces["wing"]) in plane.Group and surfaces["wing"] not in plane.Group and stab_frame in plane.Group and fin_frame in plane.Group and surfaces["stabiliser"] not in plane.Group and surfaces["fin"] not in plane.Group and PI.planeOf(surfaces["stabiliser"]) is plane and PI.planeOf(surfaces["fin"]) is plane, [o.Label for o in plane.Group])
check("the spec is kept in the plane (JSON) to reopen the wizard on it", json.loads(plane.AircraftSpec)["name"] == "Trainer")
check("nothing is invalid", not [o.Name for o in doc.Objects if not o.isValid()], [o.Name for o in doc.Objects if not o.isValid()])
doc.undo()
doc.recompute()
check("ONE undo takes the whole aircraft away", not [o for o in doc.Objects if o.TypeId.startswith("Part::") or o.Name.lower().startswith("plane") or "Wing" in o.Name], [o.Name for o in doc.Objects][:6])
FreeCAD.closeDocument(doc.Name)

# ---- a V tail, and what was read on the plans wins
doc = FreeCAD.newDocument("aircraft_b")
spec = AS.newSpec()
spec.update({"name": "Glider", "span": 2000.0, "tail": "v", "vangle": 35.0})
spec["profiles"]["vtail"] = "NACA 0008"
spec["points"] = {"nose": (-500.0, 20.0), "wing": (100.0, 30.0), "vtail": (1300.0, 60.0)}  # read on the profile
spec["planforms"] = {"wing": [{"span": 400, "root_chord": 200, "tip_chord": 180, "sweep": 10, "dihedral": 0, "twist": 0, "ribs": 3},
                              {"span": 600, "root_chord": 180, "tip_chord": 90, "sweep": 40, "dihedral": 30, "twist": 0, "ribs": 3}]}
result = AS.buildAircraft(doc, spec)
doc.recompute()
plane, surfaces = result["plane"], result["surfaces"]
check("a V tail has the wing and ONE tail surface (no fin)", set(surfaces) == {"wing", "vtail"} and len(plane.Wings) == 2)
check("what was read on the plans is used: the two panels of the wing", len(surfaces["wing"].WingPanels) == 2 and near(PE.geometryOf(surfaces["wing"], surfaces["wing"].WingPanels[1])["span"], 600.0))
vframe = WF.frameOf(surfaces["vtail"])
check("the V tail is a stabiliser surface (symmetric, so its mirror makes the V) turned by the angle of the V about X", surfaces["vtail"].Role == "stabiliser" and surfaces["vtail"].Symmetric is True and near(vframe.Placement.Rotation.Angle, 35.0 * 3.14159265 / 180.0, 1e-6))
tail_tip = tipOf(surfaces["vtail"])
length = AS.defaultRows("vtail", 2000.0)[0]["span"]
check("the tip of each half is up and out: y = L cos 35, z = L sin 35 above the root (the V rises)", near(tail_tip.y, length * 0.81915, 1.0) and near(tail_tip.z - (60.0 - 30.0), length * 0.57358, 1.0), tail_tip)
check("the anchor points are relative to the root of the wing (the origin): the V tail root is at x = 1200, z = 30", near(vframe.Placement.Base.x, 1200.0) and near(vframe.Placement.Base.z, 30.0), vframe.Placement.Base)
check("the wing is in a frame like the others, at the origin and not turned", WF.frameOf(surfaces["wing"]) is not None and near(WF.frameOf(surfaces["wing"]).Placement.Base.Length, 0.0) and near(WF.frameOf(surfaces["wing"]).Placement.Rotation.Angle, 0.0))
FreeCAD.closeDocument(doc.Name)

# ---- the place a surface was read at on its own plan wins over a point clicked on another view
doc = FreeCAD.newDocument("aircraft_d")
spec = AS.newSpec()
spec["span"] = 2000.0
spec["points"] = {"nose": (-400.0, 0.0), "wing": (100.0, 10.0), "stabiliser": (999.0, 50.0), "fin": (999.0, 10.0)}  # the profile says x = 999 for both tail surfaces
spec["origins"] = {"wing": (500.0, 5.0, 0.0), "stabiliser": (2300.0, 5.0, 0.0), "fin": (1900.0, 0.0, 60.0)}  # the top plan: 1800 behind the wing; the profile: the fin at x = 1900, z = 60
got = AS.pointsOf(spec)
check("a stabiliser read on the top plan is put at its distance from the wing on that plan (1800 behind), at the height the profile gave", near(got["stabiliser"][0], 100.0 + 1800.0) and near(got["stabiliser"][1], 50.0), got["stabiliser"])
check("a fin read on the profile is put at the point where it was read there", near(got["fin"][0], 1900.0) and near(got["fin"][1], 60.0), got["fin"])
result = AS.buildAircraft(doc, spec)
check("the frames follow: stabiliser at x = 1800 and z = 40 from the wing root, fin at x = 1800 and z = 50", near(WF.frameOf(result["surfaces"]["stabiliser"]).Placement.Base.x, 1800.0) and near(WF.frameOf(result["surfaces"]["stabiliser"]).Placement.Base.z, 40.0) and near(WF.frameOf(result["surfaces"]["fin"]).Placement.Base.x, 1800.0) and near(WF.frameOf(result["surfaces"]["fin"]).Placement.Base.z, 50.0), (WF.frameOf(result["surfaces"]["stabiliser"]).Placement.Base, WF.frameOf(result["surfaces"]["fin"]).Placement.Base))
FreeCAD.closeDocument(doc.Name)

# ---- reopen and regenerate: the spec is read back, the surfaces are replaced, the plans stay, one undo takes the regeneration back
doc = FreeCAD.newDocument("aircraft_e")
doc.UndoMode = 1
spec = AS.newSpec()
spec.update({"name": "Regen", "span": 1800.0})
spec["points"] = {"nose": (-300.0, 0.0), "wing": (100.0, 10.0), "stabiliser": (1000.0, 30.0), "fin": (980.0, 10.0)}
spec["planforms"] = {"wing": [{"span": 500, "root_chord": 260, "tip_chord": 180, "sweep": 20, "dihedral": 0, "twist": 0, "ribs": 3}]}
first = AS.buildAircraft(doc, spec)
doc.recompute()
plane = first["plane"]
back = AS.loadSpec(plane)
check("the spec comes back from the plane: the same fields, the points as tuples, the planforms as rows", back["name"] == "Regen" and back["span"] == 1800.0 and back["points"]["wing"] == (100.0, 10.0) and back["planforms"]["wing"][0]["span"] == 500 and back["tail"] == "conventional", back)
no_spec = FreeCAD.newDocument("aircraft_f")
from airplanedesign.modules.airPlanePlane import planeCommand as PLC2
check("a plane that the wizard did not make has no spec", AS.loadSpec(PLC2.createPlane(no_spec)) is None)
FreeCAD.closeDocument(no_spec.Name)
plans_group = PI.plansGroup(doc, plane=plane)
count_before = len(doc.Objects)
again = AS.buildAircraft(doc, back, plane)
doc.recompute()
check("regenerating with the same spec leaves the same number of objects (nothing leaks, nothing is lost) and the same aircraft", len(doc.Objects) == count_before and again["plane"] is plane and len(plane.Wings) == 3 and plans_group in plane.Group, (count_before, len(doc.Objects)))
changed = AS.loadSpec(plane)
changed.update({"span": 2400.0, "tail": "v", "vangle": 30.0, "description": "now with a V tail"})
changed["profiles"]["vtail"] = "NACA 0010"
old_names = {o.Name for o in doc.Objects}
regenerated = AS.buildAircraft(doc, changed, plane)
doc.recompute()
check("regenerated with a V tail: the aircraft is the same plane, it holds the wing and a V tail, no fin, its description is the new one", regenerated["plane"] is plane and set(regenerated["surfaces"]) == {"wing", "vtail"} and len(plane.Wings) == 2 and plane.Description == "now with a V tail" and not [o for o in doc.Objects if o.Label == "Fin frame" or o.Label.startswith("Fin")], [o.Label for o in plane.Group])
check("the plans group stayed in the aircraft through the regeneration", plans_group.Name in [o.Name for o in plane.Group] and doc.getObject(plans_group.Name) is not None)
check("the spec kept in the plane is the new one", json.loads(plane.AircraftSpec)["tail"] == "v" and json.loads(plane.AircraftSpec)["span"] == 2400.0)
check("nothing is invalid after the regeneration", not [o.Name for o in doc.Objects if not o.isValid()], [o.Name for o in doc.Objects if not o.isValid()])
doc.undo()
doc.recompute()
check("ONE undo takes the regeneration back: the conventional aircraft with its fin again", {o.Name for o in doc.Objects} == old_names and len(plane.Wings) == 3 and json.loads(plane.AircraftSpec)["tail"] == "conventional", (len(doc.Objects), len(old_names)))
FreeCAD.closeDocument(doc.Name)

# ---- a wrong spec builds nothing
doc = FreeCAD.newDocument("aircraft_c")
bad = AS.newSpec()
bad["planforms"] = {"fin": [{"span": 0, "root_chord": 100, "tip_chord": 80, "sweep": 0, "dihedral": 0, "twist": 0, "ribs": 2}]}
before = len(doc.Objects)
try:
    AS.buildAircraft(doc, bad)
    check("a fin of span 0 is refused", False, "no error")
except AS.SpecError as exc:
    check("a fin of span 0 is refused with the surface named", "fin" in str(exc).lower(), exc)
check("... and the document holds nothing of the aircraft (the step was aborted)", len(doc.Objects) == before, [o.Name for o in doc.Objects][:5])
try:
    AS.buildAircraft(doc, dict(AS.newSpec(), span=3))
    check("a span of 3 mm is refused", False, "no error")
except AS.SpecError:
    check("a span of 3 mm is refused", True)
FreeCAD.closeDocument(doc.Name)

# ---- the moving parts the wizard proposes (roadmap 8.6.3)
from airplanedesign.modules.airPlaneStructure import structure as ST


def moving(wing):
    return sorted("pivot" if getattr(e, "Pivot", False) else e.Kind for e in ST.elements(wing) if getattr(e, "Pivot", False) or "Gap" in e.PropertiesList)


doc = FreeCAD.newDocument("moving")
spec = dict(AS.newSpec(), moving={"wing": ["aileron", "flap"], "stabiliser": "elevator", "fin": "allmoving", "vtail": "elevator"})
result = AS.buildAircraft(doc, spec)
got = {surface: moving(wing) for surface, wing in result["surfaces"].items()}
check("ailerons and flaps on the wing, an elevator on the stabiliser, an all-moving fin", got == {"wing": ["aileron", "flap"], "stabiliser": ["elevator"], "fin": ["pivot"]} and not result["warnings"]
      and not [o.Name for o in doc.Objects if "Invalid" in o.State], (got, result["warnings"]))
check("the spec keeps the choice", AS.loadSpec(result["plane"])["moving"] == spec["moving"])
again = AS.buildAircraft(doc, dict(spec, tail="v"), result["plane"])
got = {surface: moving(wing) for surface, wing in again["surfaces"].items()}
check("regenerated with a V tail: an elevator on it, no orphan of the first moving parts", got == {"wing": ["aileron", "flap"], "vtail": ["elevator"]}
      and len([o for o in doc.Objects if "Control" in o.PropertiesList]) == 9, (got, len([o for o in doc.Objects if "Control" in o.PropertiesList])))
doc.undo()
check("one undo gives the first aircraft back", moving(result["surfaces"]["fin"]) == ["pivot"])
swept = dict(spec, planforms={"stabiliser": [{"span": 300.0, "root_chord": 100.0, "tip_chord": 80.0, "sweep": 600.0, "dihedral": 0.0, "twist": 0.0, "ribs": 5}]},
             moving={"wing": [], "stabiliser": "allmoving", "fin": "", "vtail": ""})
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.newDocument("swept")
result = AS.buildAircraft(doc, swept)
check("a moving part that cannot be made: the aircraft is built and a warning says why", len(result["surfaces"]) == 3 and len(result["warnings"]) == 1 and not moving(result["surfaces"]["stabiliser"]), result["warnings"])
FreeCAD.closeDocument(doc.Name)

# ---- the fuselage step (roadmap 8.7.4b): made with the aircraft, the surfaces on it, formers and stringers, one undo step
from airplanedesign import automation as A
from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO
from airplanedesign.modules.airPlaneFuselage import fuselageStructure as FS

doc = FreeCAD.newDocument("withfuselage")
doc.UndoMode = 1
result = A.build_aircraft({"fuselage": {"make": True}}, document=doc.Name)
body = doc.getObject(result.get("fuselage") or "") if result.get("ok") else None
check("an aircraft with its fuselage: the seats cut, formers and stringers, no warning", body is not None and FO.seatedSurfaces(body) and FS.formersOf(body)
      and FS.stringersOf(body) and not result["warnings"] and not result["invalid"], result)
doc.undo()
check("one undo takes the whole aircraft back", not doc.Objects, [o.Name for o in doc.Objects])
FreeCAD.closeDocument(doc.Name)

doc = FreeCAD.newDocument("outlines")
outlines = {"top": [[0, 40], [200, 100], [600, 90], [1100, 30]], "bottom": [[0, 20], [200, -80], [600, -60], [1100, 0]], "side": [[0, 500], [200, 580], [600, 570], [1100, 510]]}
result = A.build_aircraft({"fuselage": {"make": True, "outlines": outlines, "structure": False, "seats": False}}, document=doc.Name)
body = doc.getObject(result.get("fuselage") or "") if result.get("ok") else None
box = body.Shape.optimalBoundingBox(False) if body is not None else None  # the loose box holds the poles of the surface
check("the outlines read on the plans give its shape: 1100 long, 160 wide or a little more, centred, from the nose", box is not None and abs(box.XLength - 1100) < 5 and 150 < box.YLength < 200
      and abs(box.YMin + box.YMax) < 1 and not FS.formersOf(body) and not result["invalid"], (result, box))
again = A.build_aircraft({"fuselage": {"outlines": {}, "structure": True}}, plane=result["plane"], document=doc.Name)
check("regenerated: one fuselage, the plain one, with its structure", again.get("ok") and len(FO.fuselagesOf(doc.getObject(again["plane"]))) == 1 and again["fuselage"]
      and FS.formersOf(doc.getObject(again["fuselage"])) and not again["invalid"], again)
FreeCAD.closeDocument(doc.Name)

# ---- a new version beside the existing aircraft (roadmap 8.7.9)
from airplanedesign.modules.airPlanePlans import planImages as PI

doc = FreeCAD.newDocument("versions")
doc.UndoMode = 1
first = A.build_aircraft({"name": "Trainer"}, document=doc.Name)
import tempfile

from PySide import QtGui

image = QtGui.QImage(200, 100, QtGui.QImage.Format_RGB32)
image.fill(0xffffff)
path = os.path.join(tempfile.mkdtemp(), "top.png")
image.save(path)
PI.addPlanImage(doc, "top", path, plane=doc.getObject(first["plane"]))
picks = {"scale": {"what": "", "points": [["top", 10.0, 20.0], ["top", 190.0, 20.0]]}}
old = doc.getObject(first["plane"])
count = len(doc.Objects)
second = A.build_aircraft({"span": 2000.0, "picks": picks}, plane=first["plane"], document=doc.Name, new_version=True)
new = doc.getObject(second.get("plane") or "")
check("a new version: a second aircraft, the first one kept and hidden", second.get("ok") and new is not None and new.Name != old.Name and new.Label == "Trainer 2"
      and len(old.Wings) == 3 and len(new.Wings) == 3 and not old.Visibility and not second["invalid"], second)
check("it has copies of the plans and keeps the points clicked on them", set(PI.plans(doc, new)) == set(PI.plans(doc, old)) == {"top"} and PI.plans(doc, new)["top"].Name != PI.plans(doc, old)["top"].Name
      and A.aircraft_spec(second["plane"], document=doc.Name)["spec"]["picks"] == picks, (PI.plans(doc, new), PI.plans(doc, old)))
doc.undo()
check("one undo takes the new version away and shows the first again", len(doc.Objects) == count and old.Visibility, (len(doc.Objects), count))
check("a new version needs an aircraft to start from", not A.build_aircraft({}, document=doc.Name, new_version=True)["ok"])
FreeCAD.closeDocument(doc.Name)

print("AIRCRAFT WIZARD DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
