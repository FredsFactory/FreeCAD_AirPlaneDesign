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

__title__ = "FreeCAD Airplane Design - convert a wing to single sketches"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .wingCommon import FreeCAD, FreeCADGui, Part, QtCore, os, smWB_icons_path  # noqa: F401
from .edgeFeature import _geometry_matching
from .panelGeometry import orientedSegments

try:
    import Sketcher
except ImportError:  # pragma: no cover (outside FreeCAD)
    Sketcher = None

JOIN_TOLERANCE = 1e-3  # mm: the end of a panel must meet the start of the next


class ConversionError(Exception):
    """The wing cannot be converted; the message says why."""


def _line(sketch, edge, what):
    """The straight line geometry of ``sketch`` that is ``edge`` (global points)."""
    geo = sketch.Geometry[_geometry_matching(sketch, edge)]
    if type(geo).__name__ != "LineSegment":
        raise ConversionError(
            "%s: the %s of this panel is a %s, only straight segments can be converted"
            % (sketch.Label, what, type(geo).__name__)
        )
    return geo


def _single_edge(sketch, what, panel):
    edges = Part.__sortEdges__(sketch.Shape.Edges)
    if len(edges) != 1:
        raise ConversionError(
            "%s: the %s sketch %s has %d segments (one per panel expected)"
            % (panel.Label, what, sketch.Label, len(edges))
        )
    return edges[0]


