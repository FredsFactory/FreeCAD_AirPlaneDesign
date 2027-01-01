"""The surfaces on the fuselage (roadmap 8.7.2): the wing high, in the middle or low, the tail resting on the fuselage, and their **seats**: what the
wing and the tail take out of the fuselage. The seat of a surface is its root profile carried through the fuselage along its span axis (straight:
the dihedral is not followed inside the fuselage). Incidence and dihedral stay where they were (the wing panel)."""

__title__ = "AirPlaneDesign - fuselage and surfaces"

import FreeCAD

from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.modules.airPlaneStructure.spar import distinctRibs, ribsOfWing
from freecad.AirPlaneDesign.modules.airPlaneWing import wingFrame as WF
from freecad.AirPlaneDesign.undo import undoStep

from . import fuselageObject as FO

POSITIONS = ("high", "mid", "low")
FIN_SLOT = 0.25  # depth of the slot of a fin, part of the height of the fuselage


def _role(wing):
    return str(getattr(wing, "Role", "wing"))


def _root(wing):
    ribs = distinctRibs(ribsOfWing(wing))
    if not ribs:
        raise ValueError(translate("Fuselage", "%s has no rib: it cannot be placed") % wing.Label)
    return ribs[0]


def rootSection(wing):
    """The face of the root profile of ``wing``, in the frame of the model."""
    from freecad.AirPlaneDesign.modules.airPlaneWing.wpanelObject import WingPanel

    face = WingPanel._skinSection(_root(wing)).copy()
    frame = WF.frameOf(wing)
    if frame is not None:
        face.transformShape(frame.Placement.toMatrix())
    return face


def _lines(body):
    """``top(x)`` and ``bottom(x)`` of the fuselage ``body``, x in the model: from its stations, linear between them."""
    stations = FO.stationsOf(body)
    base = body.Placement.Base

    def at(sign):
        points = [(s["x"] + base.x, base.z + s["z"] + sign * s["height"] / 2.0) for s in stations]

        def value(x):
            if x <= points[0][0]:
                return points[0][1]
            for (xa, a), (xb, b) in zip(points, points[1:]):
                if x <= xb:
                    return a + (b - a) * (x - xa) / (xb - xa)
            return points[-1][1]

        return value

    return at(1.0), at(-1.0)


def _lift(body, wing, position):
    """How far up ``wing`` has to go to be at ``position`` ("high", "mid", "low") or, for the tail (``position`` "tail"), to rest on the fuselage."""
    top, bottom = _lines(body)
    box = rootSection(wing).BoundBox
    xs = [box.XMin + (box.XMax - box.XMin) * i / 10.0 for i in range(11)]
    if _role(wing) == "fin":  # its root on the back of the fuselage, no gap under it
        return min(top(x) for x in xs) - box.ZMin
    x = box.XMin + 0.3 * (box.XMax - box.XMin)  # about where the profile is thickest
    high, low, here = top(x), bottom(x), (box.ZMin + box.ZMax) / 2.0
    if position == "high":
        return high - box.ZMax
    if position == "low":
        return low - box.ZMin
    if position == "mid":
        return (high + low) / 2.0 - here
    return min(max(here, low), high) - here  # the stabiliser stays where it is unless it floats clear of the fuselage


def assemble(plane, wing_position=None, tail=False, seats=True):
    """Place the surfaces of ``plane`` on its fuselage and give the fuselage their seats, as ONE undo step. ``wing_position``: None (left where it
    is), "high", "mid" or "low"; ``tail``: rest the fin on the back of the fuselage and bring a stabiliser that floats clear of it back; ``seats``:
    cut the seats (False: a whole fuselage again). Returns ``{"fuselage", "moved": {wing name: mm up}, "seats": [wing names]}``."""
    if wing_position is not None and wing_position not in POSITIONS:
        raise ValueError(translate("Fuselage", "the wing position is one of %s") % ", ".join(POSITIONS))
    bodies = FO.fuselagesOf(plane)
    if not bodies:
        raise ValueError(translate("Fuselage", "%s has no fuselage: make it first") % plane.Label)
    body, wings = bodies[0], list(plane.Wings or [])
    moved = {}
    try:
        with undoStep(plane.Document, translate("UndoStep", "Assemble the aircraft")):
            for wing in wings:
                main = _role(wing) == "wing"
                if not (main and wing_position) and not (not main and tail):
                    continue
                up = _lift(body, wing, wing_position if main else "tail")
                if abs(up) < 0.01:
                    continue
                frame = WF.frameOf(wing) or WF.wrapWing(wing)
                placement = frame.Placement
                frame.Placement = FreeCAD.Placement(placement.Base + FreeCAD.Vector(0, 0, up), placement.Rotation)
                moved[wing.Name] = round(up, 3)
            FO.setSeats(body, wings if seats else [])
            FO.checkBuilt(body)
    except ValueError:
        FO.restore(body)
        raise
    return {"fuselage": body, "moved": moved, "seats": [w.Name for w in wings] if seats else []}


def seatPrisms(body, surfaces):
    """The volumes the ``surfaces`` take out of the fuselage."""
    stations = FO.stationsOf(body)
    reach = max(s["width"] for s in stations) + 10.0
    depth = FIN_SLOT * max(s["height"] for s in stations)
    prisms = []
    for wing in surfaces:
        face = rootSection(wing)
        frame = WF.frameOf(wing)
        axis = (frame.Placement.Rotation if frame is not None else FreeCAD.Rotation()).multVec(FreeCAD.Vector(0, 1, 0))
        before, length = (depth, depth + 0.1) if _role(wing) == "fin" else (reach, 2.0 * reach)
        face.translate(axis * -before)
        prisms.append(face.extrude(axis * length))
    return prisms
