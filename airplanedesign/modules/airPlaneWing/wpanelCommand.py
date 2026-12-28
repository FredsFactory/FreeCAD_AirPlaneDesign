#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.1
#
# For FreeCAD Versions = or > 0.17 Revision xxxx
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License (LGPL)
# as published by the Free Software Foundation; either version 2 of
# the License, or (at your option) any later version.
# for detail see the LICENCE text file.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Library General Public License for more details.
#
__title__ = "FreeCAD Airplane Design - wing panel command"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

# Import des modules FreeCAD avec autocomplétion
try:
    # Import direct si dans FreeCAD
    import FreeCADGui, FreeCAD
    from FreeCAD import Vector
    import Part, Draft

    # Import du module d'autocomplétion pour une meilleure expérience de développement
    from freecad_imports import App, Gui, Console
except ImportError:
    # Import des stubs si hors FreeCAD (pour l'autocomplétion VS Code)
    from freecad_imports import App, Gui, Vector, Part, Draft, Console

    FreeCAD = App  # Alias pour compatibilité
    FreeCADGui = Gui  # Alias pour compatibilité

from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate
from airplanedesign.undo import undoStep
from PySide import QtGui, QtCore
import math
import os
import Sketcher
import WorkingPlane
import CompoundTools.Explode

import CompoundTools

from .panelCommon import smWB_icons_path
from .panelGeometry import orientedSegments
from .wpanelObject import WingPanel
from .wpanelViewProvider import ViewProviderPanel


def buildSegmentPanel(wing, segment=0, items=None):
    """Create the panel that reads ``segment`` of the wing's leading-edge,
    trailing-edge and path sketches (``wing.LeadingEdgeSketch`` ...).

    Segment 0 starts from the wing's root rib; a later segment starts from the
    tip rib of the previous panel, shared (see ``RootRibShared``). The sketches
    are shared by all the panels of the wing: nothing is copied, editing a
    sketch moves the ribs of every panel that reads it. Returns the new panel.
    """
    doc = wing.Document
    previous = wing.WingPanels[-1] if segment and wing.WingPanels else None
    root = wing.RootRib if previous is None else previous.Ribs[-1]
    if items is None:
        items = 5 if previous is None else int(previous.Items)
    panel = doc.addObject("Part::FeaturePython", "WingPanel%d" % segment)
    WingPanel(
        panel,
        root,
        wing.PathSketch,
        None,
        wing.LeadingEdgeSketch,
        wing.TrailingEdgeSketch,
        200,
        100,
        100,
        0,
        0,
        items=items,
        segment=segment,
    )
    if panel.ViewObject is not None:
        ViewProviderPanel(panel.ViewObject)
    if previous is not None:
        # chained: root rib = tip rib of the previous panel (RootRibShared
        # switches to a rib of its own); same rib plane normal, so that the
        # first rib is exactly the shared tip rib and not a copy of it
        panel.Proxy.addChainProperties(panel, previous)
        panel.Axis = previous.Axis
    wing.WingPanels = list(wing.WingPanels) + [panel]
    from .wingFrame import syncFrame

    syncFrame(wing)  # the panel and its ribs go in the frame of the wing, if it has one
    doc.recompute()
    if panel.Ribs:
        panel.Ribs[-1].Label = "WingTipRib" + ("%03d" % segment if segment else "")
    return panel


def _hasSketches(wing):
    """True if ``wing`` holds its panels in single leading edge / trailing edge /
    path sketches (wings made since phase 9)."""
    return all(
        getattr(wing, name, None) is not None
        for name in ("LeadingEdgeSketch", "TrailingEdgeSketch", "PathSketch")
    )


def _tipEnd(shape, tip_point):
    """End of the curve ``shape`` nearest to ``tip_point``: the point and the
    unit tangent pointing out of the curve there."""
    edges = Part.__sortEdges__(shape.Edges)
    first, last = edges[0], edges[-1]
    start = first.valueAt(first.FirstParameter)
    end = last.valueAt(last.LastParameter)
    if (end - tip_point).Length <= (start - tip_point).Length:
        tangent = last.tangentAt(last.LastParameter)
        return end, FreeCAD.Vector(tangent).normalize(), last.Length
    tangent = first.tangentAt(first.FirstParameter) * -1
    return start, FreeCAD.Vector(tangent).normalize(), first.Length


def _nextSection(previous):
    """Where the section that follows ``previous`` goes: for the path, the
    leading edge and the trailing edge, the ``(start, end)`` points (global) of
    its line. It starts at the tip of ``previous`` and continues the same way:
    same span and direction, same taper (tip chord / root chord, at most 1)."""
    tip_rib = previous.Ribs[-1]
    tip_point = tip_rib.Placement.Base
    path_end, path_dir, path_length = _tipEnd(previous.Path.Shape, tip_point)
    le_end, le_dir, _ = _tipEnd(previous.LeadingEdge.Shape, tip_point)
    te_end, _, _ = _tipEnd(previous.TrailingEdge.Shape, tip_point)

    # the leading edge advances as much along the path as the path itself
    advance = max(le_dir.dot(path_dir), 0.2)
    new_le_end = le_end + le_dir * (path_length / advance)
    root_chord = float(previous.Ribs[0].Chord)
    taper = 1.0
    if root_chord > 1e-6 and float(tip_rib.Chord) < root_chord:
        taper = max(float(tip_rib.Chord) / root_chord, 0.3)
    new_te_end = new_le_end + (te_end - le_end) * taper
    return {
        "path": (path_end, path_end + path_dir * path_length),
        "leading": (le_end, new_le_end),
        "trailing": (te_end, new_te_end),
    }


