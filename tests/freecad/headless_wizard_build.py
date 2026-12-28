"""Run with ``freecadcmd`` (separate process). The wizard builder
(``wizardBuild``): a trapezoidal wing from rows (sweep, dihedral, twist, intermediate
ribs, cavity), elliptic wings, validation, save / reload. Prints ``ALL OK``."""
import math
import os
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneWing.wizardBuild as WB
import airplanedesign.modules.airPlaneWing.wingRepair as WR
import airplanedesign.modules.airPlaneWing.planform as PF
import airplanedesign.modules.airPlaneWing.wpanelObject as PO
import airplanedesign.modules.airPlaneWing.wingCommand as WC

PO.ViewProviderWingRib = lambda vobj: None
WC.ViewProviderWingRib = lambda vobj: None
V = FreeCAD.Vector
failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def new_doc(label):
    return FreeCAD.newDocument("%s%d" % (label, len(FreeCAD.listDocuments())))


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def twist_of(rib):
    """Twist of a rib about its own normal, degrees (0 = the rib as the path orients it)."""
    rot = rib.Placement.Rotation
    normal = rot.multVec(V(0, 1, 0))
    ref = FreeCAD.Rotation(V(0, 1, 0), normal).multVec(V(1, 0, 0))
    x = rot.multVec(V(1, 0, 0))
    return math.degrees(math.atan2(normal.dot(ref.cross(x)), ref.dot(x)))


