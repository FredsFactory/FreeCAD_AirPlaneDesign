"""A comb is cut at the envelope of the wing (``WingLeadingEdge`` and ``WingTrailingEdge``), in ``freecadcmd``: on a tapered, swept wing, a comb whose line goes out of the wing
(orientation perpendicular or leading edge, or a web on the edge itself) keeps its position and its orientation and ends where it meets the leading edge or the trailing edge:
none of its solids is outside the two edges, it is shorter than the same comb uncut, the cut is ON the edge, and its body is valid. A comb that stays inside is not touched.

    freecadcmd tests/freecad/headless_comb_envelope.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD

import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wizardBuild as WB

failures = []

# these checks are about the geometry of FLAT ribs: the default thickness of 3 mm of a new panel (0.8.4b) is not what they measure
import airplanedesign.modules.airPlaneWing.wizardBuild as _WB_flat
import airplanedesign.modules.airPlaneWing.wpanelObject as _PO_flat

_WB_flat.DEFAULT_RIB_THICKNESS = _PO_flat.DEFAULT_RIB_THICKNESS = 0.0
TOL = 1e-3


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def ribsOf(wing):
    return list(dict.fromkeys(r for p in wing.WingPanels for r in p.Ribs))


def edge_x(sketch, y):
    """x of the edge sketch (a polyline through the stations) at span ``y``."""
    points = sorted({(round(v.Point.y, 6), v.Point.x) for v in sketch.Shape.Vertexes})
    for (y0, x0), (y1, x1) in zip(points, points[1:]):
        if y0 - 1e-9 <= y <= y1 + 1e-9:
            return x0 if y1 == y0 else x0 + (x1 - x0) * (y - y0) / (y1 - y0)
    return points[0][1] if y < points[0][0] else points[-1][1]


def vertices(solids):
    return [v.Point for s in solids for v in s.Vertexes]


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


try:
    doc = FreeCAD.newDocument("comb_envelope")
    wing = WB.buildWing(doc, [{"span": 600, "root_chord": 250, "tip_chord": 120, "sweep": 90, "ribs": 4}], profile="NACA 2412")
    doc.recompute()
    ribs = sorted(ribsOf(wing), key=lambda r: r.Placement.Base.y)
    tip = ribs[-1]
    le, te = wing.LeadingEdgeSketch, wing.TrailingEdgeSketch
    check("the wing is tapered and swept", float(tip.Chord) < 150 and tip.Placement.Base.x > 50, (float(tip.Chord), tip.Placement.Base.x))
    check("the edge sketches agree with the ribs (the test reads them)", all(abs(edge_x(le, r.Placement.Base.y) - r.Placement.Base.x) < 1e-3 and abs(edge_x(te, r.Placement.Base.y) - r.Placement.Base.x - float(r.Chord)) < 1e-3 for r in ribs))

    def uncut(comb):
        """The pieces without the cut: to compare."""
        proxy = comb.Proxy
        proxy.leavesEnvelope = lambda obj, rs: False
        try:
            return proxy.pieces(comb, ribs)
        finally:
            del proxy.leavesEnvelope

    def outside(solids):
        """The distance by which the solids go past the edges (0 when they are between them)."""
        worst = 0.0
        for p in vertices(solids):
            worst = max(worst, edge_x(le, p.y) - p.x, p.x - edge_x(te, p.y))
        return worst

    # a comb that stays inside is not touched
    comb = ST.addComb(wing, chord=40.0, width=6.0)
    comb.Orientation = "chord"
    doc.recompute()
    same = comb.Proxy.pieces(comb, ribs)
    check("a comb inside the wing is not cut", not comb.Proxy.leavesEnvelope(comb, ribs) and len(same) == len(uncut(comb)) and abs(sum(s.Volume for s in same) - sum(s.Volume for s in uncut(comb))) < 1e-6)

    cases = [
        ("perpendicular, 20 mm behind the root leading edge: it meets the leading edge", dict(Orientation="perpendicular", Position=20.0, RootX=0.0), True),
        ("perpendicular, 240 mm behind the root leading edge: it meets the trailing edge", dict(Orientation="perpendicular", Position=240.0, RootX=0.0), True),
        ("leading edge, 200 mm behind it: it meets the trailing edge where the chord gets short", dict(Orientation="leading_edge", Position=200.0), True),
        ("chord, 100 % of the chord: half of the web is outside all along, it is cut on the edge", dict(Orientation="chord", ChordPosition=100.0), False),
    ]
    for label, values, ends_early in cases:
        for prop, value in values.items():
            setattr(comb, prop, value)
        doc.recompute()
        x_before = comb.Proxy._frame(comb, ribs[0])[0]
        check("%s: the comb leaves the wing" % label, comb.Proxy.leavesEnvelope(comb, ribs))
        full = uncut(comb)
        cut = comb.Proxy.pieces(comb, ribs)
        check("... it is cut: no solid goes past the leading edge or the trailing edge", len(cut) > 0 and outside(cut) < TOL and outside(full) > 1.0, (outside(cut), outside(full)))
        check("... it is shorter than the same comb uncut, its body is valid and nothing is invalid", sum(s.Volume for s in cut) < sum(s.Volume for s in full) - 1e-6 and all(s.isValid() for s in cut) and invalid(doc) == [], (sum(s.Volume for s in cut), sum(s.Volume for s in full)))
        check("... and it was not moved (its position on the root rib is what it was)", abs(comb.Proxy._frame(comb, ribs[0])[0] - x_before) < 1e-9)
        y_end = max(p.y for p in vertices(cut))
        if ends_early:
            check("... it ends before the tip, on the edge it meets", 1.0 < y_end < tip.Placement.Base.y - 1.0 and any(abs(p.x - edge_x(te, p.y)) < TOL or abs(p.x - edge_x(le, p.y)) < TOL for p in vertices(cut) if abs(p.y - y_end) < 1e-3), y_end)
        else:
            check("... it runs to the tip", abs(y_end - tip.Placement.Base.y) < 1e-3, y_end)
        body = [o for o in doc.Objects if getattr(o, "Proxy", None).__class__.__name__ == "WingCombBody"][0]
        body.touch()
        doc.recompute()
        check("... and the body of the document is the cut comb", body.Shape.isValid() and abs(body.Shape.Volume - sum(s.Volume for s in cut)) < 1e-3 and "Invalid" not in body.State, (body.Shape.Volume, sum(s.Volume for s in cut)))
    FreeCAD.closeDocument(doc.Name)
except Exception:
    traceback.print_exc()
    failures.append("exception")

print("COMB ENVELOPE DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
