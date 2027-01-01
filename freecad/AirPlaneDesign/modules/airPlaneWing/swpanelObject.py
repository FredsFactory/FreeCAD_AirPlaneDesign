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
__title__ = "FreeCAD Airplane Design - swpanelObject"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from freecad.AirPlaneDesign.propertyutil import ensure_properties

from .swpanelCommon import FreeCAD, Part, QtCore  # noqa: F401


# (type, name, group, doc[, default]): declared once, added by __init__ and again by
# onDocumentRestored (the links stay empty, the others take their default).
PROPERTIES = [
    ("App::PropertyLink", "RootRib", "Rib", QtCore.QT_TRANSLATE_NOOP("App::Property", "Root Rib of the panel")),
    ("App::PropertyLink", "TipRib", "Rib", QtCore.QT_TRANSLATE_NOOP("App::Property", "Tip Rib of the panel")),
    ("App::PropertyLink", "LeadingEdge", "WingPanel", QtCore.QT_TRANSLATE_NOOP("App::Property", "Select the leading edge of the panal, line or Spline")),
    ("App::PropertyLink", "TrailingEdge", "WingPanel", QtCore.QT_TRANSLATE_NOOP("App::Property", "Select the trailing edge of the panel, line or Spline")),
    ("App::PropertyLength", "TipChord", "Rib", QtCore.QT_TRANSLATE_NOOP("App::Property", "Tip Chord"), 100),
    ("App::PropertyLength", "RootChord", "Rib", QtCore.QT_TRANSLATE_NOOP("App::Property", "Root Chord"), 200),
    ("App::PropertyLength", "PanelLength", "WingPanel", QtCore.QT_TRANSLATE_NOOP("App::Property", "Panel Length"), 100),
    ("App::PropertyAngle", "TipTwist", "WingPanel", QtCore.QT_TRANSLATE_NOOP("App::Property", "Tip Twist"), 0),
    ("App::PropertyAngle", "Dihedral", "WingPanel", QtCore.QT_TRANSLATE_NOOP("App::Property", "Dihedral"), 0),
    ("App::PropertyBool", "Solid", "WingPanel", QtCore.QT_TRANSLATE_NOOP("App::Property", "Solid"), True),
    ("App::PropertyBool", "Surface", "WingPanel", QtCore.QT_TRANSLATE_NOOP("App::Property", "Surface"), False),
    ("App::PropertyBool", "Structure", "Design", QtCore.QT_TRANSLATE_NOOP("App::Property", "Surface"), False),
]


class WingSPanel:
    def __init__(
        self,
        obj,
        _rootRib,
        _tipRib,
        _rootChord=200,
        _tipChord=100,
        _panelLength=100,
        _tipTwist=0,
        _dihedral=0,
    ):
        """Add some custom properties to our box feature"""
        obj.Proxy = self
        ensure_properties(obj, PROPERTIES)
        obj.RootRib = _rootRib
        obj.TipRib = _tipRib
        obj.TipChord = _tipChord
        obj.RootChord = _rootChord
        obj.PanelLength = _panelLength
        obj.TipTwist = _tipTwist
        obj.Dihedral = _dihedral

    def onDocumentRestored(self, obj):
        """A document saved by an older release gets the properties added since."""
        ensure_properties(obj, PROPERTIES)

    def onChanged(self, obj, prop):
        """Do something when a property has changed"""
        FreeCAD.Console.PrintLog("Change property: " + str(prop) + "\n")

    def execute(self, obj):
        """Do something when doing a recomputation, this method is mandatory"""
        if not obj.Structure:
            if obj.RootRib and obj.TipRib:

                # obj.RootRib.Placement.Rotation.Axis.x=1
                # obj.RootRib.Placement.Rotation.Axis.y=0
                # obj.RootRib.Placement.Rotation.Axis.z=0
                # obj.RootRib.Placement.Rotation.Angle=obj.Dihedral

                # obj.TipRib.Placement.Rotation.Axis.x=1
                # obj.TipRib.Placement.Rotation.Axis.y=0
                # obj.TipRib.Placement.Rotation.Axis.z=0
                # obj.TipRib.Placement.Rotation.Angle=obj.Dihedral

                # Assign only when it changes: writing the same value still
                # touches the rib and leaves it "touched after recompute".
                length = float(obj.PanelLength)
                if abs(obj.TipRib.Placement.Base.y - length) > 1e-9:
                    obj.TipRib.Placement.Base.y = length
                # obj.TipRib.Placement.Base.z= obj.PanelLength*math.tan(obj.Dihedral)

                ribsWires = []
                ribsWires.append(obj.RootRib.Shape.OuterWire)
                ribsWires.append(obj.TipRib.Shape.OuterWire)
                for rib in (obj.RootRib, obj.TipRib):
                    if rib.ViewObject is not None:  # no view without the interface
                        rib.ViewObject.hide()
                obj.Shape = Part.makeLoft(ribsWires, obj.Solid, False)
            else:
                print("Wing Panel : structure, not implemented yet")
        # FreeCAD.ActiveDocument.recompute()
        FreeCAD.Console.PrintLog("Recompute Python Wing feature\n")
