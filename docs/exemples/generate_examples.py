"""Regenerate the example documents of ``docs/exemples`` (run it inside FreeCAD with the GUI up:
``exec(open(path).read())`` in the Python console, or ``execute_python_file`` through the MCP).

Five documents, each a plane with the wing the wizard builds for it, to show how different the wings
can be (this script builds them directly; 02, 03 and 05 of the folder were made with the workbench's
commands and dialogs, see README.md). Every wing has a wing key; three of them have two spars and two combs. Each is saved as a
``.FCStd`` with a ``.png`` of it. They are built in new documents, closed afterwards; nothing already
open is touched.
"""

import contextlib
import io
import os

import FreeCAD

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:  # exec(): the folder is given by OUT_DIR
    HERE = globals().get("OUT_DIR") or os.getcwd()

from airplanedesign.paths import PROFILE_DIR
from airplanedesign.modules.airPlanePlane.planeObject import Plane
from airplanedesign.modules.airPlanePlane.planeViewProvider import ViewProviderPlane
from airplanedesign.modules.airPlaneStructure import structure as ST
from airplanedesign.modules.airPlaneStructure.spar import ribsOfWing
from airplanedesign.modules.airPlaneWing import wizardBuild as WB

REFLEX = os.path.join(PROFILE_DIR, "ag40d-02r.dat")


def thick_ribs(wing):
    """2 mm polygonal ribs: the structure notches them, so they need a thickness."""
    for rib in ribsOfWing(wing):
        rib.useSpline = False
        rib.Thickness = 2.0


def structure(doc, wing, work):
    """Run ``work`` (it adds structure elements) quietly, then recompute."""
    with contextlib.redirect_stdout(io.StringIO()):
        ST.addStructureProperty(wing)
        work()
        doc.recompute()


def make_plane(doc, label, length, height, width):
    """The plane the wing is hung on, as the *Create a Plane* command makes it (a group with the
    dimensions of the fuselage; it is not drawn)."""
    plane = doc.addObject("App::DocumentObjectGroupPython", "plane")
    plane.Group = []
    Plane(plane)
    if plane.ViewObject is not None:
        ViewProviderPlane(plane.ViewObject)
    plane.Label = label
    plane.fuselageLength, plane.fuselageHeight, plane.fuselageWidth = length, height, width
    doc.recompute()
    return plane


def build(rows, profile, planform=None, label="Wing", fuselage=(1000.0, 120.0, 100.0)):
    """A new document with a plane, then the wing of ``rows`` hung on it (what the wing wizard does
    when the plane is selected)."""
    doc = FreeCAD.newDocument(label)
    plane = make_plane(doc, label + "Plane", *fuselage)
    with contextlib.redirect_stdout(io.StringIO()):
        wing = WB.buildWing(doc, rows, profile=profile, planform=planform, name=label, attach_to=plane)
        doc.recompute()
    return doc, wing


