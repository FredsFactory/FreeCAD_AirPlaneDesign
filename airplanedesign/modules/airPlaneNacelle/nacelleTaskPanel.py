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
__title__ = "FreeCAD Airplane Design - nacelleTaskPanel"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .nacelleCommon import FreeCAD, FreeCADGui, QtGui, apWB_ui_file  # noqa: F401


class NacelleTaskPanel:
    """A TaskPanel for the Nacelle"""

    def __init__(self, vobj):
        print("init NacelleTaskPanel")
        self.obj = vobj
        self.form = FreeCADGui.PySideUic.loadUi(apWB_ui_file)
        self.update(vobj)

    def isAllowedAlterSelection(self):
        return True

    def isAllowedAlterView(self):
        return True

    def getStandardButtons(self):
        from airplanedesign.qtcompat import standard_buttons

        return standard_buttons("Ok")

    def update(self, vobj):
        "fills the dialog with nacelle properties"
        print("update")
        self.form.sbLength.setValue(vobj.Object.nacelleLength)
        self.form.sbDiameter.setValue(vobj.Object.nacelleDiameter)
        if vobj.Object.nacelleType == "Lyon":
            self.form.rbLyon.setChecked(True)
        else:
            if vobj.Object.nacelleType == "EllipseCos":
                self.form.rbLyon.setChecked(True)
            else:
                if vobj.Object.nacelleType == "Duhamel":
                    self.form.rbLyon.setChecked(True)
                else:  #  vobj.Object.nacelleType = "NACA"
                    self.form.rbLyon.setChecked(True)
        self.form.sbXMaxRel.setValue(vobj.Object.nacelleXMaxRel)
        # self.form.sbAngle.setValue(vobj.Object.nacelleLength)
        self.form.sbNbPoints.setValue(vobj.Object.nbPoints)
        self.form.cbSpline.setChecked(vobj.Object.useSpline)

    def accept(self):
        """Update properties of nacelle"""
        print("accept")
        fp = self.obj.Object

        FreeCAD.ActiveDocument.recompute()
        FreeCADGui.ActiveDocument.resetEdit()
        return True

    def retranslateUi(self, TaskPanel):
        self.addButton.setText(QtGui.QApplication.translate("draft", "Update", None))
        print("")
