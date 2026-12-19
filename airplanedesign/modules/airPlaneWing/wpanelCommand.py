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

from PySide import QtGui, QtCore
import math
import os
import Sketcher
import WorkingPlane
import CompoundTools.Explode

import CompoundTools

from .panelCommon import CurvedShapes, _require_curvedshapes, smWB_icons_path
from .panelGeometry import orientedSegments
from .wpanelObject import WingPanel
from .wpanelViewProvider import ViewProviderPanel
from .edgeFeature import LEADING, PATH, TRAILING, makeWingSketch


def _with(objects, obj):
    """``objects`` plus ``obj`` unless already there (a link list has no duplicates)."""
    objects = list(objects)
    return objects if obj in objects else objects + [obj]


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
    ViewProviderPanel(panel.ViewObject)
    if previous is not None:
        # chained: root rib = tip rib of the previous panel (RootRibShared
        # switches to a rib of its own); same rib plane normal, so that the
        # first rib is exactly the shared tip rib and not a copy of it
        panel.Proxy.addChainProperties(panel, previous)
        panel.Axis = previous.Axis
    wing.WingPanels = list(wing.WingPanels) + [panel]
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


def _lineSketch(name, start, end, like=None):
    """A sketch holding one line from ``start`` to ``end`` (global points),
    placed like the sketch ``like``."""
    sketch = FreeCAD.ActiveDocument.addObject("Sketcher::SketchObject", name)
    sketch.Label = name
    sketch.Placement = like.Placement
    inverse = like.Placement.inverse()
    local0, local1 = inverse.multVec(start), inverse.multVec(end)
    # a sketch is flat: whatever leaves its plane is dropped
    local0.z = local1.z = 0
    sketch.addGeometry(Part.LineSegment(local0, local1), False)
    sketch.recompute()
    return sketch


def appendWingPanel(wing, items=None):
    """Add a panel after the last one of ``wing`` and chain it to it.

    The new panel reuses the existing tip rib ("saumon") of the last panel as
    its own root rib ("emplanture"): no new rib is made there. Its path,
    leading edge and trailing edge sketches start where those of the last panel
    end and continue the same way (same direction and span, same taper). Edit
    them to shape the new section; the ribs follow. Returns the new panel.
    """
    doc = wing.Document
    previous = wing.WingPanels[-1]
    tip_rib = previous.Ribs[-1]
    tip_point = tip_rib.Placement.Base

    section = _nextSection(previous)

    index = len(wing.WingPanels)
    path = _lineSketch("path%d" % index, *section["path"], like=previous.Path)
    le = _lineSketch("leadInEdges%d" % index, *section["leading"], like=previous.LeadingEdge)
    te = _lineSketch("trailingEdge%d" % index, *section["trailing"], like=previous.TrailingEdge)

    panel = doc.addObject("Part::FeaturePython", "WingPanel" + str(index))
    WingPanel(
        panel,
        tip_rib,  # root rib of the new panel = tip rib of the last one
        path,
        previous.Envelope,
        le,
        te,
        200,
        100,
        100,
        0,
        0,
        items=int(previous.Items) if items is None else items,
    )
    ViewProviderPanel(panel.ViewObject)
    # chain: root rib = tip rib of the previous panel (shared; the property
    # RootRibShared switches to a rib of its own)
    panel.Proxy.addChainProperties(panel, previous)
    # same rib plane normal as the last panel, so that the first rib is
    # exactly the shared tip rib and not a copy of it
    panel.Axis = previous.Axis
    wing.WingPanels = list(wing.WingPanels) + [panel]
    doc.recompute()
    if panel.Ribs:
        panel.Ribs[-1].Label = "WingTipRib%03d" % index
    return panel