def _chainEnd(sketch, point):
    """``(geometry index, 1 or 2)`` of the sketch point nearest to ``point``
    (1 = start, 2 = end of that geometry), the end of the polyline to extend."""
    best = None
    for index, geo in enumerate(sketch.Geometry):
        # getPoint, not StartPoint/EndPoint: for some arcs (elliptic ones among
        # them) the Sketcher numbers the two ends the other way round
        for position in (1, 2):
            local = sketch.getPoint(index, position)
            gap = (sketch.Placement.multVec(local) - point).Length
            if best is None or gap < best[0]:
                best = (gap, index, position)
    if best is None:
        raise PanelError("the sketch %s is empty: there is no end to continue from" % sketch.Label)
    return best[1], best[2]


def _appendSegment(sketch, start, end):
    """Append the line ``start`` -> ``end`` to ``sketch`` and join it to the end
    of the polyline with a coincident constraint: the two segments share that
    point, moving it moves both."""
    last, position = _chainEnd(sketch, start)
    inverse = sketch.Placement.inverse()
    first, second = inverse.multVec(start), inverse.multVec(end)
    first.z = second.z = 0  # a sketch is flat: whatever leaves its plane is dropped
    new = sketch.addGeometry(Part.LineSegment(first, second), False)
    sketch.addConstraint(Sketcher.Constraint("Coincident", last, position, new, 1))
    sketch.recompute()


def appendSegmentPanel(wing, items=None):
    """Add a panel after the last one of ``wing`` by adding a segment to its
    three sketches (path, leading edge, trailing edge).

    The new segment of each sketch is joined to the previous one, so moving the
    junction point moves both sections. The new panel reads that segment and
    shares the tip rib of the previous panel as its root rib. Returns the panel.
    """
    previous = wing.WingPanels[-1]
    segment = len(orientedSegments(wing.PathSketch.Shape, wing.RootRib.Placement.Base))
    section = _nextSection(previous)
    _appendSegment(wing.PathSketch, *section["path"])
    _appendSegment(wing.LeadingEdgeSketch, *section["leading"])
    _appendSegment(wing.TrailingEdgeSketch, *section["trailing"])
    return buildSegmentPanel(wing, segment, items)


class PanelError(Exception):
    """A panel cannot be added to this wing (the reason is the message)."""


def addPanel(wing):
    """The work of the *Create/Add a wing panel* command, as ONE undo step: a panel at the tip of ``wing`` (the first one if it has none).
    Raises ``PanelError`` (nothing changed) when this cannot be done. Returns the new panel."""
    last = wing.WingPanels[-1] if wing.WingPanels else None
    if not _hasSketches(wing):
        raise PanelError(
            "%s was made before the single-sketch release (one sketch per panel). Convert it first: menu Air Plane Design > \"Convert a wing to single sketches\"." % wing.Label
        )
    if last is None and getattr(wing, "RootRib", None) is None:
        raise PanelError("%s has no root rib" % wing.Label)
    if last is not None and int(getattr(last, "Segment", -1)) < 0:
        raise PanelError(
            "the panels of %s do not read the wing sketches: convert the wing (menu \"Convert a wing to single sketches\")" % wing.Label
        )
    with undoStep(wing.Document, translate("UndoStep", "Add a wing panel")):
        return buildSegmentPanel(wing, 0) if last is None else appendSegmentPanel(wing)


class CommandWPanel:
    "the WingPanel command definition"

    def GetResources(self):
        iconpath = os.path.join(smWB_icons_path, "panel.png")
        return {
            "Pixmap": iconpath,
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignWingPanel", "Create/Add a wing panel, select a panl and clic"),
        }

    def IsActive(self):
        """Here you can define if the command must be active or not (greyed) if certain conditions
        are met or not. This function is optional."""
        return not FreeCAD.ActiveDocument is None

    def Activated(self):
        selection = FreeCADGui.Selection.getSelectionEx()
        wing = selection[0].Object if len(selection) == 1 else None
        if wing is None or not hasattr(wing, "WingPanels"):
            FreeCAD.Console.PrintError("Wing panel: select a Wing, then click\n")
            return
        try:
            addPanel(wing)
        except PanelError as exc:
            FreeCAD.Console.PrintError("Wing panel: %s\n" % exc)
            return
        FreeCAD.Gui.activeDocument().activeView().viewAxonometric()
        FreeCAD.Gui.SendMsgToActiveView("ViewFit")


if FreeCAD.GuiUp:
    # register the FreeCAD command
    from airplanedesign.live import register

    register("airPlaneDesignWingPanel", CommandWPanel())
