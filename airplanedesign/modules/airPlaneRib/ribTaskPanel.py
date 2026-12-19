#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.3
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
################################################

__title__ = "FreeCAD airPlaneRib - rib task panel"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

import freecad_imports

# Import des modules FreeCAD avec autocomplétion
try:
    import FreeCAD, FreeCADGui, os, math
    from freecad_imports import App, Gui, Vector, Console
except ImportError:
    from freecad_imports import App, Gui, Vector, Console
    import os, math

from PySide import QtCore
from PySide import QtGui
import numpy as np

from airplanedesign.paths import ui_path


class RibTaskPanel:
    """A TaskPanel for the Rib"""

    def __init__(self, vobj):
        self.obj = vobj
        path_to_ui = ui_path("ribTaskPanel.ui")
        self.form = FreeCADGui.PySideUic.loadUi(path_to_ui)
        self.update(vobj)
        self.form.xfoilSimulation.clicked.connect(self.xfoilSimulation)
        self.form.kingOfLines_2.hide()  # a leftover checkbox that never did anything
        self.form.postProcessorSetOutputFile.clicked.connect(self.browseProfile)

    def browseProfile(self):
        """Choose the .dat file of the rib."""
        from PySide import QtWidgets
        from airplanedesign.paths import PROFILE_DIR

        start = self.form.fileName.text() if os.path.isfile(self.form.fileName.text()) else PROFILE_DIR
        name, _filter = QtWidgets.QFileDialog.getOpenFileName(self.form, "Profile", start, "Profiles (*.dat)")
        if name:
            self.form.fileName.setText(name)

    def isAllowedAlterSelection(self):
        return True

    def isAllowedAlterView(self):
        return True

    def getStandardButtons(self):
        from airplanedesign.qtcompat import standard_buttons

        return standard_buttons("Ok")

    def fillCoordinates(self):
        """Fill the coordinates table (once) from the rib."""
        coords = self.obj.Object.Coordinates
        self.form.profilTable.setRowCount(0)
        for row_number, row_data in enumerate(coords):
            self.form.profilTable.insertRow(row_number)
            for col_number, data in enumerate(row_data):
                self.form.profilTable.setItem(
                    row_number, col_number, QtGui.QTableWidgetItem(str(data))
                )

    def updateGraphicsViewRib(self):
        fp = self.obj.Object
        coords = fp.Coordinates

        scale = self.form.chord.value() * 2
        scene = QtGui.QGraphicsScene()
        self.form.ribView.setScene(scene)

        points = []
        first_v = None
        last_v = None
        for v in coords:
            if first_v is None:
                first_v = v
            # End of if first_v is None
            # Line between v and last_v if they're not equal
            if (last_v != None) and (last_v != v):
                points.append(QtCore.QPointF(last_v.x * scale, -last_v.z * scale))
                points.append(QtCore.QPointF(v.x * scale, -v.z * scale))
            # End of if (last_v != None) and (last_v != v)
            # The new last_v
            last_v = v

        # End of for v in upper
        # close the wire if needed
        if last_v != first_v:
            points.append(QtCore.QPointF(last_v.x * scale, -last_v.z * scale))
            points.append(QtCore.QPointF(first_v.x * scale, -first_v.z * scale))
        item = QtGui.QGraphicsPolygonItem(QtGui.QPolygonF(points))
        item.setPen(QtGui.QPen(QtCore.Qt.blue))
        scene.addItem(item)
        self.form.ribView.setFocus()
        self.form.ribView.show()
        return

    def update(self, vobj):
        "fills the dialog with rib properties"

        self.form.thickness.setValue(vobj.Object.Thickness)
        self.form.chord.setValue(vobj.Object.Chord)
        self.form.kingOfLines.setChecked(vobj.Object.useSpline)
        self.form.splitSpline.setChecked(vobj.Object.splitSpline)

        self.form.fileName.setText(vobj.Object.RibProfil)

        self.form.NACANumber.setText(vobj.Object.NacaProfil)
        self.form.nacaNbrPoint.setValue(vobj.Object.NacaNbrPoint)
        self.form.finite_TE.setChecked(vobj.Object.finite_TE)

        self.fillCoordinates()
        self.updateGraphicsViewRib()

    def accept(self):
        """Update properties of Rib"""
        fp = self.obj.Object
        fp.Thickness = self.form.thickness.value()
        fp.Chord = self.form.chord.value()
        fp.useSpline = self.form.kingOfLines.isChecked()

        fp.RibProfil = self.form.fileName.text()

        FreeCAD.ActiveDocument.recompute()
        FreeCADGui.ActiveDocument.resetEdit()
        return True

    def xfoilSimulation(self):
        # Imports paresseux : XFoil (binaire natif, macOS uniquement pour
        # l'instant) et Plot (addon) sont optionnels.
        try:
            from airplanedesign.xfoil.xfoil import XFoil
            from airplanedesign.xfoil.model import Airfoil
        except Exception as e:
            Console.PrintError(f"AirPlaneDesign: XFoil unavailable: {e}\n")
            return
        try:
            import Plot
        except ImportError:
            try:
                import FreeCAD.Plot as Plot
            except ImportError:
                Console.PrintError(
                    "AirPlaneDesign: the Plot workbench addon is required "
                    "to display XFoil results.\n"
                )
                return

        xx = []
        yy = []
        for vect in self.obj.Object.Coordinates:
            xx.append(vect[0])
            yy.append(vect[2])

        try:
            xf = XFoil()
        except Exception as e:
            Console.PrintError(f"AirPlaneDesign: cannot start XFoil: {e}\n")
            return
        xf.airfoil = Airfoil(np.array(xx), np.array(yy))

        xf.max_iter = 40
        # Cl=Cz coefficients de portance
        # Cd =Cx coefficients de trainée
        # Cm coefficients de moment
        for i in [100000, 200000, 500000]:
            xf.Re = i
            cl, cd, cm, cp = xf.a(0)
            print("cl", cl)
            # trainée / portance
            Plot.plot(cl, cd)

    def retranslateUi(self, TaskPanel):
        # TaskPanel.setWindowTitle(QtGui.QApplication.translate("draft", "Faces", None))
        self.addButton.setText(QtGui.QApplication.translate("draft", "Update", None))