def buildWingPanels(base, _rootRib, _path, _envelope, items=None):
    """Build the wing panels of ``base`` from a root rib, a path and an envelope.

    ``_path`` is the line the ribs are distributed along; ``_envelope`` holds
    two sets of connected edges, the leading edge and the trailing edge (one
    segment per panel). For each panel, a path sketch, a leading-edge sketch
    and a trailing-edge sketch (editable copies of the segments) are made and a ``WingPanel`` is created from
    them. ``items`` is the number of ribs per panel (default: the panel's own
    default). Returns the list of the new panels.
    """
    b = list(base.WingPanels)
    created = []
    base.WingEdges = _with(base.WingEdges, _path)
    base.WingEdges = _with(base.WingEdges, _envelope)
    wingsketch = _envelope
    # Separate leadInEdge & trailingEdge
    edges = Part.sortEdges(
        wingsketch.Shape.Edges
    )  # Separate, #edges=Part.sortEdges(wingsketch.Shape.Edges) # deprecated ?
    paths = Part.__sortEdges__(_path.Shape.Edges)
    leadInEdges = edges[0]  # id the leading edge
    trailingEdges = edges[1]  # id the trailing edge
    FreeCAD.Console.PrintMessage("Edges number : " + str(len(edges)) + "\n")
    if len(edges) != 2:
        FreeCAD.Console.PrintMessage(
            "Edges must be 2 and not " + str(len(edges)) + "\n"
        )
        return []

    nbOfPanels = len(leadInEdges)
    FreeCAD.Console.PrintMessage(
        "-------------------- Wing Panel --------------------" + "\n"
    )
    FreeCAD.Console.PrintMessage("  Rib :" + str(_rootRib.Label) + "\n")
    FreeCAD.Console.PrintMessage("  Wing :" + str(base.Label) + "\n")
    FreeCAD.Console.PrintMessage("  Path :" + str(_path.Label) + "\n")
    FreeCAD.Console.PrintMessage(
        "  envelope :" + str(_envelope.Label) + "\n"
    )
    FreeCAD.Console.PrintMessage(
        "  envelope placement:" + str(_envelope.Placement) + "\n"
    )
    FreeCAD.Console.PrintMessage(
        "  Number of Panels :" + str(nbOfPanels) + "\n"
    )

    pmin = 0
    pmax = 0
    for i in range(0, nbOfPanels):  # for each panel
        pmin = 0  # pmax
        pmax = leadInEdges[i].Length
        param = leadInEdges[i].getParameterByLength(pmin)
        param2 = leadInEdges[i].getParameterByLength(pmax)
        direction = leadInEdges[i].tangentAt(param)
        posvec = leadInEdges[i].valueAt(param)
        posvec2 = leadInEdges[i].valueAt(param2)

        # normal = CurvedShapes.getNormal(obj.Base)
        # rotaxis = normal.cross(direction)
        # angle = math.degrees(normal.getAngle(direction))
        bbox = leadInEdges[i].BoundBox
        bbox2 = trailingEdges[i].BoundBox

        FreeCAD.Console.PrintMessage(
            "  Panel n° " + str(i) + " ------------------------\n"
        )
        FreeCAD.Console.PrintMessage(
            "  leadInEdges id        :" + str(leadInEdges[i]) + "\n"
        )
        FreeCAD.Console.PrintMessage(
            "  leadInEdges Length    :" + str(leadInEdges[i].Length) + "\n"
        )
        FreeCAD.Console.PrintMessage(
            "  trailingEdges id      :" + str(trailingEdges[i]) + "\n"
        )
        FreeCAD.Console.PrintMessage(
            "  trailingEdges Length  :"
            + str(trailingEdges[i].Length)
            + "\n"
        )
        FreeCAD.Console.PrintMessage(
            "  direction             :" + str(direction) + "\n"
        )
        FreeCAD.Console.PrintMessage(
            "     pmin               : " + str(pmin) + "\n"
        )
        FreeCAD.Console.PrintMessage(
            "     Param              : " + str(param) + "\n"
        )
        FreeCAD.Console.PrintMessage(
            "     Position           : " + str(posvec) + "\n"
        )
        FreeCAD.Console.PrintMessage(
            "     Position2          : " + str(posvec2) + "\n"
        )
        FreeCAD.Console.PrintMessage(
            "     BoundBox leadInEdges   : " + str(bbox) + "\n"
        )
        FreeCAD.Console.PrintMessage(
            "     BoundBox trailingEdges   : " + str(bbox2) + "\n"
        )

        # Curves of this panel: real sketches (copies of the path / envelope
        # segments). Edit them: the panel moves and resizes its ribs.
        myObj0 = makeWingSketch("path" + str(i), _path, PATH, i)
        myObj1 = makeWingSketch("leadInEdges" + str(i), _envelope, LEADING, i)
        myObj2 = makeWingSketch("trailingEdge" + str(i), _envelope, TRAILING, i)

        obj = FreeCAD.ActiveDocument.addObject(
            "Part::FeaturePython", "WingPanel" + str(i)
        )

        WingPanel(
            obj,
            _rootRib,
            myObj0,
            _envelope,
            myObj1,
            myObj2,
            200,
            100,
            100,
            0,
            0,
            items=5 if items is None else items,
        )
        # WingPanel(obj,_rootRib,_path,_envelope,myObj1,myObj2,200,100,100,0,0)
        # WingPanel(obj,_rootRib,_path,_envelope,leadInEdges[i],trailingEdges[i],200,100,100,0,0)

        # WingPanel(obj,_rootRib,_path,leadInEdges[i],trailingEdges[i],200,100,100,0,0)
        ViewProviderPanel(obj.ViewObject)
        b.append(obj)
        created.append(obj)
        FreeCAD.ActiveDocument.recompute()
    base.WingPanels = b
    return created


