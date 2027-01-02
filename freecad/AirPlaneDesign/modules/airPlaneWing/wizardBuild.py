#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.1
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License (LGPL)
# as published by the Free Software Foundation; either version 2 of
# the License, or (at your option) any later version.
# for detail see the LICENCE text file.
#
################################################

"""Build a wing from the rows of the wizard, without any user interface.

A *row* describes one panel, root to tip:

    span        length along Y (mm, > 0)
    root_chord  chord at the root of the first panel only; the next panels start
                at the tip chord of the previous one (the junction rib is shared)
    tip_chord   chord at the tip (> 0)
    sweep       X shift of the tip nose relative to the root nose of the panel
    dihedral    height gained over the span (Z)
    twist       absolute twist at the tip, degrees, positive = nose up
    ribs        ribs between the root rib and the tip rib of the panel
    cavity      wall thickness (mm) of a cavity in the panel; None = solid
    rib_thickness  optional: thickness (mm) of the ribs of this panel (0 = flat profiles, default 3); set per panel, never for the wing

The wing is built in the current architecture: a root rib, the path, leading edge
and trailing edge sketches with one segment per panel, one panel per row reading
its segment, chained panels sharing their junction rib. ``planform`` redraws the
edges as an ellipse (see ``planform.applyPlanform``).
"""

__title__ = "FreeCAD Airplane Design - wizard builder"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

import math

from freecad.AirPlaneDesign.modules.airPlaneRib.ribObject import DEFAULT_RIB_THICKNESS

from .wingCommon import FreeCAD, PROFILE_DIR, os

SHAPES = ("elliptic", "elliptic_te", "elliptic_le")
MAX_RIBS = 200
MAX_TWIST = 45.0


class WizardError(Exception):
    """The rows cannot be built (the message says which row and why)."""


def defaultProfile():
    return os.path.join(PROFILE_DIR, "naca", "naca2412.dat")


def _number(row, key, index, default=None):
    value = row.get(key, default)
    if value is None or value == "":
        raise WizardError("panel %d: %s is empty" % (index + 1, key))
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise WizardError("panel %d: %s is not a number (%r)" % (index + 1, key, value))
    if not math.isfinite(value):
        raise WizardError("panel %d: %s is not finite" % (index + 1, key))
    return value


def _thickness(row, index):
    """``rib_thickness`` of a row (optional, mm, 0 = flat profiles): the thickness of the ribs of THAT panel. Without the key: ``DEFAULT_RIB_THICKNESS`` (3 mm)."""
    if row.get("rib_thickness") is None:
        return DEFAULT_RIB_THICKNESS
    if row.get("rib_thickness") == "":
        return 0.0  # a cell of the table that was emptied: flat profiles
    value = _number(row, "rib_thickness", index, 0.0)
    if not 0.0 <= value <= 50.0:
        raise WizardError("panel %d: the thickness of the ribs must be between 0 and 50 mm" % (index + 1))
    return value


def normalizeRows(rows):
    """Validated copy of ``rows`` with every number a float and the root chords
    chained: raises ``WizardError`` naming the panel and the problem."""
    if not rows:
        raise WizardError("the wing needs at least one panel")
    out = []
    chord = None
    for i, row in enumerate(rows):
        span = _number(row, "span", i)
        if span <= 0:
            raise WizardError("panel %d: the span must be positive" % (i + 1))
        tip = _number(row, "tip_chord", i)
        if tip <= 0:
            raise WizardError("panel %d: the tip chord must be positive" % (i + 1))
        if i == 0:
            chord = _number(row, "root_chord", i)
            if chord <= 0:
                raise WizardError("panel 1: the root chord must be positive")
        twist = _number(row, "twist", i, 0.0)
        if abs(twist) > MAX_TWIST:
            raise WizardError("panel %d: the twist must be within +-%g degrees" % (i + 1, MAX_TWIST))
        ribs = _number(row, "ribs", i, 0)
        if ribs != int(ribs) or not 0 <= ribs <= MAX_RIBS:
            raise WizardError("panel %d: ribs must be a whole number from 0 to %d" % (i + 1, MAX_RIBS))
        cavity = row.get("cavity")
        if cavity in (None, "", "-", "N/A", "n/a"):
            cavity = None
        else:
            cavity = _number(row, "cavity", i)
            if cavity <= 0:
                raise WizardError("panel %d: the cavity wall must be positive" % (i + 1))
        out.append(
            {
                "span": span,
                "root_chord": chord,
                "tip_chord": tip,
                "sweep": _number(row, "sweep", i, 0.0),
                "dihedral": _number(row, "dihedral", i, 0.0),
                "twist": twist,
                "ribs": int(ribs),
                "cavity": cavity,
                "rib_thickness": _thickness(row, i),
            }
        )
        chord = tip
    return out


