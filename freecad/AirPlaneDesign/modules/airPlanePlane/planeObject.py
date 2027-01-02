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

from freecad.AirPlaneDesign.propertyutil import ensure_properties

from .planeCommon import FreeCAD, QtCore  # noqa: F401


# (type, name, group, doc): declared once, added by __init__ and again by onDocumentRestored
#
# Roadmap 8.0.5 (docs/DECISION_8.0.5_PLANE_DATA.md): the type of a Plane stays a group of objects, and these properties stay
# as they are. The fuselage dimensions are REFERENCE values that nothing reads yet (0 in every example); the fuselage of 0.8.7
# will start from them. ``_3viewsFile`` is kept for the three-view underlays of 0.8.3.
PROPERTIES = [
    ("App::PropertyLength", "fuselageLength", "fuselage", QtCore.QT_TRANSLATE_NOOP("App::Property", "Fuselage Length")),
    ("App::PropertyLength", "fuselageHeight", "fuselage", QtCore.QT_TRANSLATE_NOOP("App::Property", "Fuselage Height")),
    ("App::PropertyLength", "fuselageWidth", "fuselage", QtCore.QT_TRANSLATE_NOOP("App::Property", "Fuselage Width")),
    ("App::PropertyFile", "_3viewsFile", "fuselage", QtCore.QT_TRANSLATE_NOOP("App::Property", "3 Views file")),
    ("App::PropertyLinkList", "Wings", "Base", QtCore.QT_TRANSLATE_NOOP("App::Property", "List of wings")),
    ("App::PropertyString", "Description", "Base", QtCore.QT_TRANSLATE_NOOP("App::Property", "Description of the aircraft")),
    ("App::PropertyString", "AircraftSpec", "Base", QtCore.QT_TRANSLATE_NOOP("App::Property", "What the aircraft wizard was given (JSON)")),
]


class Plane:
    def __init__(self, obj):
        """Plane properties"""
        obj.Proxy = self
        ensure_properties(obj, PROPERTIES)

    def onDocumentRestored(self, fp):
        """A document saved by an older release gets the properties added since."""
        ensure_properties(fp, PROPERTIES)

    def onChanged(self, fp, prop):
        """Do something when a property has changed"""
        FreeCAD.Console.PrintLog("Wing: Change property  " + str(prop) + "\n")

    def execute(self, fp):
        #   Do something when doing a recomputation, this method is mandatory
        FreeCAD.Console.PrintLog("Wing : execute process\n")
