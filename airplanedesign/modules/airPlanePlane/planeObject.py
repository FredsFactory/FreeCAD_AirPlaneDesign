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
__title__ = "FreeCAD Airplane Design - planeObject"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .planeCommon import FreeCAD, QtCore  # noqa: F401


class Plane:
    def __init__(self, obj):
        """Rib properties"""
        obj.Proxy = self
        obj.addProperty(
            "App::PropertyLength",
            "fuselageLength",
            "fuselage",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Fuselage Length"),
        )
        obj.addProperty(
            "App::PropertyLength",
            "fuselageHeight",
            "fuselage",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Fuselage Height"),
        )
        obj.addProperty(
            "App::PropertyLength",
            "fuselageWidth",
            "fuselage",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Fuselage Width"),
        )

        obj.addProperty(
            "App::PropertyFile",
            "_3viewsFile",
            "fuselage",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "3 Views file"),
        )

        obj.addProperty(
            "App::PropertyLinkList",
            "Wings",
            "Base",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "List of wings"),
        )

    def onChanged(self, fp, prop):
        """Do something when a property has changed"""
        FreeCAD.Console.PrintLog("Wing: Change property  " + str(prop) + "\n")

    def execute(self, fp):
        #   Do something when doing a recomputation, this method is mandatory
        FreeCAD.Console.PrintLog("Wing : execute process\n")
