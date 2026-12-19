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
__title__ = "FreeCAD Airplane Design - wingCommand"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .wingCommon import (  # noqa: F401
    FreeCAD,
    FreeCADGui,
    PROFILE_DIR,
    Part,
    QtCore,
    os,
    smWB_icons_path,
)
from airplanedesign.modules.airPlaneRib.airPlaneRib import WingRib, ViewProviderWingRib
from .panelCommon import CurvedShapes
from .wingViewProvider import ViewProviderWing
from .wingObject import Wing
from .wpanelCommand import buildSegmentPanel

# Default wing skeleton (mm): span along Y, root chord 200, tip chord 100
ROOT_CHORD = 200.0
SEMI_SPAN = 500.0
LEADING_EDGE_SWEEP = 0.0  # no sweep by default: the path and the leading edge coincide
TIP_CHORD = 100.0
DEFAULT_INTERMEDIATE_RIBS = 0  # ribs between the root rib and the tip rib of a new wing
DEFAULT_ITEMS = DEFAULT_INTERMEDIATE_RIBS + 2  # all the ribs of the first panel


def createWingSkeleton(doc, wing):
    """Create the objects the wing is built from and link them to ``wing``.

    * a root rib (NACA 2412, chord ``ROOT_CHORD``) at the origin,
    * ``WingPath``: one sketch in the YZ plane, on the leading edge (which has no
      sweep by default, so the line and the leading edge coincide), the line the
      ribs are distributed along (span along Y, dihedral along Z),
    * ``WingLeadingEdge`` and ``WingTrailingEdge``: one sketch each.

    The three sketches hold the whole wing, one segment per panel (one segment
    now): the segments of two neighbouring panels share their end point, so
    moving a junction moves both sections. Edit them to shape the wing; the
    ribs follow. Returns ``(root_rib, path, leading_edge, trailing_edge)``.
    """
    V = FreeCAD.Vector

    root_rib = doc.addObject("Part::FeaturePython", "WingRootRib")
    WingRib(
        root_rib,
        os.path.join(PROFILE_DIR, "naca", "naca2412.dat"),
        False,
        0,
        ROOT_CHORD,
        0,
        0,
        0,
        0,
        0,
        0,
    )
    ViewProviderWingRib(root_rib.ViewObject)

    def sketch(name, start, end, placement=None):
        sk = doc.addObject("Sketcher::SketchObject", name)
        sk.Label = name
        if placement is not None:
            sk.Placement = placement
        inverse = sk.Placement.inverse()
        sk.addGeometry(
            Part.LineSegment(inverse.multVec(V(*start)), inverse.multVec(V(*end))), False
        )
        return sk

    # The path lies in the YZ plane (sketch x -> wing span Y, sketch y -> height Z):
    # span along the first, dihedral along the second. Sweep and chord are
    # drawn in the XY plane by the two edge sketches.
    # on the leading edge: from its root point along the span
    path = sketch(
        "WingPath",
        (0, 0, 0),
        (0, SEMI_SPAN, 0),
        FreeCAD.Placement(V(0, 0, 0), FreeCAD.Rotation(0.5, 0.5, 0.5, 0.5)),
    )
    leading = sketch(
        "WingLeadingEdge", (0, 0, 0), (LEADING_EDGE_SWEEP, SEMI_SPAN, 0)
    )
    trailing = sketch(
        "WingTrailingEdge",
        (ROOT_CHORD, 0, 0),
        (LEADING_EDGE_SWEEP + TIP_CHORD, SEMI_SPAN, 0),
    )

    wing.RootRib = root_rib
    wing.PathSketch = path
    wing.LeadingEdgeSketch = leading
    wing.TrailingEdgeSketch = trailing
    wing.WingEdges = [path, leading, trailing]
    doc.recompute()
    return root_rib, path, leading, trailing


class CommandWing:
    "the Wing command definition"

    def GetResources(self):
        iconpath = os.path.join(smWB_icons_path, "wing2.png")
        return {
            "Pixmap": iconpath,
            "MenuText": QtCore.QT_TRANSLATE_NOOP(
                "Create_a_wing", "Create/Add a wing to plane, select a plane and clic"
            ),
        }

    def IsActive(self):
        return not FreeCAD.ActiveDocument is None

    def Activated(self):
        print("-----------------Wing-----------------")
        selection = FreeCADGui.Selection.getSelectionEx()
        if selection:
            base = FreeCAD.ActiveDocument.getObject((selection[0].ObjectName))

        _wPanels = []

        obj = FreeCAD.ActiveDocument.addObject("Part::FeaturePython", "Wing")
        # obj=FreeCAD.ActiveDocument.addObject("App::DocumentObjectGroupPython","Wing")
        Wing(obj, _wPanels)
        ViewProviderWing(obj.ViewObject)
        root_rib, path, leading, trailing = createWingSkeleton(FreeCAD.ActiveDocument, obj)

        b = []
        if selection:  # selection==None :
            if not base.Wings:
                base.Wings = obj
            else:
                b = base.Wings
                b.append(obj)
                base.Wings = b

        if selection:  # selection ==None:
            if not base.Group:
                base.Group = obj
            else:
                b = base.Group
                b.append(obj)
                base.Group = b

        # First panel = segment 0 of the three sketches: root rib + tip rib.
        if CurvedShapes is not None:
            buildSegmentPanel(obj, 0, items=DEFAULT_ITEMS)  # tip rib: WingTipRib
        else:
            FreeCAD.Console.PrintWarning(
                "Wing: the 'CurvedShapes' addon is missing, the first panel was "
                "not created (use the wing wizard or install CurvedShapes).\n"
            )
        FreeCAD.ActiveDocument.recompute()  # leave every new object up to date
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(obj)
        FreeCAD.Gui.activeDocument().activeView().viewAxonometric()
        FreeCAD.Gui.SendMsgToActiveView("ViewFit")


if FreeCAD.GuiUp:
    # register the FreeCAD command
    from airplanedesign.live import register

    register("airPlaneDesignWing", CommandWing())
