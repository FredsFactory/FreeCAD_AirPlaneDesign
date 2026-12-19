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

from .swpanelCommon import FreeCAD, Part, QtCore  # noqa: F401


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
        # _parent,_NberOfPanel,_panelInput,_rootChord,_tipChord,_panelLength,_tipTwist,_dihedral):
        """Add some custom properties to our box feature"""
        obj.Proxy = self
        # obj.addProperty("App::PropertyLink","Base","WingPanel",QtCore.QT_TRANSLATE_NOOP("App::Property","Tip Rib of the panel")).Base=_rootRib#
        obj.addProperty(
            "App::PropertyLink",
            "RootRib",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Root Rib of the panel"),
        ).RootRib = _rootRib  # .rootRib-_rootRib
        obj.addProperty(
            "App::PropertyLink",
            "TipRib",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Tip Rib of the panel"),
        ).TipRib = _tipRib  # .tipRib-_tipRib

        # leadingEdge : bord d'attaque
        obj.addProperty(
            "App::PropertyLink",
            "LeadingEdge",
            "WingPanel",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property", "Select the leading edge of the panal, line or Spline"
            ),
        )
        # trailing edge : bord de fuite
        obj.addProperty(
            "App::PropertyLink",
            "TrailingEdge",
            "WingPanel",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property", "Select the trailing edge of the panel, line or Spline"
            ),
        )

        obj.addProperty(
            "App::PropertyLength",
            "TipChord",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Tip Chord"),
        ).TipChord = _tipChord
        obj.addProperty(
            "App::PropertyLength",
            "RootChord",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Root Chord"),
        ).RootChord = _rootChord

        obj.addProperty(
            "App::PropertyLength",
            "PanelLength",
            "WingPanel",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Panel Length"),
        ).PanelLength = _panelLength
        obj.addProperty(
            "App::PropertyAngle",
            "TipTwist",
            "WingPanel",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Tip Twist"),
        ).TipTwist = _tipTwist
        obj.addProperty(
            "App::PropertyAngle",
            "Dihedral",
            "WingPanel",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Dihedral"),
        ).Dihedral = _dihedral
        # obj.addProperty("App::PropertyLinkList","Ribs","WingPanel",QtCore.QT_TRANSLATE_NOOP("App::Property","list of ribs")).Ribs=[]

        obj.addProperty(
            "App::PropertyBool",
            "Solid",
            "WingPanel",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Solid"),
        ).Solid = True  #
        obj.addProperty(
            "App::PropertyBool",
            "Surface",
            "WingPanel",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Surface"),
        ).Surface = False
        obj.addProperty(
            "App::PropertyBool",
            "Structure",
            "Design",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Surface"),
        ).Structure = False

        # ribs=[]
        # ribs.append(obj.RootRib)
        # ribs.append(obj.TipRib)
        # FreeCAD.ActiveDocument.recompute()

    def onChanged(self, obj, prop):
        """Do something when a property has changed"""
        FreeCAD.Console.PrintLog("Change property: " + str(prop) + "\n")

    def execute(self, obj):
        """Do something when doing a recomputation, this method is mandatory"""
        if not obj.Structure:
            if obj.RootRib:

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
                obj.RootRib.ViewObject.hide()
                obj.TipRib.ViewObject.hide()
                obj.Shape = Part.makeLoft(ribsWires, obj.Solid, False)
            else:
                print("Wing Panel : structure, not implemented yet")
        # FreeCAD.ActiveDocument.recompute()
        FreeCAD.Console.PrintLog("Recompute Python Wing feature\n")
