"""Lightening holes (roadmap 8.4b.1), in ``freecadcmd``: the four shapes (circle, oblong, rounded rectangle, rectangle) and their areas, the margin of remaining material
(to the outline, to an obstacle, between holes), a hole reduced or refused when the margin cannot be kept, the remaining fraction, and a ``WingCutout`` of each shape in a
real rib (saved and reopened; a document of before 0.8.4b keeps its rectangle).

    freecadcmd tests/freecad/headless_lightening.py        # prints PASS / FAIL lines and ALL OK
"""
import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import Part

import airplanedesign.modules.airPlaneRib.ribObject as RO
import airplanedesign.modules.airPlaneStructure.cutout as CU
import airplanedesign.modules.airPlaneStructure.lightening as LT
from airplanedesign.paths import PROFILE_DIR

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def near(a, b, tol=1e-3):
    return abs(a - b) <= tol


def box(x0, z0, x1, z1):
    pts = [FreeCAD.Vector(x0, 0, z0), FreeCAD.Vector(x1, 0, z0), FreeCAD.Vector(x1, 0, z1), FreeCAD.Vector(x0, 0, z1)]
    return Part.Face(Part.makePolygon(pts + [pts[0]]))


def lens(chord=250.0, thickness=0.12, n=60):
    """A symmetric profile (NACA 00xx formula) as a polygon face: a rib shape without the interface."""
    xs = [chord * (1 - math.cos(math.pi * i / n)) / 2 for i in range(n + 1)]

    def z(x):
        t = x / chord
        return 5 * thickness * chord * (0.2969 * math.sqrt(t) - 0.1260 * t - 0.3516 * t ** 2 + 0.2843 * t ** 3 - 0.1036 * t ** 4)

    top = [FreeCAD.Vector(x, 0, z(x)) for x in xs]
    bottom = [FreeCAD.Vector(x, 0, -z(x)) for x in reversed(xs[1:-1])]
    pts = top + bottom
    return Part.Face(Part.makePolygon(pts + [pts[0]]))


# ---- the shapes and their areas
w, h, r = 40.0, 20.0, 6.0
check("a circle: the diameter is the width, the height is ignored", near(LT.outline("circle", 0, 0, 30, 5).Area, math.pi * 15 ** 2, 0.1))
check("a rectangle", near(LT.outline("rectangle", 0, 0, w, h).Area, w * h))
check("a rounded rectangle: w h - (4 - pi) r^2", near(LT.outline("rounded", 0, 0, w, h, r).Area, w * h - (4 - math.pi) * r * r, 0.05))
check("an oblong: a rectangle and two half circles", near(LT.outline("oblong", 0, 0, w, h).Area, (w - h) * h + math.pi * (h / 2) ** 2, 0.05))
check("a rounded rectangle with a radius of 0 is a rectangle", near(LT.outline("rounded", 0, 0, w, h, 0).Area, w * h))
check("a radius larger than half of the short side is cut down to it (a slot)", near(LT.outline("rounded", 0, 0, w, h, 50).Area, LT.outline("oblong", 0, 0, w, h).Area, 0.05))
faces = [LT.outline(s, 7, -3, w, h, r) for s in LT.SHAPES]
check("every outline is one valid face at the asked centre", all(f.isValid() and near(f.CenterOfMass.x, 7, 1e-3) and near(f.CenterOfMass.z, -3, 1e-3) for f in faces))
for shape, width, height in (("triangle", 10, 10), ("circle", 0, 5), ("rectangle", 10, -1)):
    try:
        LT.outline(shape, 0, 0, width, height)
        check("%s %s x %s is refused" % (shape, width, height), False, "no error")
    except ValueError:
        check("%s %s x %s is refused" % (shape, width, height), True)

