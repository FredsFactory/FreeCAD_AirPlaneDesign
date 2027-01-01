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
__title__ = "FreeCAD Airplane Design - wpgroupObject"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from freecad.AirPlaneDesign.propertyutil import ensure_properties

from .wpgroupCommon import FreeCAD, ViewProviderWingRib, WingRib  # noqa: F401


# (type, name, group, doc): declared once, added by __init__ and again by onDocumentRestored.
# PanelLength and PanelProfil are only added for a wing of several panels (see __init__).
PROPERTIES = [
    ("App::PropertyInteger", "NberOfPanel", "WingPanel", "Number of Panel"),
    ("App::PropertyLinkList", "Rib", "Ribs", "Ribs"),
]


class WPanel:
    def __init__(self, obj, _NberOfPanel, _panelInput):
        """Add some custom properties to our box feature"""
        obj.Proxy = self
        ensure_properties(obj, PROPERTIES)
        obj.NberOfPanel = _NberOfPanel
        # obj.addProperty("App::PropertyLinkList", "RibTip", "Ribs", "Tip Ribs")

        _ribs = []
        _panel = []
        _position = 0
        _panel_length = []
        profil = []
        # for i in range(0,obj.NberOfPanel) :
        for i in range(0, obj.NberOfPanel):
            _row = _panelInput[i]
            profil.append(_row[2])
            # _wingRibProfilDir+u"/e207.dat"
            _panel_length.append(float(_row[4]))
            # obj.addProperty("App::PropertyFloatList","PanelDelta","WingPanel","Delta").PanelDelta=[0.0,70.0]
            # obj.addProperty("App::PropertyLinkList", "RibRoot", "Ribs", "Root Ribs")
            # obj.addProperty("App::PropertyLinkList", "RibTip", "Ribs", "Tip Ribs")

            FreeCAD.Console.PrintMessage("Panel creation : " + str(i))
            # FreeCAD.Console.PrintMessage(i)
            FreeCAD.Console.PrintMessage("\n")

            # Add Rib Root
            FreeCAD.Console.PrintMessage("Add Rib Root")
            _ribs.append(
                FreeCAD.ActiveDocument.addObject(
                    "Part::FeaturePython", "RibRoot_" + str(i)
                )
            )
            # WingRib(_ribs[i*2],obj.PanelProfil,100,0,_position,0)
            # obj.RibRoot.append(
            WingRib(
                _ribs[i * 2],
                _row[2],
                False,
                0,
                float(_row[3]),
                float(_row[6]),
                _position,
                float(_row[8]),
                0,
                0,
                0,
            )
            ViewProviderWingRib(_ribs[i * 2].ViewObject)

            # Add Rib tip
            FreeCAD.Console.PrintMessage("Add Rib tip")
            FreeCAD.Console.PrintMessage(i + 1)
            # _position=_position+obj.PanelLength[i]
            _position = _position + float(_row[5])
            _ribs.append(
                FreeCAD.ActiveDocument.addObject(
                    "Part::FeaturePython", "RibTip_" + str(i)
                )
            )
            # WingRib(_ribs[i*2+1],obj.PanelProfil,100,0,_position,0)
            WingRib(
                _ribs[i * 2 + 1],
                _row[2],
                False,
                0,
                float(_row[4]),
                float(_row[7]),
                _position,
                float(_row[9]),
                0,
                0,
                0,
            )
            ViewProviderWingRib(_ribs[i * 2 + 1].ViewObject)
            # obj.RibTip.append(_ribs[i*2+1])

            FreeCAD.Console.PrintMessage("create the panel")
            if obj.NberOfPanel > 1:
                _panel.append(FreeCAD.ActiveDocument.addObject("Part::Loft", "panel"))
                _panel[i].Sections = [_ribs[i * 2], _ribs[i * 2 + 1]]
                _panel[i].Solid = True
                _panel[i].Ruled = False
            else:
                a = FreeCAD.ActiveDocument.addObject("Part::Loft", "Wing")
                _panel.append(a)
                _panel[i].Sections = [_ribs[i * 2], _ribs[i * 2 + 1]]
                _panel[i].Solid = True
                _panel[i].Ruled = False
                obj.Group = a
            FreeCAD.ActiveDocument.recompute()

        obj.Rib = _ribs
        if obj.NberOfPanel > 1:
            obj.addProperty(
                "App::PropertyFloatList",
                "PanelLength",
                "WingPanel",
                "Length of the Wing",
            ).PanelLength = _panel_length
            obj.addProperty(
                "App::PropertyStringList", "PanelProfil", "WingPanel", "Profil type"
            ).PanelProfil = profil
            a = FreeCAD.activeDocument().addObject("Part::MultiFuse", "Wing")
            a.Shapes = _panel
            obj.Group = a

    def onDocumentRestored(self, fp):
        """Documents of older releases keep this loader working: the missing properties are added."""
        ensure_properties(fp, PROPERTIES)

    def onChanged(self, fp, prop):
        """Do something when a property has changed"""
        FreeCAD.Console.PrintLog("Change property: " + str(prop) + "\n")

    def execute(self, fp):
        """Do something when doing a recomputation, this method is mandatory"""
        FreeCAD.Console.PrintLog("Recompute Python Wing feature\n")
