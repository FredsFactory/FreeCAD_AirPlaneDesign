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

from .nacelleCommon import FreeCAD, Part, QtCore, debugMsg, libAeroShapes  # noqa: F401


class Nacelle:
    def __init__(
        self,
        obj,
        _length,
        _diameter,
        _nType,
        _XMaxRel,
        _nbPoints,
        _useSpline=True,
        _revolve=False,
        _angle=360.0,
    ):
        """Nacelle properties.

        ``_revolve``: the object is the revolved solid itself (new nacelles). False is
        the older layout: the object is only the half profile, revolved by a
        ``Part::Revolution`` (which FreeCAD 26.3 makes invalid when the profile touches
        the axis, see ``execute``)."""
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
        self._addRevolveProperties(obj, _revolve, _angle)

    @staticmethod
    def _addRevolveProperties(obj, revolve=False, angle=360.0):
        if "revolve" not in obj.PropertiesList:
            obj.addProperty(
                "App::PropertyBool",
                "revolve",
                "nacelle",
                QtCore.QT_TRANSLATE_NOOP(
                    "App::Property", "The object is the revolved solid, not only its profile"
                ),
            ).revolve = bool(revolve)
        if "nacelleAngle" not in obj.PropertiesList:
            obj.addProperty(
                "App::PropertyFloat",
                "nacelleAngle",
                "nacelle",
                QtCore.QT_TRANSLATE_NOOP("App::Property", "Angle of revolution (degrees)"),
            ).nacelleAngle = float(angle)

    def onDocumentRestored(self, fp):
        """Documents saved before the properties above existed keep their layout."""
        self._addRevolveProperties(fp, revolve=False)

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
            outline = spline.toShape()
        else:
            outline = Part.makePolygon(list(coords))
        wire = Part.Wire([outline, Part.makeLine(coords[0], coords[-1])])

        face = Part.Face(wire)
        if getattr(fp, "revolve", False):
            # Revolved here, not by a Part::Revolution: with FreeCAD 26.3 that feature
            # returns an invalid solid of volume 0 when the profile touches the axis
            # (Lyon, Hoerner and Duhamel do), whereas Face.revolve is valid.
            fp.Shape = face.revolve(
                FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(1, 0, 0), float(fp.nacelleAngle)
            )
        else:
            fp.Shape = face


# fp.Placement=FreeCAD.Placement(FreeCAD.Vector(0,0,0),FreeCAD.Rotation(FreeCAD.Vector(fp.Placement.Rotation.Axis.x,fp.Placement.Rotation.Axis.y,fp.Placement.Rotation.Axis.z),fp.Placement.Rotation.Angle))
