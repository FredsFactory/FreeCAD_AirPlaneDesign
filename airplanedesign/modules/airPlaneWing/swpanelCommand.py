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
__title__ = "FreeCAD Airplane Design - swpanelCommand"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .swpanelCommon import FreeCAD, FreeCADGui, PROFILE_DIR, QtCore, ViewProviderWingRib, WingRib, os, smWB_icons_path  # noqa: F401
from .swpanelViewProvider import ViewProviderPanel
from .swpanelObject import WingSPanel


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
        return not FreeCAD.ActiveDocument is None

    def Activated(self):
        print("---------------------------------------")
        print("-----------------Panel-----------------")
        print("---------------------------------------")

        selection = FreeCADGui.Selection.getSelectionEx()
        if selection:
            base = FreeCAD.ActiveDocument.getObject((selection[0].ObjectName))

        # ---------------------création des nervures temporaires
        _rootRib = FreeCAD.ActiveDocument.addObject("Part::FeaturePython", "RibRoot_")
        WingRib(
            _rootRib,
            os.path.join(PROFILE_DIR, "naca", "naca2412.dat"),
            False,
            0,
            200,
            0,
            0,
            0,
            0,
            0,
            0,
        )
        ViewProviderWingRib(_rootRib.ViewObject)

        _tipRib = FreeCAD.ActiveDocument.addObject("Part::FeaturePython", "RibTip_")
        WingRib(
            _tipRib,
            os.path.join(PROFILE_DIR, "naca", "naca2412.dat"),
            False,
            0,
            200,
            0,
            500,
            0,
            0,
            0,
            0,
        )
        ViewProviderWingRib(_tipRib.ViewObject)
        FreeCAD.ActiveDocument.recompute()
        # ----------
        # obj=FreeCAD.ActiveDocument.addObject("App::DocumentObjectGroupPython","WingPanel")

        obj = FreeCAD.ActiveDocument.addObject("Part::FeaturePython", "WingPanel")
        WingSPanel(obj, _rootRib, _tipRib, 200, 100, 100, 0, 0)
        ViewProviderPanel(obj.ViewObject)
        b = []
        if selection:  # selection==None :
            if not base.WingPanels:
                base.WingPanels = obj
            else:
                b = base.WingPanels
                b.append(obj)
                base.WingPanels = b

        # if selection :  #selection ==None:
        #   if not base.Group :
        #      base.Group=obj
        #   else :
        #      b=base.Group
        #      b.append(obj)
        #      base.Group=b

        FreeCAD.ActiveDocument.recompute()
        FreeCAD.Gui.activeDocument().activeView().viewAxonometric()
        FreeCAD.Gui.SendMsgToActiveView("ViewFit")


if FreeCAD.GuiUp:
    # register the FreeCAD command
    from airplanedesign.live import register

    register("airPlaneDesignSWingPanel", CommandWPanel())
