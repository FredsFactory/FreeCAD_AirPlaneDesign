"""The defaults of a new wing (roadmap 0.8.4b), in ``freecadcmd``: the ribs are 3 mm thick, the first rib is visible, the lightening is of the ``profile`` shape from 0 % of the
chord, and the colours of the model: the skin light blue and 50 % transparent, the ribs a darker blue, the wing key and its sleeve two different colours.

The colours are given to the view objects of the interface: here the view providers are run on stand-in view objects that record what they are given, and the key's colour per
face is computed from its real shape.

    freecadcmd tests/freecad/headless_default_look.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD

from airplanedesign import colors
import airplanedesign.modules.airPlaneRib.ribViewProvider as RVP
import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneStructure.view as SV
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
import airplanedesign.modules.airPlaneWing.wpanelViewProvider as PVP

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def ribsOf(wing):
    return list(dict.fromkeys(r for p in wing.WingPanels for r in p.Ribs))


def luminance(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


class FakeView:
    """A view object that records what it is given."""

    def __init__(self, obj=None):
        self.Object = obj
        self.Proxy = None


try:
    # ---- the ribs are 3 mm thick by default, the first one is visible
    doc = FreeCAD.newDocument("default_look")
    rows = [{"span": 400, "root_chord": 250, "tip_chord": 200, "ribs": 2}, {"span": 300, "tip_chord": 150, "ribs": 1}]  # no rib_thickness
    wing = WB.buildWing(doc, rows, profile="NACA 2412")
    doc.recompute()
    ribs = ribsOf(wing)
    check("a row without rib_thickness makes panels of 3 mm", all(abs(float(p.RibThickness) - 3.0) < 1e-9 for p in wing.WingPanels), [float(p.RibThickness) for p in wing.WingPanels])
    check("every rib of the wing, the root rib included, is 3 mm thick", all(abs(float(r.Thickness) - 3.0) < 1e-9 for r in ribs), [float(r.Thickness) for r in ribs])
    check("the root rib is the first rib of the first panel (not a copy of it): 2 + 1 ribs between, plus the 3 ends", wing.RootRib is wing.WingPanels[0].Ribs[0] and len(ribs) == 6, (wing.RootRib.Name, [r.Name for r in ribs]))
    check("the first rib is visible, and so are all the others", all(r.Visibility for r in ribs), [(r.Name, r.Visibility) for r in ribs])
    check("the panels (the skin) are visible too", all(p.Visibility for p in wing.WingPanels))
    flat = WB.buildWing(doc, [dict(rows[0], rib_thickness=0), dict(rows[1], rib_thickness="")], profile="NACA 2412")
    doc.recompute()
    check("a thickness of 0 and an emptied cell are flat profiles", all(abs(float(p.RibThickness)) < 1e-9 for p in flat.WingPanels) and all(abs(float(r.Thickness)) < 1e-9 for r in ribsOf(flat)))
    mixed = WB.buildWing(doc, [dict(rows[0], rib_thickness=2.0), rows[1]], profile="NACA 2412")
    doc.recompute()
    check("a thickness given is kept, a row without one is 3 mm", [round(float(p.RibThickness), 6) for p in mixed.WingPanels] == [2.0, 3.0], [float(p.RibThickness) for p in mixed.WingPanels])

    # ---- the lightening is of the profile shape, from the leading edge
    light = ST.addLightening(wing)
    check("a lightening is of the profile shape and starts at 0 % of the chord", light.HoleShape == "profile" and abs(light.ChordFrom) < 1e-9, (light.HoleShape, light.ChordFrom))
    doc.recompute()
    check("... and it lightens the ribs without breaking anything", [o.Name for o in doc.Objects if "Invalid" in o.State] == [])

    # ---- the colours
    check("the skin is light, the ribs are a blue darker than the skin", luminance(colors.SKIN) > luminance(colors.RIB) + 0.2 and colors.RIB[2] > colors.RIB[0] and colors.SKIN[2] > colors.SKIN[0], (colors.SKIN, colors.RIB))
    check("the skin is a light blue: blue is the strongest of its colours, at 50 % transparency", colors.SKIN[2] == max(colors.SKIN) and colors.SKIN_TRANSPARENCY == 50)
    check("the key and its sleeve have two different colours, different from the blues", colors.KEY != colors.SLEEVE and colors.KEY not in (colors.SKIN, colors.RIB) and colors.SLEEVE not in (colors.SKIN, colors.RIB))
    rib_view = FakeView()
    RVP.ViewProviderWingRib(rib_view)
    check("a rib gets the dark blue", tuple(rib_view.ShapeColor) == colors.RIB, getattr(rib_view, "ShapeColor", None))
    skin_view = FakeView(object())
    PVP.ViewProviderPanel(skin_view)
    check("a panel (the skin) gets the light blue at 50 % transparency", tuple(skin_view.ShapeColor) == colors.SKIN and skin_view.Transparency == 50, (getattr(skin_view, "ShapeColor", None), getattr(skin_view, "Transparency", None)))
    check("no view object (a document without the interface): nothing is done, nothing fails", colors.paint(None, colors.RIB) is False)

    key = ST.addKey(wing, chord_position=40.0, length=300.0, sleeve_length=80.0)
    doc.recompute()
    paint = SV.ViewProviderKey.faceColours(key.Shape)
    rod, sleeve = key.Shape.SubShapes
    check("the key is coloured face by face: the rod faces in the key colour, the sleeve faces in the sleeve colour", paint == [colors.KEY] * len(rod.Faces) + [colors.SLEEVE] * len(sleeve.Faces) and len(paint) == len(key.Shape.Faces), (len(paint), len(key.Shape.Faces)))
    key.SleeveLength = 0.0
    doc.recompute()
    check("... and a key without a sleeve is only the key colour", SV.ViewProviderKey.faceColours(key.Shape) == [colors.KEY] * len(key.Shape.Faces))
    FreeCAD.closeDocument(doc.Name)
except Exception:
    traceback.print_exc()
    failures.append("exception")

print("DEFAULT LOOK DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
