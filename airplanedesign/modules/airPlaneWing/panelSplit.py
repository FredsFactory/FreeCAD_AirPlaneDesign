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

__title__ = "FreeCAD Airplane Design - split a wing panel"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .wingCommon import FreeCAD, FreeCADGui, Part, QtCore, os, smWB_icons_path  # noqa: F401
from .edgeFeature import _geometry_matching
from .panelGeometry import orientedSegments
from .wpanelObject import WingPanel
from .wpanelViewProvider import ViewProviderPanel

try:
    import Sketcher
except ImportError:  # pragma: no cover (outside FreeCAD)
    Sketcher = None


class SplitError(Exception):
    """The panel cannot be split; the message says why."""


def _splitSegment(sketch, index, fraction, root):
    """Cut segment ``index`` of the polyline held by ``sketch`` at ``fraction`` of
    its length. The two halves stay joined by a coincident constraint (the
    Sketcher split would add a tangent one, which would keep the wing edge
    straight there)."""
    edges = orientedSegments(sketch.Shape, root)
    if index >= len(edges):
        raise SplitError("%s has no segment %d" % (sketch.Label, index))
    edge = edges[index]
    geo_index = _geometry_matching(sketch, edge)
    if type(sketch.Geometry[geo_index]).__name__ != "LineSegment":
        raise SplitError("%s: segment %d is not a straight line" % (sketch.Label, index))
    start = edge.valueAt(edge.FirstParameter)
    end = edge.valueAt(edge.LastParameter)
    local = sketch.Placement.inverse().multVec(start + (end - start) * fraction)
    local.z = 0
    known = len(sketch.Constraints)
    sketch.split(geo_index, local)
    for position in range(len(sketch.Constraints) - 1, known - 1, -1):
        c = sketch.Constraints[position]
        if c.Type == "Tangent":
            ends = (c.First, c.FirstPos, c.Second, c.SecondPos)
            sketch.delConstraint(position)
            sketch.addConstraint(Sketcher.Constraint("Coincident", *ends))
    sketch.recompute()


def splitPanel(panel, fraction=0.5):
    """Insert a junction in ``panel``: it is cut in two panels at ``fraction`` of
    its span.

    The wing sketches get one more segment each (the segment of the panel is
    split, the halves stay joined) and a new panel takes the root half; the
    existing panel keeps the tip half and its tip rib. A new rib appears at the
    cut, shared by the two panels. The shape of the wing does not change; the
    junction can then be moved in the sketches. Returns the new panel.
    """
    if int(getattr(panel, "Segment", -1)) < 0:
        raise SplitError("%s does not read the wing sketches (convert the wing first)" % panel.Label)
    wing = WingPanel._wingOf(panel)
    if wing is None:
        raise SplitError("%s does not belong to a wing" % panel.Label)
    if not 0.05 <= fraction <= 0.95:
        raise SplitError("the cut must be between 5 % and 95 % of the panel")
    doc = wing.Document
    panels = list(wing.WingPanels)
    position = panels.index(panel)
    segment = int(panel.Segment)
    previous = panels[position - 1] if position > 0 else None
    root_point = wing.RootRib.Placement.Base
    own_root = None
    if previous is not None and not getattr(panel, "RootRibShared", True):
        own_root = panel.OwnRootRib

    # the junction rib counts as one of the intermediate ribs: the root half
    # (new panel) gets the larger share, the tip half (this panel) the rest
    inner = max(0, int(panel.IntermediateRibs) - 1)
    new_inner, tip_inner = (inner + 1) // 2, inner // 2

    for p in panels:
        p.Proxy._suspended = True  # no rebuild while the wing is restructured
    new = None
    try:
        panel.Items = tip_inner + 2  # suspended: both properties are set by hand
        panel.IntermediateRibs = tip_inner
        for sketch in (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch):
            _splitSegment(sketch, segment, fraction, root_point)
        for p in panels:
            if int(p.Segment) >= segment:
                p.Segment = int(p.Segment) + 1  # renumber: the cut adds a segment

        if previous is None:
            root = wing.RootRib
        elif own_root is not None:
            root = own_root
        else:
            root = previous.Ribs[-1]
        new = doc.addObject("Part::FeaturePython", "WingPanel%d" % segment)
        WingPanel(
            new, root, wing.PathSketch, None, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch,
            200, 100, 100, 0, 0, items=new_inner + 2, segment=segment,
        )  # builds its ribs: the root one is `root`, the tip one is the new junction rib
        ViewProviderPanel(new.ViewObject)
        new.Proxy._suspended = True
        new.Axis = panel.Axis
        if previous is not None:
            new.Proxy.addChainProperties(new, previous)
            if own_root is not None:
                new.RootRibShared = False
                new.OwnRootRib = own_root
        new.Proxy._suspended = False
        # build its ribs now, from the cut sketches: the root one is `root`, the
        # tip one is the new junction rib (the constructor does not always get
        # to it while the wing is being restructured)
        new.Proxy.deleteAllRib(new)
        new.Proxy.execute(new, False)
        doc.recompute()

        junction = new.Ribs[-1]
        if "PreviousPanel" not in panel.PropertiesList:
            panel.Proxy.addChainProperties(panel, new)
        panel.PreviousPanel = new
        panel.OwnRootRib = None
        panel.RootRibShared = True
        panel.Base = junction  # the tip half starts at the new rib
        wing.WingPanels = panels[:position] + [new] + panels[position:]
    finally:
        for p in panels:
            p.Proxy._suspended = False
    # the cut panel is rebuilt from its new root; the other ones only follow.
    # Its tip rib does not move: keep that very rib (it is offered back for reuse)
    old_tip = panel.Ribs[-1] if panel.Ribs else None
    if old_tip is not None:
        panel.Ribs = [r for r in panel.Ribs if r is not old_tip]
    panel.Proxy.deleteAllRib(panel)
    if old_tip is not None:
        panel.Proxy._keptRibs = list(getattr(panel.Proxy, "_keptRibs", [])) + [old_tip]
    panel.Proxy.execute(panel, False)
    doc.recompute()
    if new.Ribs:
        new.Ribs[-1].Label = "WingTipRib%03d" % segment
    return new


class CommandSplitPanel:
    "Menu command: cut the selected wing panel in two."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "panel.png"),
            "MenuText": QtCore.QT_TRANSLATE_NOOP("Split_a_panel", "Insert a panel (cut the selected panel in two)"),
            "ToolTip": "Cut the selected wing panel in the middle: one more panel, one "
            "more rib, the wing keeps its shape; move the junction in the wing sketches",
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        selection = FreeCADGui.Selection.getSelectionEx()
        panel = selection[0].Object if len(selection) == 1 else None
        if panel is None or not hasattr(panel, "Segment"):
            FreeCAD.Console.PrintError("Insert a panel: select one wing panel\n")
            return
        try:
            new = splitPanel(panel)
        except SplitError as exc:
            FreeCAD.Console.PrintError("Insert a panel: %s\n" % exc)
            return
        FreeCAD.Console.PrintMessage(
            "Insert a panel: %s cut in two, new panel %s\n" % (panel.Label, new.Label)
        )


if FreeCAD.GuiUp:
    from airplanedesign.live import register

    register("airPlaneDesignSplitPanel", CommandSplitPanel())
