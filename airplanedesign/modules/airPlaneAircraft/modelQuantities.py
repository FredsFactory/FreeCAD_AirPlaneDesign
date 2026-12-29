"""The quantities of a ``Plane`` read from its surfaces and fuselage (roadmap 8.7.3): ``core.aircraft``. Nothing is written in the document.

x is that of the model (towards the tail); ``from_nose`` and ``from_wing_leading_edge`` place the centre of gravity on the built model."""

__title__ = "AirPlaneDesign - quantities of the model"

import FreeCAD

from airplanedesign.core import aircraft as A
from airplanedesign.i18n import translate
from airplanedesign.modules.airPlaneFuselage import fuselageObject as FO
from airplanedesign.modules.airPlaneStructure.spar import distinctRibs, ribsOfWing
from airplanedesign.modules.airPlaneWing import wingFrame as WF
from airplanedesign.modules.airPlaneWing import wingQuantities as WQ

ROLES = ("wing", "stabiliser", "fin")


def _volume(wing):
    """The volume enclosed by the skin, both halves of a symmetric surface: the areas of the rib profiles, integrated along the span (exact for
    a straight taper)."""
    from airplanedesign.modules.airPlaneWing.wpanelObject import WingPanel

    sections = sorted(((r.Placement.Base.y, WingPanel._skinSection(r).Area) for r in distinctRibs(ribsOfWing(wing))), key=lambda t: t[0])
    total = sum((yb - ya) * (a + b + (a * b) ** 0.5) / 3.0 for (ya, a), (yb, b) in zip(sections, sections[1:]))
    return 2.0 * total if WQ._isSymmetric(wing, None) else total


def surfaceOf(wing):
    """The quantities of one surface, with ``x_le`` (the leading edge of its mean chord, in the model) and ``volume``."""
    q = WQ.wingQuantities(wing)
    point = FreeCAD.Vector(q["mac_x_le"], q["mac_y"], 0)
    frame = WF.frameOf(wing)
    if frame is not None:
        point = frame.Placement.multVec(point)
    q["x_le"], q["volume"] = point.x, _volume(wing)
    return q


def modelQuantities(plane, mass=None, static_margin=A.STATIC_MARGIN):
    """``{"wing", "stabiliser", "fin", "fuselage", "tail", "balance", "loading"}`` of ``plane`` (a missing part is None)."""
    found = {role: [] for role in ROLES}
    for wing in plane.Wings or []:
        found.setdefault(str(getattr(wing, "Role", "wing")), []).append(wing)
    if not found["wing"]:
        raise ValueError(translate("Aircraft", "%s has no wing") % plane.Label)
    surfaces = {role: A.combine(surfaceOf(w) for w in found[role]) for role in ROLES}
    out = dict(surfaces)
    out.update(A.model_quantities(surfaces["wing"], surfaces["stabiliser"], surfaces["fin"], mass, static_margin))
    body = next(iter(FO.fuselagesOf(plane)), None)
    nose = None
    out["fuselage"] = None
    if body is not None:
        nose = body.Placement.Base.x + float(body.StationX[0])
        out["fuselage"] = {"length": float(body.FuselageLength), "volume": body.FuselageVolume.Value, "wetted_area": body.WettedArea.Value, "nose_x": nose}
    root = WQ.stationsOf(found["wing"][0])[0]
    frame = WF.frameOf(found["wing"][0])
    edge = frame.Placement.multVec(FreeCAD.Vector(root[2], root[0], 0)).x if frame is not None else root[2]
    balance = out["balance"]
    balance["from_wing_leading_edge"] = balance["cg_x"] - edge
    balance["from_nose"] = None if nose is None else balance["cg_x"] - nose
    return out