def trapezoid():
    """A classic three-panel trapezoidal sport wing: taper, sweep, a little dihedral and washout."""
    rows = [
        {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
        {"span": 300, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
        {"span": 200, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
    ]
    doc, wing = build(rows, "NACA 2412", label="TrapezoidalSportWing", fuselage=(1100.0, 130.0, 110.0))
    structure(doc, wing, lambda: ST.addKey(wing, chord_position=45.0, diameter=8.0, length=300.0, sleeve_length=80.0, sleeve_diameter=10.0))
    return doc, wing


def elliptic():
    """An elliptic wing (both edges), six panels finer towards the tip, a little washout."""
    rows = WB.ellipticRows(280.0, 900.0, 6, shape="elliptic", split="tip", ribs=3, dihedral=60.0, twist=-2.5)
    doc, wing = build(rows, "NACA 2213", planform="elliptic", label="EllipticWing", fuselage=(1250.0, 150.0, 120.0))
    thick_ribs(wing)

    def work():
        # on an ellipse the quarter-chord line is straight: perpendicular to the root rib IS 25 % of the chord
        main = ST.addSpar(wing, "strip", start_chord=25.0, end_chord=25.0, width=7.0, height=4.0, y_end=650.0)
        ST.addCombBesideSpar(wing, main, "rear", width=2.0, side="bottom")
        rear = ST.addSpar(wing, "tube", start_chord=50.0, end_chord=50.0, width=5.0, wall=0.5, y_end=500.0,
                          orientation="leading_edge", name="RearSpar")
        ST.addCombBesideSpar(wing, rear, "front", width=2.0, name="RearComb")
        ST.addKey(wing, chord_position=40.0, diameter=8.0, length=300.0, sleeve_length=90.0, sleeve_diameter=10.0)

    structure(doc, wing, work)
    return doc, wing


def flying_wing():
    """A swept flying wing: strong sweep and washout, a reflexed profile for pitch stability."""
    rows = [
        {"span": 450, "root_chord": 420, "tip_chord": 260, "sweep": 220, "dihedral": 0, "twist": -1.5, "ribs": 3},
        {"span": 350, "tip_chord": 120, "sweep": 200, "dihedral": 30, "twist": -4.0, "ribs": 2},
    ]
    doc, wing = build(rows, REFLEX, label="FlyingWing", fuselage=(500.0, 90.0, 140.0))
    thick_ribs(wing)

    def work():
        # a swept wing: a straight perpendicular spar would leave the profile, so the spars keep a % of the chord
        front = ST.addSpar(wing, "strip", start_chord=25.0, end_chord=25.0, width=8.0, height=3.5, orientation="chord")
        ST.addCombBesideSpar(wing, front, "rear", width=2.0, side="bottom")
        rear = ST.addSpar(wing, "tube", start_chord=62.0, end_chord=62.0, width=5.0, wall=0.5, orientation="chord", name="RearSpar")
        ST.addCombBesideSpar(wing, rear, "front", width=2.0, name="RearComb")
        # the key follows the leading edge: it is inclined like the sweep
        ST.addKey(wing, chord_position=42.0, diameter=8.0, length=300.0, sleeve_length=90.0, sleeve_diameter=10.0,
                  orientation="leading_edge")

    structure(doc, wing, work)
    return doc, wing


def glider():
    """A high aspect ratio glider wing: five panels, polyhedral (the dihedral grows towards the tip)."""
    rows = [
        {"span": 500, "root_chord": 160, "tip_chord": 150, "sweep": 6, "dihedral": 0, "twist": -0.5, "ribs": 3},
        {"span": 400, "tip_chord": 135, "sweep": 8, "dihedral": 40, "twist": -1.0, "ribs": 3},
        {"span": 350, "tip_chord": 115, "sweep": 10, "dihedral": 70, "twist": -1.5, "ribs": 2},
        {"span": 250, "tip_chord": 90, "sweep": 12, "dihedral": 120, "twist": -2.0, "ribs": 2},
        {"span": 150, "tip_chord": 55, "sweep": 14, "dihedral": 150, "twist": -3.0, "ribs": 1},
    ]
    doc, wing = build(rows, "NACA 4412", label="PolyhedralGlider", fuselage=(1500.0, 110.0, 90.0))
    structure(doc, wing, lambda: ST.addKey(wing, chord_position=40.0, diameter=10.0, length=400.0, sleeve_length=120.0, sleeve_diameter=12.0))
    return doc, wing


def built_up():
    """A built-up wing: 2 mm ribs, a main strip spar with a comb under and over it, a comb behind
    it, a straight wing key, and a tube spar that follows the leading edge with a comb in front of it."""
    rows = [
        {"span": 450, "root_chord": 260, "tip_chord": 210, "sweep": 45, "dihedral": 0, "twist": 0, "ribs": 4},
        {"span": 350, "tip_chord": 130, "sweep": 55, "dihedral": 50, "twist": -2.5, "ribs": 3},
    ]
    doc, wing = build(rows, "NACA 2412", label="BuiltUpWing", fuselage=(1000.0, 140.0, 120.0))
    for rib in ribsOfWing(wing):
        rib.useSpline = False
        rib.Thickness = 2.0
    with contextlib.redirect_stdout(io.StringIO()):
        ST.addStructureProperty(wing)
        main = ST.addSpar(wing, "strip", start_chord=28.0, end_chord=28.0, width=8.0, height=5.0, y_end=600.0)
        ST.addCombsAroundSpar(wing, main, width=2.0)
        ST.addCombBesideSpar(wing, main, "rear", width=2.0, side="bottom")
        ST.addKey(wing, chord_position=40.0, diameter=8.0, length=300.0, sleeve_length=90.0, sleeve_diameter=10.0)
        rear = ST.addSpar(wing, "tube", start_chord=68.0, end_chord=68.0, width=6.0, wall=0.6, orientation="leading_edge", name="RearSpar")
        ST.addCombBesideSpar(wing, rear, "front", width=2.0, name="RearComb")
        doc.recompute()
    return doc, wing


EXAMPLES = (
    ("01-trapezoidal-sport-wing", trapezoid, False),
    ("02-elliptic-wing", elliptic, True),
    ("03-flying-wing-reflex", flying_wing, True),
    ("04-polyhedral-glider", glider, False),
    ("05-built-up-wing-structure", built_up, True),
)


def photograph(doc, path, inside):
    """Save a picture of the wing; for the built-up wing the skin is hidden to show the structure."""
    import FreeCADGui

    gdoc = FreeCADGui.getDocument(doc.Name)
    wing = next(o for o in doc.Objects if "WingPanels" in o.PropertiesList)
    if inside:
        for panel in wing.WingPanels:
            panel.ViewObject.Visibility = False
        colours = {"WingSparBody": (0.80, 0.20, 0.10), "RearSparBody": (0.80, 0.50, 0.10), "WingKey": (0.20, 0.40, 0.80)}
        # the skin is hidden: the ribs show the notches
        for o in doc.Objects:
            if o.Name in colours:
                o.ViewObject.ShapeColor = colours[o.Name]
            elif "Comb" in o.Name and o.Name.endswith("Body"):
                o.ViewObject.ShapeColor = (0.90, 0.70, 0.20)
    view = gdoc.ActiveView
    view.viewIsometric()
    FreeCADGui.updateGui()
    view.fitAll()
    FreeCADGui.updateGui()
    view.saveImage(path, 1100, 700, "White")


def main():
    report = []
    for name, make, inside in EXAMPLES:
        doc, wing = make()
        bad = [o.Name for o in doc.Objects if "Invalid" in o.State]
        panels = wing.WingPanels
        ribs = ribsOfWing(wing)
        area = sum(p.Shape.Area for p in panels)
        doc.saveAs(os.path.join(HERE, name + ".FCStd"))
        try:
            photograph(doc, os.path.join(HERE, name + ".png"), inside)
        except Exception as exc:  # no GUI: the documents are still saved
            FreeCAD.Console.PrintWarning("no picture for %s: %s\n" % (name, exc))
        plane = next(o for o in doc.Objects if "Wings" in o.PropertiesList)
        attached = wing in plane.Wings and wing in plane.Group
        report.append((name, len(panels), len(ribs), round(area), bad, "plane+wing" if attached else "NOT ATTACHED"))
        FreeCAD.closeDocument(doc.Name)
    return report


print(main())
