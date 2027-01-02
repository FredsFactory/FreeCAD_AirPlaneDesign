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
__title__ = "FreeCAD Airplane Design - wingObject"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .wingCommon import FreeCAD, Part, QtCore, Units  # noqa: F401


ROLES = ("wing", "stabiliser", "fin")  # what the surface is for; a document without a role holds a wing


class Wing:
    def __init__(self, obj, _wPanels):
        # _parent,_NberOfPanel,_panelInput,_rootChord,_tipChord,_panelLength,_tipTwist,_dihedral):
        """Add some custom properties to our box feature"""
        obj.Proxy = self
        obj.addProperty(
            "App::PropertyLinkList",
            "WingPanels",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "panel"),
        ).WingPanels = _wPanels
        obj.addProperty("App::PropertyLinkList", "StructureElements", "Wing", "Spars, wing key and combs of the wing")
        obj.addProperty(
            "App::PropertyLinkList",
            "WingEdges",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "WingEdges"),
        )  # .leadInEdges
        # obj.addProperty("App::PropertyLink","Path","Wing",QtCore.QT_TRANSLATE_NOOP("App::Property","Path"))
        # obj.addProperty("App::PropertyLinkList","envelope","Wing",QtCore.QT_TRANSLATE_NOOP("App::Property","panel"))#.leadInEdges
        # obj.addProperty("App::PropertyLink","trailingEdge","Wing",QtCore.QT_TRANSLATE_NOOP("App::Property","panel"))#.trailingEdge=

        obj.addProperty(
            "App::PropertyLength",
            "WingLength",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Panel Length"),  # not computed: see wingQuantities.py
        )
        obj.addProperty(
            "App::PropertyLength",
            "WingRootChoord",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Wing Tip Choord"),
        )
        obj.addProperty(
            "App::PropertyLength",
            "WingTipChoord",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Wing Tip Choord"),
        )
        obj.addProperty(
            "App::PropertyBool",
            "Solid",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Solid"),
        ).Solid = True  #
        obj.addProperty(
            "App::PropertyBool",
            "Surface",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Surface"),
        ).Surface = False
        obj.addProperty(
            "App::PropertyBool",
            "Structure",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Surface"),
        ).Structure = False
        self._addRootRib(obj)
        self._addSketchLinks(obj)
        self._addRole(obj)
        self._addSymmetry(obj)

    @staticmethod
    def _addSymmetry(obj, symmetric=True, show_mirror=False):
        """``Symmetric``: the surface is the half that is modelled and its mirror image about the root plane (the span of
        the formulas is then the TOTAL span, twice the modelled one); a fin is not. ``ShowMirror``: compute that mirror
        image as the shape of the ``Wing`` (off by default: nothing changes in an existing document). Roadmap 8.0.2."""
        obj.addProperty(
            "App::PropertyBool",
            "Symmetric",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "The surface is the modelled half and its mirror image about the root plane: the span and the area of the quantities are the total ones"),
        ).Symmetric = symmetric
        obj.addProperty(
            "App::PropertyBool",
            "ShowMirror",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Show the mirror image of the half-surface (computed, not stored) as the shape of the wing"),
        ).ShowMirror = show_mirror

    @staticmethod
    def _addRole(obj, role="wing"):
        """``Role``: *wing*, *stabiliser* (horizontal tail) or *fin* (vertical tail). Roadmap 8.0.1a: it only NAMES the
        surface for now, nothing in the geometry reads it (the frame of a fin comes with 8.0.1b)."""
        obj.addProperty(
            "App::PropertyEnumeration",
            "Role",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "What the surface is: wing, stabiliser (horizontal tail) or fin (vertical tail)"),
        )
        obj.Role = list(ROLES)
        obj.Role = role

    def onDocumentRestored(self, obj):
        """Add properties introduced after the first release to old documents."""
        if "Role" not in obj.PropertiesList:
            self._addRole(obj)  # migration: a wing saved before 8.0.1a is a wing
        if "Symmetric" not in obj.PropertiesList:
            self._addSymmetry(obj)  # migration: a half-wing, mirror not shown: nothing changes
        from .wingMirror import wanted

        self._mirrored = wanted(obj)  # a mirror saved with the document is ours: it can be cleared when switched off
        if "RootRib" not in obj.PropertiesList:
            self._addRootRib(obj)
        self._addSketchLinks(obj)
        if "StructureElements" not in obj.PropertiesList:
            obj.addProperty("App::PropertyLinkList", "StructureElements", "Wing", "Spars, wing key and combs of the wing")

    @staticmethod
    def _addSketchLinks(obj):
        """Links to the leading edge, trailing edge and path sketches that hold
        all the panels of the wing (one segment per panel)."""
        for name, doc in (
            ("LeadingEdgeSketch", "Sketch of the leading edge, one segment per panel"),
            ("TrailingEdgeSketch", "Sketch of the trailing edge, one segment per panel"),
            ("PathSketch", "Sketch of the path the ribs follow, one segment per panel"),
        ):
            if name not in obj.PropertiesList:
                obj.addProperty(
                    "App::PropertyLink",
                    name,
                    "Wing",
                    QtCore.QT_TRANSLATE_NOOP("App::Property", doc),
                )

    @staticmethod
    def _addRootRib(obj):
        obj.addProperty(
            "App::PropertyLink",
            "RootRib",
            "Wing",
            QtCore.QT_TRANSLATE_NOOP(
                "App::Property", "Root rib the wing panels start from"
            ),
        )

    def wingshape(self, obj):
        FreeCAD.Console.PrintMessage("Wing Panel: " + str(0) + "\n")

        surfaces = []
        wpanelShape = []
        a = []
        for wpanel in obj.WingPanels:
            FreeCAD.Console.PrintMessage("Wing Panel: " + str(wpanel.Label) + "\n")
            for rib in wpanel.Ribs:
                a.append(rib.Shape)
            loft = Part.makeLoft(a)
            wpanelShape.append(loft)
            a = []
            a.append(rib.Shape)
            surfaces += loft.Faces
        obj.Shape = surfaces[0]

    def onChanged(self, obj, prop):
        """Do something when a property has changed"""
        FreeCAD.Console.PrintLog("Change property: " + str(prop) + "\n")

    def execute(self, obj):
        """Do something when doing a recomputation, this method is mandatory"""
        FreeCAD.Console.PrintLog("Recompute Python Wing feature\n")
        from .wingMirror import updateMirror

        # the shape of the wing is the mirror image of the panels when asked for; a shape stored by an older release is left alone
        self._mirrored = updateMirror(obj, getattr(self, "_mirrored", False))
        # panelShape=[]
        if len(obj.WingPanels) > 1:
            print("wingpanel execute")
            # self.wingshape(obj)
            # for panel in obj.WingPanels :
            #   panelShape.append(panel.Shape)
            # if obj.WingPanels:
            #  obj.Shape=Part.makeCompound(panelShape)
        else:
            # obj.Shape=obj.WingPanels[0].Shape
            print("wing execute multi-panels")