try:
    # ---------------------------------------------------------------- trapezoidal wing
    rows = [
        {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2, "cavity": 3},
        {"span": 300, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
        {"span": 200, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
    ]
    doc = new_doc("trap")
    trap_notes = []
    wing = WB.buildWing(doc, rows, profile="NACA 2412", name="MyWing", warnings=trap_notes)   # generated profile: the cavity needs fine sections
    panels = list(wing.WingPanels)
    check("3 rows -> 3 panels, label kept", len(panels) == 3 and wing.Label == "MyWing", [p.Name for p in panels])
    check("ribs per panel = intermediate + 2", [len(p.Ribs) for p in panels] == [4, 3, 2], [len(p.Ribs) for p in panels])
    check("one segment per panel in the three sketches (checkWing empty)", WR.checkWing(wing) == [], WR.checkWing(wing))
    junctions = [(round(p.Ribs[-1].Placement.Base.y, 2), round(p.Ribs[-1].Placement.Base.z, 2), round(p.Ribs[-1].Placement.Base.x, 2),
                  round(float(p.Ribs[-1].Chord), 2)) for p in panels]
    check("tip ribs at the stations of the table (y, z, x, chord)",
          junctions == [(400.0, 0.0, 30.0, 200.0), (700.0, 60.0, 70.0, 150.0), (900.0, 140.0, 120.0, 80.0)], junctions)
    root = wing.RootRib
    check("root rib has the first root chord, at the origin, and the NACA 2412 profile", abs(float(root.Chord) - 250) < 1e-6 and root.Placement.Base.Length < 1e-9 and root.NacaProfil == "2412", root.NacaProfil)
    path = wing.PathSketch.Shape
    import Part
    offs = [Part.Vertex(V(0, r.Placement.Base.y, r.Placement.Base.z)).distToShape(path)[0] for p in panels for r in p.Ribs]   # the path holds span and height only (X = 0)
    check("every rib is at the span and height of the path", max(offs) < 1e-3, max(offs))
    check("chords are interpolated between the stations (panel 1 middle ribs)",
          [round(float(r.Chord), 1) for r in panels[0].Ribs] == [250.0, 233.3, 216.7, 200.0], [float(r.Chord) for r in panels[0].Ribs])
    tw = [[round(twist_of(r), 2) for r in p.Ribs] for p in panels]
    check("twist: 0 on panel 1, 0 -> -2 -> -4 along panels 2 and 3, junction ribs shared",
          tw == [[0.0] * 4, [0.0, -1.0, -2.0], [-2.0, -4.0]], tw)
    check("shared junction ribs", all(panels[i].Ribs[-1] is panels[i + 1].Ribs[0] for i in range(2)))
    shells = [o.Label for o in doc.Objects if o.Label.startswith(("HollowShell", "CavityVoid", "OuterSkin"))]
    check("cavity requested on panel 1 only: HollowShell, CavityVoid, OuterSkin", len(shells) == 3 and all("WingPanel0" in l for l in shells), (trap_notes, shells, [(o.Name, o.Label) for o in doc.Objects if "Panel" in o.Label][:8]))
    check("nothing invalid", invalid(doc) == [], invalid(doc))
    snapshot = [[(round(float(r.Chord), 2), tuple(round(c, 2) for c in r.Placement.Base), round(twist_of(r), 2)) for r in p.Ribs] for p in panels]
    path_file = os.path.join(tempfile.mkdtemp(), "wizard.FCStd")
    doc.saveAs(path_file)
    FreeCAD.closeDocument(doc.Name)
    doc2 = FreeCAD.openDocument(path_file)
    doc2.recompute()
    w2 = next(o for o in doc2.Objects if hasattr(o, "WingPanels"))
    snap2 = [[(round(float(r.Chord), 2), tuple(round(c, 2) for c in r.Placement.Base), round(twist_of(r), 2)) for r in p.Ribs] for p in w2.WingPanels]
    check("save / reload gives the same wing", snap2 == snapshot and invalid(doc2) == [], (snap2, invalid(doc2)))
    FreeCAD.closeDocument(doc2.Name)

    # a wall the section cannot take: the wing is built, the panel stays solid, the reason is reported
    doc = new_doc("thick")
    notes = []
    wing = WB.buildWing(doc, [{"span": 300, "root_chord": 100, "tip_chord": 60, "cavity": 80}], warnings=notes)
    check("a cavity wall too thick: wing built, panel solid, warning reported",
          len(wing.WingPanels) == 1 and not [o for o in doc.Objects if o.Label.startswith("HollowShell")] and len(notes) == 1, notes)
    FreeCAD.closeDocument(doc.Name)

    # ---------------------------------------------------------------- validation
    doc = new_doc("bad")
    count = len(doc.Objects)
    bad = {
        "no panel": [],
        "span 0": [{"span": 0, "root_chord": 200, "tip_chord": 100}],
        "negative tip chord": [{"span": 100, "root_chord": 200, "tip_chord": -5}],
        "text in a number": [{"span": "abc", "root_chord": 200, "tip_chord": 100}],
        "twist too large": [{"span": 100, "root_chord": 200, "tip_chord": 100, "twist": 80}],
        "ribs not whole": [{"span": 100, "root_chord": 200, "tip_chord": 100, "ribs": 1.5}],
        "cavity negative": [{"span": 100, "root_chord": 200, "tip_chord": 100, "cavity": -1}],
    }
    results = {}
    for label, r in bad.items():
        try:
            WB.buildWing(doc, r)
            results[label] = "built?"
        except WB.WizardError as exc:
            results[label] = "refused"
    check("wrong rows are refused with a message, nothing is created", set(results.values()) == {"refused"} and len(doc.Objects) == count, results)
    FreeCAD.closeDocument(doc.Name)

    # ---------------------------------------------------------------- elliptic wings
    for shape, split in (("elliptic", "equal"), ("elliptic", "tip"), ("elliptic_te", "equal"), ("elliptic_le", "tip")):
        doc = new_doc("ell")
        erows = WB.ellipticRows(200.0, 1000.0, 4, shape, split, ribs=2, dihedral=100.0)
        wing = WB.buildWing(doc, erows, planform=shape)
        panels = list(wing.WingPanels)
        worst = 0.0
        for p in panels:
            for r in p.Ribs:
                y = r.Placement.Base.y - wing.RootRib.Placement.Base.y
                want = max(PF.chord_at(200.0, 1000.0, y), 2.0)
                worst = max(worst, abs(float(r.Chord) - want))
        area = 0.0
        for p in panels:
            for a, b in zip(p.Ribs[:-1], p.Ribs[1:]):
                area += (float(a.Chord) + float(b.Chord)) / 2 * (b.Placement.Base.y - a.Placement.Base.y)
        ratio = area / (math.pi * 200.0 * 1000.0 / 4)
        geo = [type(g).__name__ for g in wing.TrailingEdgeSketch.Geometry]
        tip_z = panels[-1].Ribs[-1].Placement.Base.z
        check("%s / %s: chords follow c0*sqrt(1-(y/b)^2) (worst %.3f mm), area %.3f of pi*c0*b/4, 4 panels, coherent, nothing invalid" % (shape, split, worst, ratio),
              worst < 0.11 and abs(ratio - 1) < 0.02 and len(panels) == 4 and WR.checkWing(wing) == [] and invalid(doc) == [] and abs(tip_z - 100.0) < 1e-3,
              (worst, ratio, WR.checkWing(wing), invalid(doc), tip_z))
        check("%s / %s: edges are arcs of ellipse (%s)" % (shape, split, geo),
              (geo == ["ArcOfEllipse"] * 4) if shape != "elliptic_le" else (wing.LeadingEdgeSketch.Geometry[0].__class__.__name__ == "ArcOfEllipse"))
        FreeCAD.closeDocument(doc.Name)
    ys = [WB.stationsFromRows(WB.ellipticRows(200.0, 1000.0, 4, "elliptic", "tip"))[k][0] for k in range(5)]
    spans = [round(ys[k + 1] - ys[k], 1) for k in range(4)]
    check("panel split 'tip': spans shrink towards the tip", spans == sorted(spans, reverse=True) and spans[0] > spans[-1] * 2, spans)
except BaseException:
    traceback.print_exc()
    print("FAILED: exception", flush=True)
    sys.exit(1)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
