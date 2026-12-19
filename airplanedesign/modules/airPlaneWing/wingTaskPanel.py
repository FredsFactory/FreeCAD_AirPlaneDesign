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
__title__ = "FreeCAD Airplane Design - wingTaskPanel"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .wingCommon import FreeCAD, FreeCADGui, QtGui, ui_path  # noqa: F401


class WingTaskPanel:
    """A TaskPanel for the Rib"""

    def __init__(self, vobj):
        self.obj = vobj
        path_to_ui = ui_path("airPlaneWpanelTask.ui")
        self.form = FreeCADGui.PySideUic.loadUi(path_to_ui)
        self.update(vobj)

    def isAllowedAlterSelection(self):
        return True

    def isAllowedAlterView(self):
        return True

    def getStandardButtons(self):
        from airplanedesign.qtcompat import standard_buttons

        return standard_buttons("Ok")

    def update(self, vobj):
        "fills the dialog with wing properties"
        self.form.name.setText(vobj.Object.Label)
        self.form.wingLength.setValue(vobj.Object.WingLength)
        self.form.wingRootChoord.setValue(vobj.Object.WingRootChoord)
        initPanelTable = []
        i = 0
        for wpanel in vobj.Object.WingPanels:
            initPanelTable.append(
                [wpanel.Base.Label, wpanel.Base.RibProfil, wpanel.PanelLength, 0, 0]
            )
            i += 1
        # initPanelTable = [
        #     ["1","Eppler207",_wingRibProfilDir+u"/naca/naca2412.dat","250","222","122","0","0","0.0","-54.","0","0","22"],
        #     ["2","Eppler207",_wingRibProfilDir+u"/naca/naca2412.dat","222","196","35.","0","0","-54","-54","0","54","0"],
        ##     ["4","Eppler205",_wingRibProfilDir+u"/naca/naca2412.dat","146","100","10","0","0.","12","12","12","0","0"],
        #     ["5","Eppler205",_wingRibProfilDir+u"/naca/naca2412.dat","100","100","10","0","0.","12","12","0","0","0"]
        #                 ]
        # self.form.PanelTable.setRowCount(0)
        for row_number, row_data in enumerate(initPanelTable):
            self.form.trapezeList.insertRow(row_number)
            for col_number, data in enumerate(row_data):
                self.form.trapezeList.setItem(
                    row_number, col_number, QtGui.QTableWidgetItem(str(data))
                )  # ,QtGui.QTableWidgetItem(str(data)))

    def addLine(self):
        initPanelTable = [
            ["-", "-", "", "", "", "", "", "", ""],
        ]
        for row_number, row_data in enumerate(initPanelTable):
            self.form.trapezeList.insertRow(row_number)
            for col_number, data in enumerate(row_data):
                self.form.trapezeList.setItem(
                    row_number, col_number, QtGui.QTableWidgetItem(str(data))
                )  # ,QtGui.QTableWidgetItem(str(data)))

    def delLine(self):
        self.form.trapezeList.removeRow(self.form.PanelTable.currentRow())

    def accept(self):
        """Update properties of wing"""
        print("accept")
        FreeCAD.ActiveDocument.recompute()
        FreeCADGui.ActiveDocument.resetEdit()
        return True

    def retranslateUi(self, TaskPanel):
        # TaskPanel.setWindowTitle(QtGui.QApplication.translate("draft", "Faces", None))
        self.addButton.setText(QtGui.QApplication.translate("draft", "Update", None))
        self.form.tpzControllerAdd.clicked.connect(self.addLine)
        self.form.tpzControllerDelete.clicked.connect(self.delLine)
