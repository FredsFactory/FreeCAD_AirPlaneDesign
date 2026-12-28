"""The lightening pattern of the ribs (roadmap 8.4b.2), in ``freecadcmd``: a wing with a spar, a ``WingLightening`` between two chord positions. Each rib gets its holes, which
keep ``MinMaterial`` to the outline, to the slot of the spar and to each other; a bigger margin leaves more material; a margin no rib can keep makes no hole; a span range
covers only the ribs in it; a rib with a thickness gets the holes through it; save and reopen; remove.

    freecadcmd tests/freecad/headless_rib_lightening.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD

import airplanedesign.modules.airPlaneStructure.ribLightening as RL
import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wizardBuild as WB

failures = []

# these checks are about the geometry of FLAT ribs: the default thickness of 3 mm of a new panel (0.8.4b) is not what they measure
import airplanedesign.modules.airPlaneWing.wizardBuild as _WB_flat
import airplanedesign.modules.airPlaneWing.wpanelObject as _PO_flat

_WB_flat.DEFAULT_RIB_THICKNESS = _PO_flat.DEFAULT_RIB_THICKNESS = 0.0


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def ribsOf(wing):
    return list(dict.fromkeys(r for p in wing.WingPanels for r in p.Ribs))


def wires(shape):
    return [w for f in shape.Faces for w in f.Wires]


def key(wire):
    c = wire.BoundBox.Center
    return (round(wire.Length, 2), round(c.x, 1), round(c.z, 1))


def holes_of(rib, plain):
    """The wires of ``rib`` that the lightening made: those the rib without it (``plain``, a shape) does not have."""
    known = {key(w) for w in wires(plain)}
    return [w for w in wires(rib.Shape) if key(w) not in known]


def least_margin(rib, plain):
    """``(least distance from a hole to any other wire of its face, number of holes)``: the margin of remaining material, in mm."""
    holes = holes_of(rib, plain)
    best = None
    for hole in holes:
        for face in rib.Shape.Faces:
            for other in face.Wires:
                if key(other) == key(hole):
                    continue
                d = hole.distToShape(other)[0]
                best = d if best is None else min(best, d)
    return best, len(holes)


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


try:
    doc = FreeCAD.newDocument("ribs_lighten")
    wing = WB.buildWing(doc, [{"span": 600, "root_chord": 250, "tip_chord": 200, "ribs": 4}], profile="NACA 2412")
    doc.recompute()
    ribs = ribsOf(wing)
    spar = ST.addSpar(wing, kind="strip", start_chord=30.0, end_chord=30.0, width=3.0, height=20.0)
    doc.recompute()
    plain = {r.Name: r.Shape.copy() for r in ribs}
    check("the wing has ribs and a spar slot in them", len(ribs) >= 5 and all(spar in r.Cutouts for r in ribs), len(ribs))

    margin = 3.0
    light = ST.addLightening(wing, chord_from=40.0, chord_to=85.0, count=3, shape="rounded", height_fraction=60.0, corner_radius=3.0, min_material=margin)
    doc.recompute()
    check("the element is a structure element of the wing, listed on every rib of its range", light in ST.elements(wing) and all(light in r.Cutouts for r in ribs))
    check("nothing is invalid", invalid(doc) == [], invalid(doc))
    lighter = [r for r in ribs if r.Shape.Area < plain[r.Name].Area - 1e-6]
    check("the ribs are lighter (a very thin tip rib may take no hole)", len(lighter) >= len(ribs) - 1, [(r.Label, r.Shape.Area, plain[r.Name].Area) for r in ribs])

    worst, counts = None, []
    for rib in lighter:
        d, n = least_margin(rib, plain[rib.Name])
        counts.append(n)
        if d is not None:
            worst = d if worst is None else min(worst, d)
    check("every lightened rib has holes, never more than asked", counts and all(0 < n <= 3 for n in counts), counts)
    check("the holes keep the margin to the outline, the spar slot and each other", worst is not None and worst >= margin - 0.05, worst)

    rows = RL.report(light)
    fraction = RL.remainingFraction(light)
    check("the report has one row per rib and the remaining fraction is between 0 and 1", len(rows) == len(ribs) and fraction is not None and 0.0 < fraction < 1.0, (len(rows), fraction))
    check("the report agrees with the shapes (area removed)", abs(sum(r["removed"] for r in rows) - sum(plain[r.Name].Area - r.Shape.Area for r in ribs)) < 1e-3, (sum(r["removed"] for r in rows), sum(plain[r.Name].Area - r.Shape.Area for r in ribs)))

    # the margin
    light.MinMaterial = 9.0
    doc.recompute()
    bigger = RL.remainingFraction(light)
    check("a bigger margin leaves more material", bigger > fraction, (fraction, bigger))
    light.MinMaterial = 40.0
    doc.recompute()
    check("a margin that no rib can keep makes no hole and breaks nothing", abs(RL.remainingFraction(light) - 1.0) < 1e-9 and invalid(doc) == [], RL.remainingFraction(light))
    light.MinMaterial = margin
    doc.recompute()

    # the shapes
    for shape in ("circle", "oblong", "rectangle"):
        light.HoleShape = shape
        doc.recompute()
        rest = RL.remainingFraction(light)
        check("the %s holes lighten the ribs and break nothing" % shape, rest is not None and rest < 1.0 and invalid(doc) == [], rest)
    # the shape that follows the profile
    light.HoleShape, light.Count, light.ChordFrom, light.ChordTo = "profile", 2, 40.0, 85.0
    doc.recompute()
    rest_profile = RL.remainingFraction(light)
    check("the profile holes lighten the ribs and break nothing", rest_profile is not None and rest_profile < 1.0 and invalid(doc) == [], rest_profile)
    worst_p, counts_p = None, []
    for rib in ribs:
        d, n = least_margin(rib, plain[rib.Name])
        counts_p.append(n)
        if d is not None:
            worst_p = d if worst_p is None else min(worst_p, d)
    check("they keep the margin to the outline, the spar slot and each other", worst_p is not None and worst_p >= margin - 0.05 and max(counts_p) >= 1, (worst_p, counts_p))
    light.HoleShape, light.Count = "rounded", 3
    doc.recompute()
    rest_rounded = RL.remainingFraction(light)
    light.HoleShape, light.Count = "profile", 2
    doc.recompute()
    check("they take out more than rounded holes (they use all the room)", RL.remainingFraction(light) < rest_rounded, (RL.remainingFraction(light), rest_rounded))
    light.HoleShape, light.Count, light.ChordFrom, light.ChordTo = "rounded", 3, 40.0, 85.0
    doc.recompute()

    # a span range
    ys = sorted(r.Placement.Base.y for r in ribs)
    light.YStart, light.YEnd = ys[1] - 1.0, ys[2] + 1.0
    ST.syncWing(wing)
    inside = [r for r in ribs if ys[1] - 1.0 <= r.Placement.Base.y <= ys[2] + 1.0]
    outside = [r for r in ribs if r not in inside]
    check("a span range lightens only the ribs in it", all(r.Shape.Area < plain[r.Name].Area - 1e-6 for r in inside) and all(abs(r.Shape.Area - plain[r.Name].Area) < 1e-6 for r in outside), [(r.Label, r.Shape.Area - plain[r.Name].Area) for r in ribs])
    check("... and the other ribs no longer list it", all(light in r.Cutouts for r in inside) and not any(light in r.Cutouts for r in outside))
    light.YStart, light.YEnd = 0.0, 1.0e4
    ST.syncWing(wing)
    check("syncWing gives the element back to every rib of its range", all(light in r.Cutouts for r in ribs))

    # a rib with a thickness: the holes go through it
    for r in ribs:
        r.Thickness = 3.0
    doc.recompute()
    with_holes = [r.Shape.Volume for r in ribs]
    light.Count = 0
    doc.recompute()
    without = [r.Shape.Volume for r in ribs]
    light.Count = 3
    doc.recompute()
    check("ribs with a thickness lose volume through the holes and stay valid solids", sum(with_holes) < sum(without) and all(r.Shape.isValid() and r.Shape.Volume > 0 for r in ribs) and invalid(doc) == [], (sum(with_holes), sum(without)))
    for r in ribs:
        r.Thickness = 0.0
    doc.recompute()

    # the holes keep away from the other things in the rib: the spar and the wing key, in a thin rib and in a rib with a thickness
    check("a new lightening starts at 0 % of the chord by default", abs(ST.addLightening(wing).ChordFrom) < 1e-9)
    ST.remove(wing, [e for e in ST.elements(wing) if type(e.Proxy).__name__ == "WingLightening"][-1])
    key = ST.addKey(wing, chord_position=45.0, length=400.0, sleeve_length=0.0)
    doc.recompute()
    light.ChordFrom, light.ChordTo, light.Count = 0.0, 85.0, 3
    for shape, thick in (("rounded", 0.0), ("rounded", 3.0), ("profile", 0.0), ("profile", 3.0), ("circle", 3.0)):
        light.HoleShape = shape
        for r in ribs:
            r.Thickness = thick
        doc.recompute()
        nearest, seen = None, 0
        for row in RL.report(light):
            rib = next(r for r in ribs if r.Label == row["rib"])
            others = list(key.Proxy.ribSection(key, rib)) + list(spar.Proxy.ribSection(spar, rib))
            for hole in row["faces"]:
                seen += 1
                for other in others:
                    d = hole.distToShape(other)[0]
                    nearest = d if nearest is None else min(nearest, d)
        key_there = [r for r in ribs if key.Proxy.ribSection(key, r)]
        check("%s holes, rib thickness %g: %d holes in the ribs, none nearer than the margin to the key or the spar (%.2f mm)" % (shape, thick, seen, nearest if nearest is not None else -1), seen > 0 and key_there and nearest is not None and nearest >= margin - 0.05 and invalid(doc) == [], (seen, nearest, invalid(doc)))
        if thick:
            check("... a rib with a thickness is still one valid solid, the key cut as well", all(r.Shape.isValid() and r.Shape.Volume > 0 for r in ribs))
    for r in ribs:
        r.Thickness = 0.0
    ST.remove(wing, key)
    light.HoleShape, light.ChordFrom, light.ChordTo = "rounded", 40.0, 85.0
    doc.recompute()

    # save and reopen
    path = os.path.join(tempfile.mkdtemp(), "ribs_lighten.FCStd")
    area_before = sum(r.Shape.Area for r in ribs)
    wing_name = wing.Name
    doc.saveAs(path)
    FreeCAD.closeDocument(doc.Name)
    doc = FreeCAD.openDocument(path)
    doc.recompute()
    wing = doc.getObject(wing_name)
    light = next(o for o in ST.elements(wing) if type(o.Proxy).__name__ == "WingLightening")
    ribs = ribsOf(wing)
    check("reopened: the element, its values and the holes are there", abs(sum(r.Shape.Area for r in ribs) - area_before) < 1e-3 and light.HoleShape == "rounded" and abs(float(light.MinMaterial) - margin) < 1e-9, (sum(r.Shape.Area for r in ribs), area_before))

    # remove
    ST.remove(wing, light)
    check("removing the element gives the ribs their material back and leaves no link", all(abs(r.Shape.Area - plain[r.Name].Area) < 1e-3 for r in ribs) and not any(c.Name.startswith("WingLightening") for r in ribs for c in r.Cutouts))
    FreeCAD.closeDocument(doc.Name)
except Exception:
    traceback.print_exc()
    failures.append("exception")

print("RIB LIGHTENING DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