def stationsFromRows(rows):
    """``[(y, z, x_nose, chord), ...]`` for the root and the tip of every panel."""
    rows = normalizeRows(rows)
    y = z = x = 0.0
    stations = [(y, z, x, rows[0]["root_chord"])]
    for row in rows:
        y += row["span"]
        z += row["dihedral"]
        x += row["sweep"]
        stations.append((y, z, x, row["tip_chord"]))
    return stations


def ellipticOutline(root_chord, semi_span, shape="elliptic"):
    """``(chord, nose)``: functions of the span ``y`` (0 at the root) giving the chord
    ``c0*sqrt(1-(y/b)^2)`` (floored at 1 % of the root chord, 1 mm at least, where the
    ellipse closes) and the X of the nose relative to the root nose, for ``shape``:
    ``elliptic`` (leading and trailing edges around a straight quarter-chord line),
    ``elliptic_te`` (leading edge straight) or ``elliptic_le`` (trailing edge straight)."""
    if shape not in SHAPES:
        raise WizardError("unknown elliptic shape %r" % (shape,))
    if root_chord <= 0 or semi_span <= 0:
        raise WizardError("the root chord and the semi-span must be positive")
    floor = max(1.0, 0.01 * root_chord)

    def chord(y):
        return max(root_chord * math.sqrt(max(0.0, 1.0 - (y / semi_span) ** 2)), floor)

    def nose(y):
        c = chord(y)
        if shape == "elliptic":  # quarter-chord line straight
            return root_chord / 4.0 - c / 4.0
        if shape == "elliptic_te":  # leading edge straight
            return 0.0
        return root_chord - c  # elliptic_le: trailing edge straight

    return chord, nose


def ellipticRows(root_chord, semi_span, panels, shape="elliptic", split="equal", ribs=4, dihedral=0.0, twist=0.0, cavity=None):
    """Rows (the scaffold of an elliptic wing): ``panels`` panels whose stations lie
    on the ellipse ``c(y) = c0*sqrt(1-(y/b)^2)``. ``split``: ``equal`` spans, or
    ``tip`` (spans shrinking towards the tip, where the chord drops fastest:
    ``y_k = b*sin(k*pi/(2N))``). ``shape``: see ``ellipticOutline``. The tip chord
    of the last row is the chord floor (``MinTipChord`` of the panel) rather than 0.
    ``cavity``: wall thickness given to every panel (None = solid)."""
    chord, nose = ellipticOutline(root_chord, semi_span, shape)
    if panels < 1:
        raise WizardError("an elliptic wing needs at least one panel")
    if split not in ("equal", "tip"):
        raise WizardError("unknown panel split %r" % (split,))
    if split == "equal":
        ys = [semi_span * k / panels for k in range(panels + 1)]
    else:
        ys = [semi_span * math.sin(k * math.pi / (2 * panels)) for k in range(panels + 1)]
    rows = []
    for k in range(1, panels + 1):
        span = ys[k] - ys[k - 1]
        rows.append(
            {
                "span": span,
                "root_chord": root_chord,
                "tip_chord": chord(ys[k]),
                "sweep": nose(ys[k]) - nose(ys[k - 1]),
                "dihedral": dihedral * span / semi_span,
                "twist": twist * ys[k] / semi_span,
                "ribs": ribs,
                "cavity": cavity,
            }
        )
    return rows


