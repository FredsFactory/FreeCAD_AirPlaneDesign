"""The quantities of a ``Plane`` read from its surfaces and fuselage (roadmap 8.7.3): ``core.aircraft``. Nothing is written in the document.

x is that of the model (towards the tail); ``from_nose`` and ``from_wing_leading_edge`` place the centre of gravity on the built model."""

__title__ = "AirPlaneDesign - quantities of the model"

import csv

import FreeCAD

from freecad.AirPlaneDesign.core import aircraft as A
from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.modules.airPlaneFuselage import fuselageObject as FO
from freecad.AirPlaneDesign.modules.airPlaneStructure.spar import distinctRibs, ribsOfWing
from freecad.AirPlaneDesign.modules.airPlaneWing import wingFrame as WF
from freecad.AirPlaneDesign.modules.airPlaneWing import wingQuantities as WQ
from freecad.AirPlaneDesign.undo import undoStep

ROLES = ("wing", "stabiliser", "fin")


def _volume(wing):
    """The volume enclosed by the skin, both halves of a symmetric surface: the areas of the rib profiles, integrated along the span (exact for
    a straight taper)."""
    from freecad.AirPlaneDesign.modules.airPlaneWing.wpanelObject import WingPanel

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


def modelData(plane):
    """``(mass in g or None, static margin in %)`` kept on ``plane``."""
    mass = float(getattr(plane, "ModelMass", 0.0))
    return (mass if mass > 0 else None), float(getattr(plane, "StaticMargin", A.STATIC_MARGIN))


def setModelData(plane, mass=None, static_margin=None):
    """Keep the mass (g; 0: unknown) and the static margin on ``plane``, as ONE undo step; None: left as it is. ``ValueError``: nothing changed."""
    old_mass, old_margin = modelData(plane)
    mass = (old_mass or 0.0) if mass is None else float(mass)
    margin = old_margin if static_margin is None else float(static_margin)
    if not 0 <= mass < float("inf"):
        raise ValueError(translate("Aircraft", "the mass cannot be negative"))
    if not -20.0 <= margin <= 50.0:
        raise ValueError(translate("Aircraft", "the static margin is between -20 and 50 %"))
    if mass == (old_mass or 0.0) and margin == old_margin:
        return
    with undoStep(plane.Document, translate("UndoStep", "Mass and balance")):
        for name, value, tip in (("ModelMass", mass, "Mass of the model, g (0: unknown)"), ("StaticMargin", margin, "Static margin, % of the mean chord")):
            if name not in plane.PropertiesList:
                plane.addProperty("App::PropertyFloat", name, "Base", tip)
            setattr(plane, name, value)


def modelQuantities(plane, mass=None, static_margin=None):
    """``{"wing", "stabiliser", "fin", "fuselage", "tail", "balance", "loading"}`` of ``plane`` (a missing part is None). The mass and margin not given are those kept on the plane."""
    kept_mass, kept_margin = modelData(plane)
    mass = kept_mass if mass is None else mass
    static_margin = kept_margin if static_margin is None else static_margin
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


SURFACES = (("wing", QT_TRANSLATE_NOOP("Aircraft", "Wing")), ("stabiliser", QT_TRANSLATE_NOOP("Aircraft", "Stabiliser")),
            ("fin", QT_TRANSLATE_NOOP("Aircraft", "Fin")))
# (key, label, unit, factor from mm / mm2 / mm3, decimals)
SURFACE_ROWS = (("area", QT_TRANSLATE_NOOP("Aircraft", "Area"), "dm²", 1e-4, 2), ("span", QT_TRANSLATE_NOOP("Aircraft", "Span"), "mm", 1.0, 0),
                ("aspect_ratio", QT_TRANSLATE_NOOP("Aircraft", "Aspect ratio"), "", 1.0, 2), ("root_chord", QT_TRANSLATE_NOOP("Aircraft", "Root chord"), "mm", 1.0, 0),
                ("tip_chord", QT_TRANSLATE_NOOP("Aircraft", "Tip chord"), "mm", 1.0, 0), ("taper", QT_TRANSLATE_NOOP("Aircraft", "Taper ratio"), "", 1.0, 2),
                ("mac", QT_TRANSLATE_NOOP("Aircraft", "Mean aerodynamic chord"), "mm", 1.0, 1), ("mac_y", QT_TRANSLATE_NOOP("Aircraft", "Mean chord: from the root"), "mm", 1.0, 1),
                ("volume", QT_TRANSLATE_NOOP("Aircraft", "Volume"), "dm³", 1e-6, 3))
