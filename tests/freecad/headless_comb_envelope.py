"""A comb stays inside the envelope of the wing (``WingLeadingEdge`` and ``WingTrailingEdge``), in ``freecadcmd``: on a tapered, swept wing, whatever its orientation (chord,
perpendicular, leading edge), its position and its shift along the chord, the web is between the leading edge and the trailing edge on every rib, its body and the notches
of the ribs stay valid, and a comb that is inside already does not move.

    freecadcmd tests/freecad/headless_comb_envelope.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD

import airplanedesign.modules.airPlaneStructure.comb as CB
import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wizardBuild as WB

failures = []
TOL = 1e-6


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def ribsOf(wing):
    return list(dict.fromkeys(r for p in wing.WingPanels for r in p.Ribs))


def web_x(comb, rib):
    """The x of the two faces of the web in the frame of ``rib`` (mm from its leading edge)."""
    cx, _z0, _z1 = comb.Proxy._frame(comb, rib)
    half = float(comb.Width) / 2.0
    return cx - half, cx + half


def inside(comb, ribs):
    return all(a >= -TOL and b <= float(r.Chord) + TOL for r in ribs for a, b in [web_x(comb, r)])


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


# the rule itself
class Web:
    Width = 6.0


check("a web that fits is not moved", CB.WingComb.withinEnvelope(Web, 100.0, 250.0) == 100.0)
check("a web through the trailing edge is brought back inside it", abs(CB.WingComb.withinEnvelope(Web, 249.0, 250.0) - 247.0) < 1e-9)
check("a web in front of the leading edge is brought back inside it", abs(CB.WingComb.withinEnvelope(Web, -20.0, 250.0) - 3.0) < 1e-9)
check("a web thicker than the chord is centred", CB.WingComb.withinEnvelope(Web, 1.0, 5.0) == 2.5)

try:
    doc = FreeCAD.newDocument("comb_envelope")
    wing = WB.buildWing(doc, [{"span": 600, "root_chord": 250, "tip_chord": 120, "sweep": 90, "ribs": 4}], profile="NACA 2412")
    doc.recompute()
    ribs = ribsOf(wing)
    tip = max(ribs, key=lambda r: r.Placement.Base.y)
    check("the wing is tapered and swept", float(tip.Chord) < 150 and tip.Placement.Base.x > 50, (float(tip.Chord), tip.Placement.Base.x))

    comb = ST.addComb(wing, chord=40.0, width=6.0)
    comb.Orientation = "chord"  # a new comb is perpendicular to the root rib by default
    doc.recompute()
    before = [web_x(comb, r) for r in ribs]
    check("a comb inside the wing is where it was (40 % of each chord)", all(abs(a - (0.4 * float(r.Chord) - 3.0)) < 1e-6 for (a, _b), r in zip(before, ribs)), before)

    cases = [
        ("chord, 100 % of the chord", dict(Orientation="chord", ChordPosition=100.0)),
        ("chord, 0 % of the chord", dict(Orientation="chord", ChordPosition=0.0)),
        ("chord, 98 % and 30 mm behind", dict(Orientation="chord", ChordPosition=98.0, ChordOffset=30.0)),
        ("chord, 2 % and 30 mm in front", dict(Orientation="chord", ChordPosition=2.0, ChordOffset=-30.0)),
        ("leading edge, 200 mm behind it (the tip chord is 120)", dict(Orientation="leading_edge", Position=200.0)),
        ("perpendicular, 20 mm behind the root leading edge (the tip is swept back by 90)", dict(Orientation="perpendicular", Position=20.0, RootX=0.0)),
        ("perpendicular, 240 mm behind the root leading edge (the tip chord ends near 210)", dict(Orientation="perpendicular", Position=240.0, RootX=0.0)),
    ]
    for label, values in cases:
        for prop, value in values.items():
            setattr(comb, prop, value)
        doc.recompute()
        check("%s: the web is between the leading edge and the trailing edge on every rib" % label, inside(comb, ribs), [(r.Label, web_x(comb, r), float(r.Chord)) for r in ribs])
        covered = [r for r in ribs if comb.Proxy.covers(comb, r.Placement.Base.y)]
        pieces = comb.Proxy.pieces(comb, covered)
        check("... its body is made (%d solids) and nothing is invalid" % len(pieces), len(pieces) > 0 and all(p.isValid() for p in pieces) and invalid(doc) == [], invalid(doc))

    # the notch of a rib follows the web
    comb.Orientation, comb.ChordPosition, comb.ChordOffset = "chord", 100.0, 0.0
    doc.recompute()
    notch = [f.BoundBox for r in ribs for f in comb.Proxy.ribSection(comb, r)]
    check("the notch of every rib is at the web, inside the chord", len(notch) == len(ribs) and all(b.XMin >= -1e-6 and b.XMax <= float(r.Chord) + 1.0 for b, r in zip(notch, ribs)), [(b.XMin, b.XMax) for b in notch])
    FreeCAD.closeDocument(doc.Name)
except Exception:
    traceback.print_exc()
    failures.append("exception")

print("COMB ENVELOPE DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