# ---- the margin: a plate 200 x 100 with a 'spar slot' obstacle across it
plate = box(0, -50, 200, 50)
slot = box(95, -50, 105, 50)
margin = 4.0
region = LT.allowedRegion(plate, margin, obstacles=[slot])
check("the allowed region accepts a hole at the margin from the outline and refuses one nearer", region is not None and LT.fits(LT.outline("circle", margin + 10, 0, 20), region) and not LT.fits(LT.outline("circle", margin + 9.5, 0, 20), region))
check("... and one nearer than the margin to the slot", LT.fits(LT.outline("circle", 95 - margin - 10, 0, 20), region) and not LT.fits(LT.outline("circle", 95 - margin - 9.5, 0, 20), region))
kept = LT.fitHole("circle", 50, 0, 40, 0, 0, region)
check("a hole that fits is kept whole", kept is not None and kept[1] == 1.0)
d_edge, d_slot = LT.marginBetween(kept[0], [plate.OuterWire]), LT.marginBetween(kept[0], [slot])
check("... and its margin to the outline and to the slot is respected", d_edge >= margin - 1e-3 and d_slot >= margin - 1e-3, (d_edge, d_slot))
big = LT.fitHole("circle", 50, 0, 120, 0, 0, region)  # 120 mm in a plate 100 mm high with a 4 mm margin
check("a hole that is too big is reduced about its centre", big is not None and 0.35 <= big[1] < 1.0, big and big[1])
check("... and the reduced hole keeps the margin", LT.marginBetween(big[0], [plate.OuterWire]) >= margin - 1e-2 and LT.marginBetween(big[0], [slot]) >= margin - 1e-2)
check("a hole that would have to shrink under the limit is refused", LT.fitHole("circle", 50, 0, 600, 0, 0, region) is None)
check("a hole centred on the slot is refused", LT.fitHole("rectangle", 100, 0, 30, 20, 0, region) is None)
region2 = LT.allowedRegion(plate, margin, obstacles=[slot], holes=[kept[0]])
near_hole = LT.fitHole("circle", 82, 0, 24, 0, 0, region2)  # between the first hole (30 to 70) and the slot (95): too close to both
check("a hole too close to another is reduced or refused, never closer than the margin", near_hole is None or LT.marginBetween(near_hole[0], [kept[0]]) >= margin - 1e-2, near_hole and LT.marginBetween(near_hole[0], [kept[0]]))
check("no margin: a hole may touch the outline but not leave it", LT.fits(LT.outline("circle", 10, 0, 20), LT.allowedRegion(plate, 0.0)) and not LT.fits(LT.outline("circle", 9, 0, 20), LT.allowedRegion(plate, 0.0)))
try:
    LT.allowedRegion(plate, -1.0)
    check("a negative margin is refused", False, "no error")
except ValueError:
    check("a negative margin is refused", True)
check("a margin larger than the plate leaves no region", LT.allowedRegion(plate, 60.0) is None)

# ---- the remaining fraction
c1 = LT.outline("circle", 50, 0, 40)
check("without holes everything is left", LT.remainingFraction(plate, []) == 1.0)
check("a circle: 1 - pi r^2 / A", near(LT.remainingFraction(plate, [c1]), 1 - math.pi * 20 ** 2 / (200 * 100), 1e-3))
c2 = LT.outline("circle", 60, 0, 40)  # overlaps the first
union = LT.remainingFraction(plate, [c1, c2])
check("holes that overlap are counted once", 1 - 2 * math.pi * 400 / 20000 < union < 1 - math.pi * 400 / 20000, union)
prof = lens()
hole = LT.outline("rounded", 100, 0, 40, 10, 4)
check("a profile: the fraction is that of its area", near(LT.remainingFraction(prof, [hole]), 1 - hole.Area / prof.Area, 1e-3))

# on a profile a hole asked too tall for the thickness is reduced and keeps the margin to the skin
reg = LT.allowedRegion(prof, 3.0)
got = LT.fitHole("rounded", 100, 0, 120, 30, 6, reg)
check("on a profile a hole is reduced to keep a 3 mm margin to the skin", got is not None and got[1] < 1.0 and LT.marginBetween(got[0], [prof.OuterWire]) >= 3.0 - 1e-2, got and (got[1], LT.marginBetween(got[0], [prof.OuterWire])))

# ---- a hole that follows the outer profile
import airplanedesign.modules.airPlaneStructure.ribLightening as RL

