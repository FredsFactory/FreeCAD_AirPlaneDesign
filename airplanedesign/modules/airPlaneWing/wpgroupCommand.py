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
__title__ = "FreeCAD Airplane Design - wpgroupCommand"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .wpgroupCommon import FreeCAD, FreeCADGui, WingEditorPanel  # noqa: F401
from .wpgroupViewProvider import ViewProviderPanel
from .wpgroupObject import WPanel


class CommandWPanel:
    "the WingPanel command definition"

    def GetResources(self):
        return {"MenuText": "Create a wing (old release)"}

    def IsActive(self):
        return not FreeCAD.ActiveDocument is None

    def Activated(self):
        PanelTable = []
        editor = WingEditorPanel()
        editor.setupUi()
        r = editor.form.exec_()
        if r:
            for row_number in range(
                editor.form.PanelTable.rowCount()
            ):  # -1):#int(editor.form.PanelTable.rowCount())):
                rowData = []
                for col_number in range(
                    10
                ):  # int(editor.form.PanelTable.columnCount())):
                    rowData.append(
                        editor.form.PanelTable.item(row_number, col_number).text()
                    )
                PanelTable.append(rowData)

            a = FreeCAD.ActiveDocument.addObject(
                "App::DocumentObjectGroupPython", "Wing"
            )  # Path::FeaturePython","wpanel") #"Part::FeaturePython","wpanel")

            # WPanel(a,editor.form.NumberOfPanel.value(),PanelTable)
            WPanel(a, editor.form.PanelTable.rowCount(), PanelTable)
            ViewProviderPanel(a.ViewObject)
            FreeCAD.ActiveDocument.recompute()
            FreeCAD.Gui.activeDocument().activeView().viewAxonometric()
            FreeCAD.Gui.SendMsgToActiveView("ViewFit")


if FreeCAD.GuiUp:
    # register the FreeCAD command
    from airplanedesign.live import register

    register("airPlaneDesignWPanel", CommandWPanel())