def planformArea(rows):
    """Half-wing planform area (mm^2) of the trapezoids between the stations (``core.surface``)."""
    from freecad.AirPlaneDesign.core.surface import surface_quantities

    stations, y = [], 0.0
    for k, r in enumerate(normalizeRows(rows)):
        if k == 0:
            stations.append((0.0, r["root_chord"]))
        y += r["span"]
        stations.append((y, r["tip_chord"]))
    return surface_quantities(stations, symmetric=False)["area"]


def _attach(wing, base):
    """Hang ``wing`` on the plane (or wing group) ``base``, like the Wing command."""
    if base is None:
        return
    if hasattr(base, "Wings"):
        base.Wings = list(base.Wings or []) + [wing]
    if hasattr(base, "Group"):
        base.Group = list(base.Group or []) + [wing]


def buildWing(doc, rows, profile=None, planform=None, name=None, attach_to=None, warnings=None, role=None, frame=False):
    """Build the wing described by ``rows`` in ``doc`` and return it.

    ``planform``: None (the edges are the polylines through the stations) or one
    of ``SHAPES`` (they are redrawn as an ellipse). ``attach_to``: a plane the new
    wing is hung on. Raises ``WizardError`` before touching the document if the
    rows are wrong. A cavity the geometry cannot take (a wall too thick for the
    section) does not stop the build: the panel stays solid and the reason is
    appended to ``warnings`` (a list) and printed in the console. ``role``: None (a wing) or one of
    ``wingObject.ROLES`` (*wing*, *stabiliser*, *fin*); it only names the surface for now. ``frame``: put the new wing in
    a frame of its own (``wingFrame.wrapWing``, nothing moves) once it is built.
    """
    from .wingCommand import createWingSkeleton
    from .wingObject import ROLES, Wing
    from .wingViewProvider import ViewProviderWing

    if role is not None and role not in ROLES:
        raise WizardError("the role must be one of %s" % ", ".join(ROLES))
    from .wpanelCommand import buildSegmentPanel

    rows = normalizeRows(rows)  # validated first: nothing is created for wrong input
    if planform is not None and planform not in SHAPES:
        raise WizardError("unknown planform %r" % (planform,))
    stations = stationsFromRows(rows)

    wing = doc.addObject("Part::FeaturePython", "Wing")
    Wing(wing, [])
    if role is not None:
        wing.Role = role  # validated above, before the document was touched
        wing.Symmetric = role != "fin"  # a fin is one surface, a wing and a stabiliser are a half and its mirror image
    if wing.ViewObject is not None:
        ViewProviderWing(wing.ViewObject)
    if name:
        wing.Label = name
    createWingSkeleton(doc, wing, stations, profile or defaultProfile())
    _attach(wing, attach_to)
    panels = []
    for index, row in enumerate(rows):
        panel = buildSegmentPanel(wing, index, items=row["ribs"] + 2)
        if abs(row["twist"]) > 1e-9:
            panel.TipTwist = row["twist"]
            doc.recompute()
        if abs(float(panel.RibThickness) - row["rib_thickness"]) > 1e-9:  # a new panel is 3 mm: a row of 0 makes it flat
            panel.RibThickness = row["rib_thickness"]  # its ribs follow, and keep it when they are rebuilt
            doc.recompute()
        panels.append(panel)
    if planform is not None:
        from .planform import applyPlanform

        applyPlanform(wing, planform)
    for panel, row in zip(panels, rows):
        if row["cavity"] is not None:
            from freecad.AirPlaneDesign.modules.airPlaneCavity import airPlaneCavityDoc

            panel.Solid = True  # a cavity needs a solid panel to shell (the default panel is a surface)
            doc.recompute()
            try:
                airPlaneCavityDoc.addCavityToPanel(doc, panel, row["cavity"])
            except Exception as exc:  # a refused wall: the panel stays solid
                message = "%s: cavity of %g mm not made, panel left solid (%s)" % (panel.Label, row["cavity"], exc)
                FreeCAD.Console.PrintWarning("Wing wizard: " + message + "\n")
                if warnings is not None:
                    warnings.append(message)
    doc.recompute()
    if frame:
        from .wingFrame import wrapWing

        wrapWing(wing)
    return wing