def convertWingToSketches(wing):
    """Rebuild ``wing`` (one sketch per curve and per panel) with a single
    leading-edge, trailing-edge and path sketch, panel *i* reading segment *i*.

    Positions do not change: the ribs stay the same objects and the panels are
    only re-linked. The old per-panel sketches are kept (hidden): delete them
    once you are happy. Returns the names of the new sketches.
    """
    panels = list(wing.WingPanels)
    if not panels:
        raise ConversionError("%s has no panel" % wing.Label)
    if all(int(getattr(p, "Segment", -1)) >= 0 for p in panels):
        raise ConversionError("%s already holds its panels in single sketches" % wing.Label)
    for p in panels:
        if not (hasattr(p, "Ribs") and hasattr(p, "Hullcurves")):
            raise ConversionError(
                "%s is not a curved panel (wizard panels cannot be converted)" % p.Label
            )
        if int(getattr(p, "Segment", -1)) >= 0:
            raise ConversionError("%s already reads a segment: mixed wing" % p.Label)
    root = wing.RootRib.Placement.Base if getattr(wing, "RootRib", None) else None
    if root is None:
        root = panels[0].Base.Placement.Base

    # 1. the line of each panel, oriented root -> tip and checked to be contiguous
    lines = {"path": [], "leading": [], "trailing": []}
    sources = {"path": "Path", "leading": "LeadingEdge", "trailing": "TrailingEdge"}
    cursor = {}
    for index, panel in enumerate(panels):
        for key, prop in sources.items():
            sketch = getattr(panel, prop)
            edge = _single_edge(sketch, key, panel)
            geo = _line(sketch, edge, key)
            first = edge.valueAt(edge.FirstParameter)
            last = edge.valueAt(edge.LastParameter)
            near = cursor.get(key, root)
            start, end = (first, last) if (first - near).Length <= (last - near).Length else (last, first)
            if index > 0 and (start - near).Length > JOIN_TOLERANCE:
                raise ConversionError(
                    "%s does not start where %s ends (%.3f mm apart): the %s curves are not "
                    "contiguous" % (panel.Label, panels[index - 1].Label, (start - near).Length, key)
                )
            lines[key].append((start, end))
            cursor[key] = end

    # 2. the three sketches, segments joined by coincident constraints
    doc = wing.Document
    like = {"path": panels[0].Path, "leading": panels[0].LeadingEdge, "trailing": panels[0].TrailingEdge}
    # a sketch is flat: every segment must lie in the plane of the first one
    # (a dihedral drawn on another plane, for instance, cannot be merged)
    for key, points in lines.items():
        inverse = like[key].Placement.inverse()
        for index, (start, end) in enumerate(points):
            for point in (start, end):
                if abs(inverse.multVec(point).z) > JOIN_TOLERANCE:
                    raise ConversionError(
                        "the %s of %s is not in the plane of the %s of %s: one sketch cannot "
                        "hold both (different sketch planes, e.g. a dihedral drawn apart)"
                        % (key, panels[index].Label, key, panels[0].Label)
                    )
    names = {"path": "WingPath", "leading": "WingLeadingEdge", "trailing": "WingTrailingEdge"}
    new = {}
    for key in lines:
        sketch = doc.addObject("Sketcher::SketchObject", names[key])
        sketch.Label = names[key]
        sketch.Placement = like[key].Placement
        inverse = sketch.Placement.inverse()
        for start, end in lines[key]:
            a, b = inverse.multVec(start), inverse.multVec(end)
            sketch.addGeometry(Part.LineSegment(a, b), False)
        for i in range(len(lines[key]) - 1):
            sketch.addConstraint(Sketcher.Constraint("Coincident", i, 2, i + 1, 1))
        sketch.recompute()
        new[key] = sketch

    # 3. the wing and its panels read them (no rebuild while links change)
    if hasattr(wing, "Proxy") and hasattr(wing.Proxy, "_addSketchLinks"):
        wing.Proxy._addSketchLinks(wing)
    wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch = (
        new["path"], new["leading"], new["trailing"],
    )
    wing.WingEdges = list(wing.WingEdges) + [new["path"], new["leading"], new["trailing"]]
    old_sketches = []
    for index, panel in enumerate(panels):
        old_sketches += [panel.Path, panel.LeadingEdge, panel.TrailingEdge]
        proxy = panel.Proxy
        proxy._suspended = True
        try:
            panel.Path = new["path"]
            panel.LeadingEdge = new["leading"]
            panel.TrailingEdge = new["trailing"]
            panel.Hullcurves = [new["leading"], new["trailing"]]
            panel.Segment = index
            if index > 0 and "PreviousPanel" not in panel.PropertiesList:
                proxy.addChainProperties(panel, panels[index - 1])
            if index > 0:
                shared = panel.Base is panels[index - 1].Ribs[-1]
                panel.RootRibShared = shared
                panel.OwnRootRib = None if shared else panel.Base
        finally:
            proxy._suspended = False
    for sketch in old_sketches:
        if sketch is not None and sketch.ViewObject is not None:
            sketch.ViewObject.Visibility = False
    doc.recompute()
    return [names[k] for k in ("path", "leading", "trailing")], [s.Label for s in dict.fromkeys(old_sketches) if s is not None]


class CommandConvertWing:
    "Menu command: convert the selected wing to single sketches."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "wing2.png"),
            "MenuText": QtCore.QT_TRANSLATE_NOOP(
                "Convert_a_wing", "Convert wing to single sketches"
            ),
            "ToolTip": "Hold the leading edge, trailing edge and path of the selected "
            "wing in one sketch each (one segment per panel, joined)",
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        selection = FreeCADGui.Selection.getSelectionEx()
        wing = selection[0].Object if len(selection) == 1 else None
        if wing is None or not hasattr(wing, "WingPanels"):
            FreeCAD.Console.PrintError("Convert wing: select one Wing\n")
            return
        try:
            created, old = convertWingToSketches(wing)
        except ConversionError as exc:
            FreeCAD.Console.PrintError("Convert wing: %s\n" % exc)
            return
        FreeCAD.Console.PrintMessage(
            "Convert wing: %s now holds %s. The old sketches (%s) are hidden: "
            "delete them when you are done.\n" % (wing.Label, ", ".join(created), ", ".join(old))
        )


if FreeCAD.GuiUp:
    from airplanedesign.live import register

    register("airPlaneDesignConvertWing", CommandConvertWing())
