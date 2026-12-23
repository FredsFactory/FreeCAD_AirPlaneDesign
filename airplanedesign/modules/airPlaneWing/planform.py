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

__title__ = "FreeCAD Airplane Design - planform shape"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

import math

from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate
from airplanedesign.undo import undoStep

from .wingCommon import FreeCAD, FreeCADGui, Part, QtCore, os, smWB_icons_path  # noqa: F401
from .panelGeometry import orientedSegments

try:
    import Sketcher
except ImportError:  # pragma: no cover (outside FreeCAD)
    Sketcher = None

SHAPES = {
    "straight": QT_TRANSLATE_NOOP("Planform", "Straight (lines through the current stations)"),
    "elliptic": QT_TRANSLATE_NOOP("Planform", "Elliptic (leading and trailing edges, quarter-chord line straight)"),
    "elliptic_te": QT_TRANSLATE_NOOP("Planform", "Elliptic trailing edge (leading edge kept)"),
    "elliptic_le": QT_TRANSLATE_NOOP("Planform", "Elliptic leading edge (trailing edge kept)"),
}
DEFAULT_RIBS = 4  # intermediate ribs per panel proposed for an elliptic planform


class PlanformError(Exception):
    """The planform cannot be applied (reason in the message)."""


def chord_at(c0, b, y):
    """Chord of a semi-elliptic planform: ``c0 * sqrt(1 - (y/b)^2)``."""
    return c0 * math.sqrt(max(0.0, 1.0 - (y / b) ** 2))


def _crossing_x(sketch, y):
    """X of the whole ``sketch`` at the span (Y) ``y`` (continued if it stops short)."""
    shape = sketch.Shape
    size = 4 * shape.BoundBox.DiagonalLength + 1000
    plane = Part.Plane(FreeCAD.Vector(0, y, 0), FreeCAD.Vector(0, 1, 0)).toShape(-size, size, -size, size)
    points = [v.Point for v in shape.section(plane).Vertexes]
    if not points:
        raise PlanformError("%s does not reach the span %.1f" % (sketch.Label, y))
    return points[0].x


def _end_pos(sketch, index, point):
    return min((1, 2), key=lambda pos: (sketch.getPoint(index, pos) - point).Length)


def _ellipse_arc(center_x, center_y, a, b, side, y0, y1):
    """Arc of the ellipse of centre (``center_x``, ``center_y``), semi-axes ``a``
    along X and ``b`` along Y, on ``side`` (+1: x >= centre, -1: x <= centre), from
    span ``y0`` to ``y1`` (relative to the centre, 0 <= y0 < y1 <= b)."""
    V = FreeCAD.Vector
    if a >= b:
        ellipse = Part.Ellipse(V(center_x + a, center_y, 0), V(center_x, center_y + b, 0), V(center_x, center_y, 0))
    else:
        ellipse = Part.Ellipse(V(center_x, center_y + b, 0), V(center_x + a, center_y, 0), V(center_x, center_y, 0))
    def point(y):
        return V(center_x + side * a * math.sqrt(max(0.0, 1.0 - (y / b) ** 2)), center_y + y, 0)

    u0, u1 = ellipse.parameter(point(y0)), ellipse.parameter(point(y1))
    # the short way round (a quarter at most), counter-clockwise in the parameter
    if (u1 - u0) % (2 * math.pi) > math.pi:
        u0, u1 = u1, u0
    while u1 <= u0:
        u1 += 2 * math.pi
    return Part.ArcOfEllipse(ellipse, u0, u1), point(y0), point(y1)


def _rewrite(sketch, pieces):
    """Replace the geometry of ``sketch`` by ``pieces`` ((geometry, start, end) in
    sketch coordinates, root to tip), joined end to start by coincident constraints."""
    sketch.deleteAllGeometry()
    for geometry, _a, _b in pieces:
        sketch.addGeometry(geometry, False)
    sketch.recompute()
    for index in range(len(pieces) - 1):
        tip = pieces[index][2]
        sketch.addConstraint(
            Sketcher.Constraint(
                "Coincident",
                index, _end_pos(sketch, index, tip),
                index + 1, _end_pos(sketch, index + 1, pieces[index + 1][1]),
            )
        )
    sketch.recompute()


def _root(wing):
    from airplanedesign.modules.airPlaneRib.ribProfile import wingRoot

    root = wingRoot(wing)
    if root is None:
        raise PlanformError("%s has no rib list: it was made with an older release (convert it first)" % wing.Label)
    return root


def stations(wing):
    """Spans (global Y) of the root rib and of the end of every path segment."""
    root = _root(wing).Placement.Base
    segments = orientedSegments(wing.PathSketch.Shape, root)
    if not segments:
        raise PlanformError("%s has an empty path" % wing.Label)
    ys = [segments[0].valueAt(segments[0].FirstParameter).y]
    for edge in segments:
        ys.append(edge.valueAt(edge.LastParameter).y)
    return ys


