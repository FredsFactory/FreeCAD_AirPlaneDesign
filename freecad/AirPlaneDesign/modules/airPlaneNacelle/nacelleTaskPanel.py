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

from .nacelleCommon import FreeCAD, FreeCADGui, QtGui, apWB_ui_file, formType, setFormType  # noqa: F401


class NacelleTaskPanel:
    """A TaskPanel for the Nacelle"""

    def __init__(self, vobj):
        self.obj = vobj
        self.form = FreeCADGui.PySideUic.loadUi(apWB_ui_file)
        self.update(vobj)

    def isAllowedAlterSelection(self):
        return True

    def isAllowedAlterView(self):
        return True

    def getStandardButtons(self):
        from freecad.AirPlaneDesign.qtcompat import standard_buttons

        return standard_buttons("Ok")

    def update(self, vobj):
        "fills the dialog with nacelle properties"
        nacelle = vobj.Object
        self.form.sbLength.setValue(nacelle.nacelleLength)
        self.form.sbDiameter.setValue(nacelle.nacelleDiameter)
        setFormType(self.form, nacelle.nacelleType)
        self.form.sbXMaxRel.setValue(nacelle.nacelleXMaxRel)
        if "nacelleAngle" in nacelle.PropertiesList:
            self.form.sbAngle.setValue(nacelle.nacelleAngle)
        self.form.sbNbPoints.setValue(nacelle.nbPoints)
        self.form.cbSpline.setChecked(nacelle.useSpline)

    def accept(self):
        """Apply the dialog to the nacelle (it used to ignore every field), then recompute."""
        fp = self.obj.Object
        doc = fp.Document
        nacelle_type, x_max = formType(self.form)
        doc.openTransaction("Edit nacelle")
        try:
            fp.nacelleLength = self.form.sbLength.value()
            fp.nacelleDiameter = self.form.sbDiameter.value()
            fp.nacelleType = nacelle_type
            if nacelle_type == "EllipseCos":
                fp.nacelleXMaxRel = x_max
            fp.nbPoints = self.form.sbNbPoints.value()
            fp.useSpline = self.form.cbSpline.isChecked()
            if "nacelleAngle" in fp.PropertiesList:
                fp.nacelleAngle = self.form.sbAngle.value()
        finally:
            doc.commitTransaction()
        doc.recompute()
        FreeCADGui.ActiveDocument.resetEdit()
        return True

    def retranslateUi(self, TaskPanel):
        self.addButton.setText(QtGui.QApplication.translate("draft", "Update", None))
