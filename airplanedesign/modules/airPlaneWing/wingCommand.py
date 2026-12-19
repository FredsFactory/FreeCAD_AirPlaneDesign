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

from .wingCommon import FreeCAD, FreeCADGui, QtCore, os, smWB_icons_path  # noqa: F401
from .wingViewProvider import ViewProviderWing
from .wingObject import Wing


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

        # FreeCAD.ActiveDocument.recompute()
        FreeCAD.Gui.activeDocument().activeView().viewAxonometric()
        FreeCAD.Gui.SendMsgToActiveView("ViewFit")


if FreeCAD.GuiUp:
    # register the FreeCAD command
    FreeCADGui.addCommand("airPlaneDesignWing", CommandWing())
