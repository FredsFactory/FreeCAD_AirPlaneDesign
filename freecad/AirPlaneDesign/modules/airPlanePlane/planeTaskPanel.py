#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.4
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
__title__ = "FreeCAD Airplane Design - planeTaskPanel"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from freecad.AirPlaneDesign.i18n import translate

from .planeCommon import FreeCAD, FreeCADGui, QtGui, ui_path  # noqa: F401


class PlaneTaskPanel:
    """A TaskPanel for the Rib"""

    def __init__(self, vobj):
        print("init RibTaskPanel")
        self.obj = vobj
        path_to_ui = ui_path("airPlaneDesignEdit.ui")
        self.form = FreeCADGui.PySideUic.loadUi(path_to_ui)
        self.update(vobj)
        layout = self.form.layout()
        if layout is not None:
            button = QtGui.QPushButton(translate("Aircraft", "Quantities of the model..."))
            button.clicked.connect(lambda _checked=False: self.showQuantities())
            layout.addWidget(button)

    def showQuantities(self):
        from freecad.AirPlaneDesign.modules.airPlaneAircraft import quantitiesPanel

        quantitiesPanel.show(self.obj.Object)

    def isAllowedAlterSelection(self):
        return True

    def isAllowedAlterView(self):
        return True

    def getStandardButtons(self):
        from freecad.AirPlaneDesign.qtcompat import standard_buttons

        return standard_buttons("Ok")

    def update(self, vobj):
        "fills the dialog with plane properties"
        print("update")
        self.form.fuselageLength.setValue(vobj.Object.fuselageLength)
        self.form.fuselageHeight.setValue(vobj.Object.fuselageHeight)
        self.form.fuselageWidth.setValue(vobj.Object.fuselageWidth)
        # self.form.fileName.setText(vobj.Object.RibProfil)
        # self.form.NACANumber.setText(vobj.Object.NacaProfil)
        # self.form.nacaNbrPoint.setValue(vobj.Object.NacaNbrPoint)
        # self.form.finite_TE.setChecked(vobj.Object.finite_TE)

    def accept(self):
        """Update properties of Rib"""
        print("accept")
        fp = self.obj.Object
        fp.fuselageLength = self.form.fuselageLength.value()
        fp.fuselageHeight = self.form.fuselageHeight.value()
        fp.fuselageWidth = self.form.fuselageWidth.value()

        FreeCAD.ActiveDocument.recompute()
        FreeCADGui.ActiveDocument.resetEdit()
        return True

    def retranslateUi(self, TaskPanel):
        # TaskPanel.setWindowTitle(QtGui.QApplication.translate("draft", "Faces", None))
        self.addButton.setText(QtGui.QApplication.translate("draft", "Update", None))
        print("")