pts = [(v.Point.x, v.Point.z) for v in prof.OuterWire.Vertexes]
strip = LT.profileHole(pts, 3.0, 60.0, 180.0)
check("the profile hole is one valid face smaller than the profile", strip is not None and strip.isValid() and 0 < strip.Area < prof.Area)
gap = LT.marginBetween(strip, [prof.OuterWire])
check("it is nowhere nearer to the outline than the margin, and not much farther (it follows the profile)", 3.0 - 1e-6 <= gap <= 3.6, gap)
mid_thickness = RL._thickness(prof, 120.0)[1]
mid_hole = RL._thickness(strip, 120.0)[1]
check("its height follows the thickness of the profile (about 2 margins less)", mid_thickness - 2 * 4.2 <= mid_hole <= mid_thickness - 2 * 3.0, (mid_thickness, mid_hole))
check("the sides are at the asked chord positions", near(strip.BoundBox.XMin, 60.0, 1e-3) and near(strip.BoundBox.XMax, 180.0, 1e-3), (strip.BoundBox.XMin, strip.BoundBox.XMax))
check("the profile is too thin near the trailing edge for a hole", LT.profileHole(pts, 3.0, 240.0, 249.9) is None)
check("a margin that leaves no opening gives no hole", LT.profileHole(pts, 20.0, 60.0, 180.0) is None)
check("a wider margin makes a smaller hole", LT.profileHole(pts, 6.0, 60.0, 180.0).Area < strip.Area)
region_p = LT.allowedRegion(prof, 3.0)
fitted = LT.fitMade(lambda scale: LT.profileHole(pts, 3.0, 120.0 - 40.0 * scale, 120.0 + 40.0 * scale), region_p)
check("it passes the margin test of the region (no reduction needed)", fitted is not None and fitted[1] == 1.0, fitted and fitted[1])
slot_p = box(115, -20, 125, 20)  # a spar slot across the middle of the strip: the hole is reduced, or refused, never closer than the margin
region_s = LT.allowedRegion(prof, 3.0, obstacles=[slot_p])
fitted_s = LT.fitMade(lambda scale: LT.profileHole(pts, 3.0, 120.0 - 40.0 * scale, 120.0 + 40.0 * scale), region_s)
check("a strip centred on a slot is refused (the margin to the slot cannot be kept)", fitted_s is None)

# the four corners are rounded by the radius
sharp = LT.profileHole(pts, 3.0, 60.0, 180.0)
round4 = LT.profileHole(pts, 3.0, 60.0, 180.0, radius=4.0)
lost = sharp.Area - round4.Area
check("a radius rounds the four corners: the hole is a little smaller, by about 4 (4 - pi) r^2 / 4 each", round4.isValid() and 0.5 * (4 - math.pi) * 16 < lost < 1.6 * (4 - math.pi) * 16, lost)
check("the rounded hole is inside the sharp one and keeps the margin", round4.cut(sharp).Area < 1e-6 and LT.marginBetween(round4, [prof.OuterWire]) >= 3.0 - 1e-6)
check("a corner is not a corner any more: the rounded hole has more edges and the same sides", len(round4.OuterWire.Edges) > len(sharp.OuterWire.Edges) and near(round4.BoundBox.XMin, 60.0, 1e-3) and near(round4.BoundBox.XMax, 180.0, 1e-3))
huge = LT.profileHole(pts, 3.0, 60.0, 180.0, radius=1000.0)
check("a radius too big for the hole is cut down and still gives a valid face", huge is not None and huge.isValid() and 0 < huge.Area < round4.Area)

