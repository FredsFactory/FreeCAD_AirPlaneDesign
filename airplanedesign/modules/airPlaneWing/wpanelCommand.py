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
__title__ = "FreeCAD Airplane Design - wing panel command"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

# Import des modules FreeCAD avec autocomplétion
try:
    # Import direct si dans FreeCAD
    import FreeCADGui, FreeCAD
    from FreeCAD import Vector
    import Part, Draft

    # Import du module d'autocomplétion pour une meilleure expérience de développement
    from freecad_imports import App, Gui, Console
except ImportError:
    # Import des stubs si hors FreeCAD (pour l'autocomplétion VS Code)
    from freecad_imports import App, Gui, Vector, Part, Draft, Console

    FreeCAD = App  # Alias pour compatibilité
    FreeCADGui = Gui  # Alias pour compatibilité

from PySide import QtGui, QtCore
import math
import os
import WorkingPlane
import CompoundTools.Explode

import CompoundTools

from .panelCommon import CurvedShapes, _require_curvedshapes, smWB_icons_path
from .wpanelObject import WingPanel
from .wpanelViewProvider import ViewProviderPanel


def _with(objects, obj):
    """``objects`` plus ``obj`` unless already there (a link list has no duplicates)."""
    objects = list(objects)
    return objects if obj in objects else objects + [obj]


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
        """Here you can define if the command must be active or not (greyed) if certain conditions
        are met or not. This function is optional."""
        return not FreeCAD.ActiveDocument is None

    def Activated(self):
        selection = FreeCADGui.Selection.getSelectionEx()
        names = [sel.ObjectName for sel in selection]
        if len(selection) == 1 and hasattr(selection[0].Object, "WingPanels"):
            wing = selection[0].Object
            root = getattr(wing, "RootRib", None)
            edges = list(wing.WingEdges)
            if root is not None and len(edges) >= 2 and CurvedShapes is not None:
                # the wing skeleton made when the wing was created: root rib,
                # path sketch, envelope sketch
                names = [wing.Name, root.Name, edges[0].Name, edges[1].Name]
            else:
                # no skeleton: add a default panel (root rib + tip rib +
                # lofted panel), no hull curves needed
                from .swpanelCommand import CommandWPanel as DefaultPanelCommand

                DefaultPanelCommand().Activated()
                return
        if len(names) != 4:
            FreeCAD.Console.PrintError(
                "Wing panel: select a Wing (its root rib, path and envelope are "
                "used), or select 4 objects in this order: Wing, root rib, "
                "path, envelope.\n"
            )
            return
        if not _require_curvedshapes():
            return
        b = []
        if names:
            if len(names) == 4:
                base = FreeCAD.ActiveDocument.getObject((names[0]))
                b = base.WingPanels
                _rootRib = FreeCAD.ActiveDocument.getObject((names[1]))
                _path = FreeCAD.ActiveDocument.getObject((names[2]))
                base.WingEdges = _with(base.WingEdges, _path)
                _envelope = FreeCAD.ActiveDocument.getObject((names[3]))
                base.WingEdges = _with(base.WingEdges, _envelope)
                _leadingedge = FreeCAD.ActiveDocument.getObject(
                    (names[3])
                )  # A netoyer en doublon
                wingsketch = FreeCAD.ActiveDocument.getObject((names[3]))
                # Separate leadInEdge & trailingEdge
                edges = Part.sortEdges(
                    wingsketch.Shape.Edges
                )  # Separate, #edges=Part.sortEdges(wingsketch.Shape.Edges) # deprecated ?
                paths = Part.__sortEdges__(_path.Shape.Edges)
                leadInEdges = edges[0]  # id the leading edge
                trailingEdges = edges[1]  # id the trailing edge
                FreeCAD.Console.PrintMessage("Edges number : " + str(len(edges)) + "\n")
                if len(edges) != 2:
                    FreeCAD.Console.PrintMessage(
                        "Edges must be 2 and not " + str(len(edges)) + "\n"
                    )
                    return

                nbOfPanels = len(leadInEdges)
                FreeCAD.Console.PrintMessage(
                    "-------------------- Wing Panel --------------------" + "\n"
                )
                FreeCAD.Console.PrintMessage("  Rib :" + str(_rootRib.Label) + "\n")
                FreeCAD.Console.PrintMessage("  Wing :" + str(base.Label) + "\n")
                FreeCAD.Console.PrintMessage("  Path :" + str(_path.Label) + "\n")
                FreeCAD.Console.PrintMessage(
                    "  envelope :" + str(_envelope.Label) + "\n"
                )
                FreeCAD.Console.PrintMessage(
                    "  envelope placement:" + str(_envelope.Placement) + "\n"
                )
                FreeCAD.Console.PrintMessage(
                    "  Number of Panels :" + str(nbOfPanels) + "\n"
                )

                pmin = 0
                pmax = 0
                for i in range(0, nbOfPanels):  # for each panel
                    pmin = 0  # pmax
                    pmax = leadInEdges[i].Length
                    param = leadInEdges[i].getParameterByLength(pmin)
                    param2 = leadInEdges[i].getParameterByLength(pmax)
                    direction = leadInEdges[i].tangentAt(param)
                    posvec = leadInEdges[i].valueAt(param)
                    posvec2 = leadInEdges[i].valueAt(param2)

                    # normal = CurvedShapes.getNormal(obj.Base)
                    # rotaxis = normal.cross(direction)
                    # angle = math.degrees(normal.getAngle(direction))
                    bbox = leadInEdges[i].BoundBox
                    bbox2 = trailingEdges[i].BoundBox

                    FreeCAD.Console.PrintMessage(
                        "  Panel n° " + str(i) + " ------------------------\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "  leadInEdges id        :" + str(leadInEdges[i]) + "\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "  leadInEdges Length    :" + str(leadInEdges[i].Length) + "\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "  trailingEdges id      :" + str(trailingEdges[i]) + "\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "  trailingEdges Length  :"
                        + str(trailingEdges[i].Length)
                        + "\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "  direction             :" + str(direction) + "\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "     pmin               : " + str(pmin) + "\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "     Param              : " + str(param) + "\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "     Position           : " + str(posvec) + "\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "     Position2          : " + str(posvec2) + "\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "     BoundBox leadInEdges   : " + str(bbox) + "\n"
                    )
                    FreeCAD.Console.PrintMessage(
                        "     BoundBox trailingEdges   : " + str(bbox2) + "\n"
                    )

                    FreeCADGui.activateWorkbench("DraftWorkbench")
                    plane = WorkingPlane.plane()
                    FreeCAD.DraftWorkingPlane = plane

                    # workplane = WorkingPlane.plane()
                    workplane = FreeCAD.DraftWorkingPlane
                    v1 = FreeCAD.Vector(
                        0, 1, 0
                    ).normalize()  # paths[i].tangentAt(param).normalize()
                    v2 = FreeCAD.Vector(0, 0, 1).normalize()
                    # workplane.alignToPointAndAxis(v1, v2, 0)

                    # FreeCAD.DraftWorkingPlane.alignToPointAndAxis(v1, v2, 0)
                    # FreeCADGui.Snapper.toggleGrid()

                    FreeCAD.Console.PrintMessage("     V1   : " + str(v1) + "\n")
                    FreeCAD.Console.PrintMessage("     V2   : " + str(v2) + "\n")

                    # workplane.alignToPointAndAxis( v1, v2, 0)
                    # FreeCADGui.Snapper.toggleGrid()
                    FreeCADGui.activeDocument().activeView().setCameraOrientation(
                        _path.Placement.Rotation
                    )

                    # paths[i].

                    FreeCAD.Console.PrintMessage(
                        "     pathline   : " + str(paths[i]) + "\n"
                    )
                    # pathline=Part.Line(paths[i].Geometry)

                    myObj0 = Draft.makeSketch(paths[i], autoconstraints=True)
                    # myObj1=Part.Line(paths[i].Content)
                    myObj0.Label = "path" + str(i)

                    vec = _envelope.Placement.Rotation
                    FreeCADGui.activeDocument().activeView().setCameraOrientation(
                        vec
                    )  # (0,0,0,1))
                    myObj1 = Draft.makeSketch(
                        leadInEdges[i],
                        name="leadInEdges" + str(i),
                        autoconstraints=True,
                    )
                    # myObj1=Part.Line()
                    myObj1.Label = "leadInEdges" + str(i)

                    FreeCADGui.activeDocument().activeView().setCameraOrientation(vec)
                    myObj2 = Draft.makeSketch(trailingEdges[i], autoconstraints=True)
                    myObj2.Label = "trailingEdge" + str(i)

                    obj = FreeCAD.ActiveDocument.addObject(
                        "Part::FeaturePython", "WingPanel" + str(i)
                    )

                    WingPanel(
                        obj,
                        _rootRib,
                        myObj0,
                        _envelope,
                        myObj1,
                        myObj2,
                        200,
                        100,
                        100,
                        0,
                        0,
                    )
                    # WingPanel(obj,_rootRib,_path,_envelope,myObj1,myObj2,200,100,100,0,0)
                    # WingPanel(obj,_rootRib,_path,_envelope,leadInEdges[i],trailingEdges[i],200,100,100,0,0)

                    # WingPanel(obj,_rootRib,_path,leadInEdges[i],trailingEdges[i],200,100,100,0,0)
                    ViewProviderPanel(obj.ViewObject)
                    b.append(obj)
                    FreeCAD.ActiveDocument.recompute()

        if selection:  # selection==None :
            try:
                # b=base.WingPanels
                # b.append(obj)
                base.WingPanels = b
            except:
                print("The selection is not a wing")
        FreeCAD.Gui.activeDocument().activeView().viewAxonometric()
        FreeCAD.Gui.SendMsgToActiveView("ViewFit")


if FreeCAD.GuiUp:
    # register the FreeCAD command
    FreeCADGui.addCommand("airPlaneDesignWingPanel", CommandWPanel())
