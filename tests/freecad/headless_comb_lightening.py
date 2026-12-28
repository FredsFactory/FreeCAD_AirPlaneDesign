"""Lightening holes in the web of a comb (roadmap 8.4b.3), in ``freecadcmd``: on a wing with ribs 3 mm thick and a comb between them, each bay (the web from one slot to the next)
gets its holes: circle, oblong, rounded rectangle, rectangle, and the profile shape that follows the outline of the bay. The holes keep ``MinMaterial`` to the edges of the bay
and to each other, a bigger margin leaves more material, a hole that cannot keep it is reduced or left out, the body stays valid (cut in parts with teeth, cut by the edges of
the wing, saved and reopened) and a comb saved before has no hole.

    freecadcmd tests/freecad/headless_comb_lightening.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD

import airplanedesign.modules.airPlaneStructure.combLightening as CL
import airplanedesign.modules.airPlaneStructure.lightening as LT
import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wizardBuild as WB

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def body_of(doc, comb):
    return next(o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingCombBody" and o.Comb is comb)


try:
    doc = FreeCAD.newDocument("comb_lightening")
    wing = WB.buildWing(doc, [{"span": 600, "root_chord": 250, "tip_chord": 200, "ribs": 4}], profile="NACA 2412")  # the ribs are 3 mm thick by default
    doc.recompute()
    comb = ST.addComb(wing, chord=40.0, width=2.0)
    comb.Orientation = "chord"
    doc.recompute()
    body = body_of(doc, comb)
    bays = len(body.Ribs) - 1
    v0 = body.Shape.Volume
    check("a comb has no hole until a shape is chosen (HoleShape none)", comb.HoleShape == "none" and CL.report(comb) == [] and v0 > 0 and bays >= 4, (comb.HoleShape, v0, bays))

    margin = 3.0
    removed_by = {}
    for shape in ("circle", "oblong", "rounded", "rectangle", "profile"):
        comb.HoleShape = shape
        comb.MinMaterial = margin
        doc.recompute()
        rows = CL.report(comb)
        removed_area = sum(r["removed"] for r in rows)
        removed_volume = v0 - body.Shape.Volume
        removed_by[shape] = removed_volume
        check("%s: one row per bay, a hole in each, the body is valid and lighter" % shape, len(rows) == bays and all(r["holes"] == 1 for r in rows) and body.Shape.isValid() and removed_volume > 1.0 and invalid(doc) == [], (len(rows), [r["holes"] for r in rows], removed_volume, invalid(doc)))
        check("%s: the volume taken out is the area of the holes x the thickness of the web (2 mm), give or take the slant of the web" % shape, abs(removed_volume - removed_area * 2.0) <= 0.25 * removed_volume, (removed_volume, removed_area * 2.0))
        worst = None
        for row in rows:
            for hole in row["faces"]:
                d = LT.marginBetween(hole, [row["outline"].OuterWire])
                worst = d if worst is None else min(worst, d)
        check("%s: every hole keeps the margin (%.0f mm) to the edges of its bay" % (shape, margin), worst is not None and worst >= margin - 0.05, worst)
    check("the profile shape takes out the most (it uses all the room), the circle the least", removed_by["profile"] > removed_by["rounded"] > removed_by["circle"], removed_by)

    # the number of holes in a bay, the margin
    comb.HoleShape, comb.HolesPerBay = "rounded", 3
    doc.recompute()
    rows = CL.report(comb)
    check("three holes in a bay: three in each, none closer than the margin to another", all(r["holes"] == 3 for r in rows) and all(LT.marginBetween(a, [b]) >= margin - 0.05 for r in rows for i, a in enumerate(r["faces"]) for b in r["faces"][i + 1:]), [r["holes"] for r in rows])
    comb.HolesPerBay = 1
    doc.recompute()
    first = CL.remainingFraction(comb)
    comb.MinMaterial = 12.0
    doc.recompute()
    bigger = CL.remainingFraction(comb)
    check("a bigger margin leaves more material", first is not None and bigger is not None and bigger > first and 0 < first < 1, (first, bigger))
    comb.MinMaterial = 200.0
    doc.recompute()
    check("a margin that no bay can keep makes no hole, the body is the plain comb and nothing is invalid", abs(body.Shape.Volume - v0) < 1e-6 and all(r["holes"] == 0 and r["left_out"] >= 1 for r in CL.report(comb)) and invalid(doc) == [], (body.Shape.Volume, v0))
    comb.MinMaterial = margin
    comb.HoleHeightFraction = 150.0  # asked taller than the web: reduced to keep the margin
    comb.HoleShape = "rounded"
    doc.recompute()
    rows = CL.report(comb)
    worst = min(LT.marginBetween(h, [r["outline"].OuterWire]) for r in rows for h in r["faces"])
    check("a hole asked taller than the web is reduced and keeps the margin", all(r["reduced"] >= 1 for r in rows) and worst >= margin - 0.05, (worst, [r["reduced"] for r in rows]))
    comb.HoleHeightFraction = 60.0

    # the body with holes, cut in parts with teeth, and cut by the edge of the wing
    comb.HoleShape = "profile"
    comb.SplitAt = [300.0]
    doc.recompute()
    parts = [s for sub in body.Shape.SubShapes for s in sub.Solids]
    check("cut in two parts with teeth, the body keeps its holes and is valid", len(body.Shape.SubShapes) == 2 and len(parts) >= 2 and body.Shape.isValid() and invalid(doc) == [], (len(body.Shape.SubShapes), invalid(doc)))
    comb.SplitAt = []
    comb.Orientation, comb.Position, comb.RootX = "perpendicular", 240.0, 0.0  # goes out of the wing by the trailing edge
    doc.recompute()
    check("a comb that leaves the wing is cut by the edge and keeps its holes: valid body, nothing invalid", body.Shape.isValid() and body.Shape.Volume > 0 and invalid(doc) == [], invalid(doc))
    comb.Orientation, comb.ChordPosition = "chord", 40.0
    comb.HoleShape = "oblong"
    doc.recompute()

    # saved, reopened; a comb of before has none
    path = os.path.join(tempfile.mkdtemp(), "comb_lightening.FCStd")
    volume = body.Shape.Volume
    comb_name = comb.Name
    doc.saveAs(path)
    FreeCAD.closeDocument(doc.Name)
    doc = FreeCAD.openDocument(path)
    doc.recompute()
    comb = doc.getObject(comb_name)
    body = body_of(doc, comb)
    check("reopened: the shape, the margin and the holes are there", comb.HoleShape == "oblong" and abs(float(comb.MinMaterial) - margin) < 1e-9 and abs(body.Shape.Volume - volume) < 1e-3, (comb.HoleShape, body.Shape.Volume, volume))
    for prop in ("HoleShape", "HolesPerBay", "HoleHeightFraction", "HoleCornerRadius", "MinMaterial"):
        comb.removeProperty(prop)
    body.touch()
    doc.recompute()
    check("a comb of before the holes has none: it is the plain comb", not CL.active(comb) and abs(body.Shape.Volume - v0) < 1.0, (body.Shape.Volume, v0))
    comb.Proxy.onDocumentRestored(comb)
    doc.recompute()
    check("and it gets its properties back, with no hole", comb.HoleShape == "none" and comb.HolesPerBay == 1 and abs(float(comb.MinMaterial) - 3.0) < 1e-9)
    FreeCAD.closeDocument(doc.Name)
except Exception:
    traceback.print_exc()
    failures.append("exception")

print("COMB LIGHTENING DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
