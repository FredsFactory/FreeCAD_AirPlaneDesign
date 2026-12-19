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
from .wpanelCommand import buildWingPanels

# Default wing skeleton (mm): span along Y, root chord 200, tip chord 100
ROOT_CHORD = 200.0
SEMI_SPAN = 500.0
LEADING_EDGE_SWEEP = 20.0
TIP_CHORD = 100.0
DEFAULT_ITEMS = 2  # ribs of the first panel: the root rib and the tip rib


def createWingSkeleton(doc, wing):
    """Create the objects the first wing panel is built from and link them to ``wing``.

    * a root rib (NACA 2412, chord ``ROOT_CHORD``) at the origin,
    * a path sketch: the line the ribs are distributed along (Y axis),
    * an envelope sketch: the leading edge and the trailing edge.

    They are what the "wing panel" command expects next to the wing (Wing, root
    rib, path, envelope). Edit the sketches to shape the wing: one segment per
    side and per panel (several connected segments give several panels).
    Returns ``(root_rib, path, envelope)``.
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

    path = doc.addObject("Sketcher::SketchObject", "WingPath")
    path.addGeometry(Part.LineSegment(V(0, 0, 0), V(0, SEMI_SPAN, 0)), False)

    envelope = doc.addObject("Sketcher::SketchObject", "WingEnvelope")
    envelope.addGeometry(  # leading edge
        Part.LineSegment(V(0, 0, 0), V(LEADING_EDGE_SWEEP, SEMI_SPAN, 0)), False
    )
    envelope.addGeometry(  # trailing edge
        Part.LineSegment(
            V(ROOT_CHORD, 0, 0),
            V(LEADING_EDGE_SWEEP + TIP_CHORD, SEMI_SPAN, 0),
        ),
        False,
    )

    wing.RootRib = root_rib
    wing.WingEdges = [path, envelope]
    doc.recompute()
    return root_rib, path, envelope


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
        root_rib, path, envelope = createWingSkeleton(FreeCAD.ActiveDocument, obj)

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

        # First panel, built from the skeleton: root rib + tip rib, with the
        # leading edge, trailing edge and path sketches it is made from.
        if CurvedShapes is not None:
            panels = buildWingPanels(obj, root_rib, path, envelope, items=DEFAULT_ITEMS)
            if panels and len(panels[0].Ribs) >= 2:
                panels[0].Ribs[-1].Label = "WingTipRib"  # root rib: WingRootRib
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
