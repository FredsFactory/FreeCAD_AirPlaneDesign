"""Planform quantities of a built wing (roadmap 8.0.6): the stations are read from its ribs, the computation is
``freecad.AirPlaneDesign.core.surface`` (pure Python, tested against analytic references).

A rib is a station: its span position is the Y of its placement, its chord the ``Chord`` property, its leading edge
the X of its placement. The span position is the **projected** Y (the dihedral of the wizard is a height gained, it does
not change Y: the quantities do not depend on it). The chord is the **length of the chord line of the rib**: the twist is
not projected, so the area is slightly above the strictly projected one (measured: +0.04 % for 3 degrees of twist at the
tip, +0.45 % for 10 degrees). Nothing is written in the document."""

__title__ = "FreeCAD Airplane Design - wing quantities"

from freecad.AirPlaneDesign.core.surface import SurfaceError, surface_quantities
from freecad.AirPlaneDesign.i18n import translate


def _panelStations(wing):
    """``[(panel, [(y, chord, x_le), ...]), ...]``: the stations of each panel, from its own root to its tip. A panel whose list
    of ribs does not hold the junction rib (the last one of the panel before) is given it."""
    out = []
    for k, panel in enumerate(wing.WingPanels):
        if "Ribs" not in panel.PropertiesList:
            raise SurfaceError(translate("WingQuantities", "%s is a panel of an older format (no ribs): convert the wing first") % panel.Label)
        panel_ribs = list(panel.Ribs)
        if not panel_ribs:
            raise SurfaceError(translate("WingQuantities", "%s has no rib") % panel.Label)
        if k == 0:
            # the root rib of the wing is the first rib of its first panel. In an older wing the panel only holds the
            # ribs after the root, the root being defined by the edge sketches (its ``Base`` is a 100 mm template at
            # the origin): the chord at the root is then unknown here, and a wrong number is worse than none.
            base = getattr(panel, "Base", None)
            if base is not None and abs(panel_ribs[0].Placement.Base.y - base.Placement.Base.y) > 1e-3:
                raise SurfaceError(translate("WingQuantities", "%s has no rib at its root (an older wing, defined by its edge sketches): rebuild it with the wizard") % wing.Label)
        rows = sorted(((r.Placement.Base.y, float(r.Chord), r.Placement.Base.x) for r in panel_ribs), key=lambda t: t[0])
        if out and rows[0][0] - out[-1][1][-1][0] > 1e-6:
            rows.insert(0, out[-1][1][-1])
        out.append((panel, rows))
    return out


def _merged(rows):
    """``rows`` sorted by span, two ribs at the same span (a shared junction) being one station."""
    merged = []
    for row in sorted(rows, key=lambda t: t[0]):
        if merged and abs(row[0] - merged[-1][0]) < 1e-6:
            continue
        merged.append(row)
    return merged


def stationsOf(wing):
    """``[(y, chord, x_le), ...]`` of the ribs of ``wing`` from the root to the tip (each rib once)."""
    return _merged(row for _panel, rows in _panelStations(wing) for row in rows)


def _isSymmetric(wing, symmetric):
    return bool(getattr(wing, "Symmetric", True)) if symmetric is None else symmetric


def wingQuantities(wing, symmetric=None):
    """The quantities of ``wing`` (see ``core.surface.surface_quantities``); ``SurfaceError`` if it has no surface.
    ``symmetric`` None: the ``Symmetric`` property of the wing (true for a document that predates it)."""
    rows = stationsOf(wing)
    if len(rows) < 2 or rows[-1][0] - rows[0][0] <= 1e-6:
        raise SurfaceError(translate("WingQuantities", "%s does not run along the span axis Y (a fin or a wing built in another frame): its planform quantities need the local frame of 8.0.1b") % wing.Label)
    return surface_quantities(rows, symmetric=_isSymmetric(wing, symmetric))


def panelQuantities(wing, symmetric=None):
    """The quantities of each panel of ``wing``, root to tip: ``{"name", "label", "span" (of one side), "area" (of both sides
    of a symmetric wing, like the whole), "taper", "share" (of the area of the wing)}``. Call it after ``wingQuantities``."""
    symmetric = _isSymmetric(wing, symmetric)
    total = wingQuantities(wing, symmetric)["area"]
    out = []
    for panel, rows in _panelStations(wing):
        q = surface_quantities(_merged(rows), symmetric=symmetric)
        out.append({"name": panel.Name, "label": panel.Label, "span": q["semi_span"], "area": q["area"], "taper": q["taper"], "share": q["area"] / total})
    return out
