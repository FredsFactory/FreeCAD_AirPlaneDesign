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
__title__ = "FreeCAD Airplane Design - nacelleCommand"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from airplanedesign.i18n import QT_TRANSLATE_NOOP
from .nacelleCommon import FreeCAD, FreeCADGui, QtCore, QtUiTools, apWB_icon_png, apWB_ui_file  # noqa: F401
from .nacelleObject import Nacelle
from .nacelleViewProvider import ViewProviderskNacelle


class CommandNacelle:
    "the Nacelle command definition"

    def GetResources(self):
        return {
            "Pixmap": apWB_icon_png,
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignNacelle", "Create a nacelle"),
        }

    def IsActive(self):
        return not FreeCAD.ActiveDocument is None

    def Activated(self):
        loader = QtUiTools.QUiLoader()
        self.form = loader.load(apWB_ui_file)
        if not self.form.exec_():
            quit()

        doc = FreeCAD.ActiveDocument
        sk = doc.addObject("Part::FeaturePython", "skNacelle")  # sketch
        nacelle = doc.addObject("Part::Revolution", "Nacelle")  # volume
        nacelle.Source = sk
        nacelle.Axis = (1, 0, 0)
        nacelle.Base = (0, 0, 0)
        nacelle.Angle = self.form.sbAngle.value()
        nacelle.Solid = False
        nacelle.AxisLink = None
        nacelle.Symmetric = False

        XMaxRel = 0
        if self.form.rbLyon.isChecked():
            nType = "Lyon"
        else:
            if self.form.rbHoerner.isChecked():
                nType = "EllipseCos"
                XMaxRel = self.form.sbXMaxRel.value()
            else:
                if self.form.rbDuhamel.isChecked():
                    nType = "Duhamel"
                else:
                    nType = "NACA"

        Nacelle(
            sk,
            self.form.sbLength.value(),
            self.form.sbDiameter.value(),
            nType,
            XMaxRel,
            self.form.sbNbPoints.value(),
            self.form.cbSpline.isChecked(),
        )

        # display
        ViewProviderskNacelle(sk.ViewObject)
        sk.Visibility = False
        FreeCAD.ActiveDocument.recompute()


if FreeCAD.GuiUp:
    # register the FreeCAD command
    from airplanedesign.live import register

    register("airPlaneDesignNacelle", CommandNacelle())