OTHER_ROWS = (
    ("fuselage", QT_TRANSLATE_NOOP("Aircraft", "Fuselage"), (("length", QT_TRANSLATE_NOOP("Aircraft", "Length"), "mm", 1.0, 0),
                                                            ("volume", QT_TRANSLATE_NOOP("Aircraft", "Volume"), "dm³", 1e-6, 2),
                                                            ("wetted_area", QT_TRANSLATE_NOOP("Aircraft", "Wetted area"), "dm²", 1e-4, 1))),
    ("tail", QT_TRANSLATE_NOOP("Aircraft", "Tail"), (("horizontal_arm", QT_TRANSLATE_NOOP("Aircraft", "Horizontal tail arm"), "mm", 1.0, 0),
                                                     ("horizontal_volume", QT_TRANSLATE_NOOP("Aircraft", "Horizontal tail volume"), "", 1.0, 3),
                                                     ("vertical_arm", QT_TRANSLATE_NOOP("Aircraft", "Vertical tail arm"), "mm", 1.0, 0),
                                                     ("vertical_volume", QT_TRANSLATE_NOOP("Aircraft", "Vertical tail volume"), "", 1.0, 3))),
    ("balance", QT_TRANSLATE_NOOP("Aircraft", "Balance"), (("neutral_point_percent", QT_TRANSLATE_NOOP("Aircraft", "Neutral point (estimate)"), "% MAC", 1.0, 1),
                                                           ("cg_percent", QT_TRANSLATE_NOOP("Aircraft", "Centre of gravity"), "% MAC", 1.0, 1),
                                                           ("from_wing_leading_edge", QT_TRANSLATE_NOOP("Aircraft", "Centre of gravity behind the wing root leading edge"), "mm", 1.0, 1),
                                                           ("from_nose", QT_TRANSLATE_NOOP("Aircraft", "Centre of gravity from the nose"), "mm", 1.0, 1))),
    ("loading", QT_TRANSLATE_NOOP("Aircraft", "Loading"), (("wing_loading", QT_TRANSLATE_NOOP("Aircraft", "Wing loading"), "g/dm²", 1.0, 1),)),
)


def table(quantities):
    """The rows of the window and of the CSV file: ``(group, None, "", "")`` for a title, then ``(group, name, value, unit)``; what is unknown
    (no tail, no mass, no fuselage) is left out, and so is a title with nothing under it."""
    out = []
    for key, title, rows in [(k, t, SURFACE_ROWS) for k, t in SURFACES] + list(OTHER_ROWS):
        values = quantities.get(key)
        if not values:
            continue
        group = translate("Aircraft", title)
        found = [(group, translate("Aircraft", label), "%.*f" % (decimals, values[name] * factor), unit)
                 for name, label, unit, factor, decimals in rows if values.get(name) is not None]
        if found:
            out += [(group, None, "", "")] + found
    return out


def exportCsv(plane, path, mass=None, static_margin=None):
    """Write the quantities of ``plane`` in ``path`` (UTF-8, comma separated, decimal point); returns the path. ``ValueError`` if it cannot."""
    rows = [row for row in table(modelQuantities(plane, mass, static_margin)) if row[1] is not None]
    try:
        with open(path, "w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow([translate("Aircraft", "Part"), translate("Aircraft", "Quantity"), translate("Aircraft", "Value"), translate("Aircraft", "Unit")])
            writer.writerows(rows)
    except OSError as error:
        raise ValueError(translate("Manufacturing", "the files could not be written: %s") % error)
    return path
