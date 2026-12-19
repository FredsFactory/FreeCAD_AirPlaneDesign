#################################################
#
# Airfoil creation - Airplane Nacelle
#
# Copyright (c) C. Guth - 2021 - V0.4
#
# For FreeCAD Versions = or > 0.19 Revision xxxx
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
__title__ = "FreeCAD Airplane Design - nacelleObject"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .nacelleCommon import Part, QtCore, debugMsg, libAeroShapes  # noqa: F401


class Nacelle:
    def __init__(
        self, obj, _length, _diameter, _nType, _XMaxRel, _nbPoints, _useSpline=True
    ):
        """Nacelle properties"""
        obj.Proxy = self
        obj.addProperty(
            "App::PropertyLength",
            "nacelleLength",
            "nacelle",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Length"),
        ).nacelleLength = _length
        obj.addProperty(
            "App::PropertyLength",
            "nacelleDiameter",
            "nacelle",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Diameter"),
        ).nacelleDiameter = _diameter
        obj.addProperty(
            "App::PropertyFloat",
            "nacelleXMaxRel",
            "nacelle",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Diameter"),
        ).nacelleXMaxRel = _XMaxRel
        obj.addProperty(
            "App::PropertyString",
            "nacelleType",
            "nacelle",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Type"),
        ).nacelleType = _nType
        obj.addProperty(
            "App::PropertyBool",
            "useSpline",
            "nacelle",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "use Spline"),
        ).useSpline = _useSpline
        obj.addProperty(
            "App::PropertyInteger",
            "nbPoints",
            "nacelle",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Number of Points"),
        ).nbPoints = _nbPoints

    def onChanged(self, fp, prop):
        """Do something when a property has changed"""
        debugMsg("Nacelle: change property  " + str(prop) + "\n")
        # self.execute(fp)

    def execute(self, fp):
        #   Do something when doing a recomputation, this method is mandatory
        debugMsg("Nacelle : execute process l= " + str(fp.nacelleLength) + "\n")

        # get coords
        if fp.nacelleType == "Lyon":
            coords = libAeroShapes.getLyonCoords(
                fp.nacelleLength, fp.nacelleDiameter, fp.nbPoints
            )
        else:
            if fp.nacelleType == "EllipseCos":
                coords = libAeroShapes.getHoernerCoords(
                    fp.nacelleLength, fp.nacelleDiameter, fp.nacelleXMaxRel, fp.nbPoints
                )
            else:
                if fp.nacelleType == "Duhamel":
                    coords = libAeroShapes.getDuhamelCoords(
                        fp.nacelleLength, fp.nacelleDiameter, fp.nbPoints
                    )
                else:  #  fp.nacelleType = "NACA"
                    coords = libAeroShapes.getNACACoords(
                        fp.nacelleLength, fp.nacelleDiameter, fp.nbPoints
                    )

        if fp.useSpline:
            spline = Part.BSplineCurve()
            spline.interpolate(coords)
            wire = Part.Wire([spline.toShape(), Part.makeLine(coords[0], coords[-1])])
        else:
            wire = Part.Wire([coords.toShape(), Part.makeLine(coords[0], coords[-1])])

        face = Part.Face(wire)
        fp.Shape = face


# fp.Placement=FreeCAD.Placement(FreeCAD.Vector(0,0,0),FreeCAD.Rotation(FreeCAD.Vector(fp.Placement.Rotation.Axis.x,fp.Placement.Rotation.Axis.y,fp.Placement.Rotation.Axis.z),fp.Placement.Rotation.Angle))
