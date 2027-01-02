"""A main wing with a tail, built without any interface (roadmap 8.0.4): the fin and the stabiliser are lifting surfaces of
their own, each in a frame (``wingFrame``), placed by the frame only.

* the **fin** is one surface (``Symmetric`` off): its span axis points up, so its frame is turned 90 degrees about X;
* the **stabiliser** is a half and its mirror image (``Symmetric`` on): its frame is moved to the top of the fin (a
  *T-tail*) or to the axis of the fuselage (a *conventional* tail), and not turned.

The numbers are the contract of the example: ``TAIL`` gives them in mm, and ``expectedRibs`` gives the global position of
the leading edge and the chord of every rib that the geometry must have, which is what the tests check."""

__title__ = "FreeCAD Airplane Design - tail example"

import FreeCAD

from freecad.AirPlaneDesign.modules.airPlaneWing import wingFrame
from freecad.AirPlaneDesign.modules.airPlaneWing import wizardBuild as WB

from .planeObject import Plane

TAIL = {
    "main": {"rows": [{"span": 700, "root_chord": 260, "tip_chord": 170, "sweep": 60, "ribs": 3}], "profile": "NACA 2412", "x": 0.0},
    "fin": {"rows": [{"span": 300, "root_chord": 220, "tip_chord": 120, "sweep": 80, "ribs": 3}], "profile": "NACA 0009", "x": 1250.0},
    "stabiliser": {"rows": [{"span": 450, "root_chord": 160, "tip_chord": 90, "sweep": 50, "ribs": 3}], "profile": "NACA 0009", "x": 1350.0},
}
RIBS_PER_SURFACE = 5  # root, three between, tip


def stabiliserOrigin(t_tail):
    """Where the root leading edge of the stabiliser is: on top of the fin (T-tail) or on the axis (conventional)."""
    return FreeCAD.Vector(TAIL["stabiliser"]["x"], 0, TAIL["fin"]["rows"][0]["span"] if t_tail else 0.0)


def buildTail(doc, t_tail=True):
    """Build the example in ``doc``: a ``Plane`` that holds a main wing (global frame), a fin and a stabiliser (each in a
    frame of its own). Returns ``(plane, main, fin, stabiliser)``."""
    plane = doc.addObject("App::DocumentObjectGroupPython", "Plane")
    Plane(plane)
    plane.Group = []
    if plane.ViewObject is not None:  # with the interface, as the command *Create a Plane* does: the double click opens its panel
        from .planeViewProvider import ViewProviderPlane

        ViewProviderPlane(plane.ViewObject)
    main = WB.buildWing(doc, TAIL["main"]["rows"], profile=TAIL["main"]["profile"], name="Main wing", attach_to=plane, role="wing")
    fin = WB.buildWing(doc, TAIL["fin"]["rows"], profile=TAIL["fin"]["profile"], name="Fin", attach_to=plane, role="fin", frame=True)
    stab = WB.buildWing(doc, TAIL["stabiliser"]["rows"], profile=TAIL["stabiliser"]["profile"], name="Stabiliser", attach_to=plane,
                        role="stabiliser", frame=True)
    # the span of the fin points up: turning the frame by 90 degrees about X sends the local Y axis to the global Z axis
    wingFrame.frameOf(fin).Placement = FreeCAD.Placement(FreeCAD.Vector(TAIL["fin"]["x"], 0, 0), FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), 90))
    wingFrame.frameOf(stab).Placement = FreeCAD.Placement(stabiliserOrigin(t_tail), FreeCAD.Rotation())
    doc.recompute()
    return plane, main, fin, stab


def expectedRibs(name, t_tail=True):
    """The ribs a surface must have, root to tip: ``[((x, y, z) of the leading edge in the model, chord), ...]``. The
    distribution is uniform, the chord and the sweep are linear along the span."""
    spec = TAIL[name]
    row = spec["rows"][0]
    out = []
    for k in range(RIBS_PER_SURFACE):
        f = k / (RIBS_PER_SURFACE - 1)
        chord = row["root_chord"] + (row["tip_chord"] - row["root_chord"]) * f
        x = spec["x"] + row["sweep"] * f
        span = row["span"] * f
        if name == "fin":
            point = (x, 0.0, span)  # the span goes up
        elif name == "stabiliser":
            point = (x, span, stabiliserOrigin(t_tail).z)
        else:
            point = (x, span, 0.0)
        out.append((point, chord))
    return out