class CommandWPanel:
    "the WingPanel command definition"

    def GetResources(self):
        iconpath = os.path.join(smWB_icons_path, "panel.png")
        return {
            "Pixmap": iconpath,
            "MenuText": QtCore.QT_TRANSLATE_NOOP(
                "Create_a_wing_Panel", "Create/Add a wing panel, select a panl and clic"
            ),
        }

    def IsActive(self):
        """Here you can define if the command must be active or not (greyed) if certain conditions
        are met or not. This function is optional."""
        return not FreeCAD.ActiveDocument is None

    def Activated(self):
        selection = FreeCADGui.Selection.getSelectionEx()
        names = [sel.ObjectName for sel in selection]
        if len(selection) == 1 and hasattr(selection[0].Object, "WingPanels"):
            wing = selection[0].Object
            last = wing.WingPanels[-1] if wing.WingPanels else None
            if last is not None and len(getattr(last, "Ribs", None) or []) >= 2:
                # the wing already has a panel: chain a new one to its tip rib
                if _require_curvedshapes():
                    if _hasSketches(wing) and int(getattr(last, "Segment", -1)) >= 0:
                        appendSegmentPanel(wing)  # one more segment in the 3 sketches
                    else:
                        appendWingPanel(wing)  # wing made before: per-panel sketches
                return
            root = getattr(wing, "RootRib", None)
            edges = list(wing.WingEdges)
            if _hasSketches(wing) and root is not None and CurvedShapes is not None:
                buildSegmentPanel(wing, 0)  # no panel yet: start from the root rib
                return
            if root is not None and len(edges) >= 2 and CurvedShapes is not None:
                # the wing skeleton made when the wing was created: root rib,
                # path sketch, envelope sketch
                names = [wing.Name, root.Name, edges[0].Name, edges[1].Name]
            else:
                # no skeleton: add a default panel (root rib + tip rib +
                # lofted panel), no hull curves needed
                from .swpanelCommand import CommandWPanel as DefaultPanelCommand

                DefaultPanelCommand().Activated()
                return
        if len(names) != 4:
            FreeCAD.Console.PrintError(
                "Wing panel: select a Wing (its root rib, path and envelope are "
                "used), or select 4 objects in this order: Wing, root rib, "
                "path, envelope.\n"
            )
            return
        if not _require_curvedshapes():
            return
        doc = FreeCAD.ActiveDocument
        base, root_rib, path, envelope = (doc.getObject(n) for n in names)
        buildWingPanels(base, root_rib, path, envelope)
        FreeCAD.Gui.activeDocument().activeView().viewAxonometric()
        FreeCAD.Gui.SendMsgToActiveView("ViewFit")


if FreeCAD.GuiUp:
    # register the FreeCAD command
    from airplanedesign.live import register

    register("airPlaneDesignWingPanel", CommandWPanel())
