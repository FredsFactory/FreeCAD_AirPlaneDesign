"""Planform quantities of a built wing (roadmap 8.0.6): the stations are read from its ribs, the computation is
``airplanedesign.core.surface`` (pure Python, tested against analytic references).

A rib is a station: its span position is the Y of its placement, its chord the ``Chord`` property, its leading edge
the X of its placement. The span position is the **projected** Y (the dihedral of the wizard is a height gained, it does
not change Y: the quantities do not depend on it). The chord is the **length of the chord line of the rib**: the twist is
not projected, so the area is slightly above the strictly projected one (measured: +0.04 % for 3 degrees of twist at the
tip, +0.45 % for 10 degrees). Nothing is written in the document."""

__title__ = "FreeCAD Airplane Design - wing quantities"

from airplanedesign.core.surface import SurfaceError, surface_quantities


def stationsOf(wing):
    """``[(y, chord, x_le), ...]`` of the ribs of ``wing`` from the root to the tip (each rib once)."""
    ribs = {}
    for k, panel in enumerate(wing.WingPanels):
        if "Ribs" not in panel.PropertiesList:
            raise SurfaceError("%s is a panel of an older format (no ribs): convert the wing first" % panel.Label)
        panel_ribs = list(panel.Ribs)
        if not panel_ribs:
            raise SurfaceError("%s has no rib" % panel.Label)
        if k == 0:
            # the root rib of the wing is the first rib of its first panel. In an older wing the panel only holds the
            # ribs after the root, the root being defined by the edge sketches (its ``Base`` is a 100 mm template at
            # the origin): the chord at the root is then unknown here, and a wrong number is worse than none.
            base = getattr(panel, "Base", None)
            if base is not None and abs(panel_ribs[0].Placement.Base.y - base.Placement.Base.y) > 1e-3:
                raise SurfaceError("%s has no rib at its root (an older wing, defined by its edge sketches): rebuild it with the wizard" % wing.Label)
        for rib in panel_ribs:
            ribs[rib.Name] = rib
    rows = sorted(((r.Placement.Base.y, float(r.Chord), r.Placement.Base.x) for r in ribs.values()), key=lambda t: t[0])
    merged = []
    for row in rows:  # two ribs at the same span (a shared junction) are one station
        if merged and abs(row[0] - merged[-1][0]) < 1e-6:
            continue
        merged.append(row)
    return merged


def wingQuantities(wing, symmetric=None):
    """The quantities of ``wing`` (see ``core.surface.surface_quantities``); ``SurfaceError`` if it has no surface.
    ``symmetric`` None: the ``Symmetric`` property of the wing (true for a document that predates it)."""
    if symmetric is None:
        symmetric = bool(getattr(wing, "Symmetric", True))
    rows = stationsOf(wing)
    if len(rows) < 2 or rows[-1][0] - rows[0][0] <= 1e-6:
        raise SurfaceError("%s does not run along the span axis Y (a fin or a wing built in another frame): its planform quantities need the local frame of 8.0.1b" % wing.Label)
    return surface_quantities(rows, symmetric=symmetric)