# ---- a WingCutout of each shape in a real rib
doc = FreeCAD.newDocument("lighten")
rib = doc.addObject("Part::FeaturePython", "rib")
RO.WingRib(rib, os.path.join(PROFILE_DIR, "naca", "naca2412.dat"), False, 0, 250.0, 0, 50.0, 0, 1, 0, 0, 0.0, 0.0, True, False, False)
doc.recompute()
area0 = rib.Shape.Area
cut = CU.makeCutout(doc, [rib], chord_position=40.0, width=10.0, height=6.0)
doc.recompute()
check("a new cut-out is a rectangle (the behaviour of before)", cut.HoleShape == "rectangle" and near(area0 - rib.Shape.Area, 60.0), (cut.HoleShape, area0 - rib.Shape.Area))
expected = {"circle": math.pi * 25, "oblong": (20 - 6) * 6 + math.pi * 9, "rounded": 20 * 6 - (4 - math.pi) * 4, "rectangle": 120.0}
for shape, value in expected.items():
    cut.HoleShape, cut.Width, cut.Height, cut.CornerRadius = shape, 10.0 if shape == "circle" else 20.0, 6.0, 2.0
    doc.recompute()
    check("a %s cut-out takes its area out of the rib" % shape, near(area0 - rib.Shape.Area, value, 0.05) and rib.Shape.isValid() and "Invalid" not in cut.State and "Invalid" not in rib.State, (area0 - rib.Shape.Area, value))
cut.HoleShape, cut.Width, cut.Height, cut.CornerRadius = "rounded", 20.0, 6.0, 2.0
doc.recompute()
path = os.path.join(tempfile.mkdtemp(), "lighten.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(path)
doc.recompute()
rib2, cut2 = doc.getObject("rib"), doc.getObject("WingCutout")
check("the shape and the radius survive a save and a reopen", cut2.HoleShape == "rounded" and near(float(cut2.CornerRadius), 2.0) and near(area0 - rib2.Shape.Area, expected["rounded"], 0.05), (cut2.HoleShape, area0 - rib2.Shape.Area))
# a document of before 0.8.4b: no HoleShape, no CornerRadius
cut2.removeProperty("HoleShape")
cut2.removeProperty("CornerRadius")
rib2.touch()  # the rib is cut again, as when an old document is loaded and recomputed
doc.recompute()
check("without the new properties the cut-out is still a rectangle", near(area0 - rib2.Shape.Area, 120.0), area0 - rib2.Shape.Area)
cut2.Proxy.onDocumentRestored(cut2)
rib2.touch()
doc.recompute()
check("onDocumentRestored gives them back, as a rectangle", cut2.HoleShape == "rectangle" and near(float(cut2.CornerRadius), 0.0) and near(area0 - rib2.Shape.Area, 120.0))
FreeCAD.closeDocument(doc.Name)

# the web of a comb that tapers: tall enough for the margin at one end only, the sides of the hole would cross (a shape a boolean refuses)
taper = [(3.0, -6.9), (133.33, -5.82), (133.33, 13.66), (3.0, 15.82)]
check("a web narrower than twice the margin at one end gives no hole, not a crossed one", LT.insetConvex(taper, 10.13) is None and LT.quadHole(taper, 10.0, 3.0) is None, LT.insetConvex(taper, 10.13))
check("the same web with a smaller margin gives a valid hole", LT.quadHole(taper, 3.0, 3.0).isValid())

# the quick look in the plane answers as the exact test does, or leaves the question to it
face = Part.Face(Part.makePolygon([FreeCAD.Vector(*p) for p in ((0, 0, -10), (120, 0, -3), (120, 0, 3), (0, 0, 10), (0, 0, -10))]))
slot = Part.Face(Part.makePolygon([FreeCAD.Vector(*p) for p in ((40, 0, -2), (46, 0, -2), (46, 0, 2), (40, 0, 2), (40, 0, -2))]))
region = LT.Region(face.cut(slot), 2.0, [LT.outline("circle", 70.0, 0.0, 8.0)])
answers, wrong = {True: 0, False: 0, None: 0}, []
for i in range(0, 130, 3):
    for cz, size in ((0.0, 4.0), (3.0, 3.0), (-4.0, 6.0), (7.0, 2.0), (0.0, 14.0)):
        hole = LT.outline("circle", float(i), cz, size)
        quick = region.quick(hole)
        answers[quick] += 1
        region.quick, saved = (lambda _hole: None), region.quick
        exact = region.accepts(hole)
        region.quick = saved
        if quick is not None and quick != exact:
            wrong.append((i, cz, size, quick, exact))
check("the quick test of a hole never differs from the exact one, and answers most of the cases", not wrong and answers[True] > 10 and answers[False] > 10 and answers[None] < 10, (wrong[:5], answers))

print("LIGHTENING DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