def applyPlanform(wing, shape, ribs=None):
    """Draw the leading and / or trailing edge of ``wing`` as ``shape``.

    ``shape``: ``straight``, ``elliptic``, ``elliptic_te`` or ``elliptic_le``
    (see ``SHAPES``). One segment per panel is written to the sketches, the
    segments joined by coincident constraints; an elliptic planform is one
    ellipse (root chord ``c0``, semi-span ``b``: chord ``c0*sqrt(1-(y/b)^2)``)
    cut at the stations of the path. ``ribs``: intermediate ribs to give each
    panel. Returns the list of stations.
    """
    if shape not in SHAPES:
        raise PlanformError("unknown planform %r" % shape)
    for name in ("PathSketch", "LeadingEdgeSketch", "TrailingEdgeSketch"):
        if getattr(wing, name, None) is None:
            raise PlanformError("%s does not hold its edges in single sketches (convert it first)" % wing.Label)
    le, te = wing.LeadingEdgeSketch, wing.TrailingEdgeSketch
    for sketch in (le, te):
        if not sketch.Placement.isIdentity():
            raise PlanformError("%s is not in the XY plane" % sketch.Label)
    ys = stations(wing)
    y_root, span = ys[0], ys[-1] - ys[0]
    if span <= 1e-6:
        raise PlanformError("the path of %s has no span" % wing.Label)
    c0 = float(_root(wing).Chord)
    x_le0, x_te0 = _crossing_x(le, y_root), _crossing_x(te, y_root)
    chord0 = x_te0 - x_le0 if abs(x_te0 - x_le0) > 1e-6 else c0
    V = FreeCAD.Vector
    rel = [y - y_root for y in ys]
    new = {}
    panels = list(wing.WingPanels)
    for p in panels:
        p.Proxy._suspended = True  # one rebuild at the end, not one per property
    try:
        if shape == "straight":
            for key, sketch in (("le", le), ("te", te)):
                xs = [_crossing_x(sketch, y) for y in ys]
                new[key] = (sketch, [(Part.LineSegment(V(xs[i], ys[i], 0), V(xs[i + 1], ys[i + 1], 0)),
                                      V(xs[i], ys[i], 0), V(xs[i + 1], ys[i + 1], 0)) for i in range(len(ys) - 1)])
        else:
            if shape == "elliptic":
                x_qc = x_le0 + chord0 / 4.0
                recipes = {"le": (x_qc, chord0 / 4.0, -1), "te": (x_qc, 3.0 * chord0 / 4.0, +1)}
            elif shape == "elliptic_te":
                recipes = {"te": (x_le0, chord0, +1)}
            else:  # elliptic_le
                recipes = {"le": (x_te0, chord0, -1)}
            for key, (cx, a, side) in recipes.items():
                pieces = [_ellipse_arc(cx, y_root, a, span, side, rel[i], rel[i + 1]) for i in range(len(rel) - 1)]
                new[key] = (le if key == "le" else te, pieces)
        for sketch, pieces in new.values():
            _rewrite(sketch, pieces)
        if ribs is not None:
            for p in panels:
                p.Items = int(ribs) + 2
                p.IntermediateRibs = int(ribs)
    finally:
        for p in panels:
            p.Proxy._suspended = False
    for p in panels:
        p.Proxy.deleteAllRib(p, reuse_intermediate=True)
        p.Proxy.execute(p, False)
    wing.Document.recompute()
    return ys


def changePlanform(wing, shape, ribs=None):
    """The work of the *Planform shape* command: ``applyPlanform`` as ONE undo step (the sketches, the ribs it rebuilds, the panels)."""
    with undoStep(wing.Document, translate("UndoStep", "Wing planform")):
        return applyPlanform(wing, shape, ribs)


def newEllipticWing(base=None):
    """The work of *New elliptic wing*: the wing and its elliptic planform as ONE undo step. Returns the wing."""
    from .wingCommand import createWing

    doc = FreeCAD.ActiveDocument
    with undoStep(doc, translate("UndoStep", "New elliptic wing")):
        wing = createWing(base)
        applyPlanform(wing, "elliptic", DEFAULT_RIBS)
    return wing


class CommandPlanform:
    "Menu command: shape of the leading and trailing edges of the selected wing."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "wing2.png"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignPlanform", "Planform shape..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignPlanform", "Give the selected wing a straight or an elliptic leading / trailing edge "
            "(chord c0*sqrt(1-(y/b)^2)); the edges are rewritten in the wing sketches"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        from .panelRibs import panelsOf
        from .wpanelObject import WingPanel

        wing = None
        for s in FreeCADGui.Selection.getSelectionEx():
            wing = s.Object if hasattr(s.Object, "WingPanels") else WingPanel._wingOf(s.Object)
        if wing is None:
            FreeCAD.Console.PrintError("Planform shape: select a wing (or one of its panels)\n")
            return
        from PySide import QtWidgets

        labels = list(SHAPES.values())
        choice, ok = QtWidgets.QInputDialog.getItem(None, "Planform shape", "Shape of the edges", labels, 1, False)
        if not ok:
            return
        shape = [k for k, v in SHAPES.items() if v == choice][0]
        ribs = None
        if shape != "straight":
            ribs, ok = QtWidgets.QInputDialog.getInt(
                None, "Planform shape", "Ribs between the root and the tip rib of each panel", DEFAULT_RIBS, 0, 200
            )
            if not ok:
                return
        try:
            changePlanform(wing, shape, ribs)
        except PlanformError as exc:
            FreeCAD.Console.PrintError("Planform shape: %s\n" % exc)


class CommandEllipticWing:
    "Menu command: a new wing with an elliptic planform."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "wing2.png"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignEllipticWing", "New elliptic wing"),
            "ToolTip": "Create a wing like the Wing command does, with an elliptic planform "
            "and %d ribs between its root and tip rib" % DEFAULT_RIBS,
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        from .wingCommand import CommandWing, selectedBase

        try:
            wing = newEllipticWing(selectedBase())
        except PlanformError as exc:
            FreeCAD.Console.PrintError("New elliptic wing: %s\n" % exc)
            return
        CommandWing.show(wing)


if FreeCAD.GuiUp:
    from airplanedesign.live import register

    register("airPlaneDesignPlanform", CommandPlanform())
    register("airPlaneDesignEllipticWing", CommandEllipticWing())
