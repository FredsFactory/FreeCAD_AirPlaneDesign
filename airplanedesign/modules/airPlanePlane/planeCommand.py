#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.4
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
__title__ = "FreeCAD Airplane Design - planeCommand"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from airplanedesign.i18n import QT_TRANSLATE_NOOP
from .planeCommon import FreeCAD, FreeCADGui, QtCore, os, smWB_icons_path  # noqa: F401
from .planeObject import Plane
from .planeViewProvider import ViewProviderPlane


class CommandPlane:
    "the WingPanel command definition"

    def GetResources(self):
        iconpath = os.path.join(smWB_icons_path, "plane.png")
        return {
            "Pixmap": iconpath,
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignPlane", "Create a Plane"),
        }

    def IsActive(self):
        return not FreeCAD.ActiveDocument is None

    def Activated(self):
        # a=FreeCAD.ActiveDocument.addObject("Part::FeaturePython","plane")
        a = FreeCAD.ActiveDocument.addObject("App::DocumentObjectGroupPython", "plane")
        a.Group = []
        Plane(a)
        ViewProviderPlane(a.ViewObject)
        FreeCAD.ActiveDocument.recompute()


if FreeCAD.GuiUp:
    # register the FreeCAD command
    from airplanedesign.live import register

    register("airPlaneDesignPlane", CommandPlane())
