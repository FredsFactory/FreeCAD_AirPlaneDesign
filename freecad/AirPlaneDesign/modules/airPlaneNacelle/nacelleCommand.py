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

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.undo import undoStep
from .nacelleCommon import FreeCAD, FreeCADGui, QtCore, QtUiTools, apWB_icon_png, apWB_ui_file, formType  # noqa: F401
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
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        loader = QtUiTools.QUiLoader()
        self.form = loader.load(apWB_ui_file)
        if not self.form.exec_():
            return  # cancelled: nothing is created (this used to call quit())

        doc = FreeCAD.ActiveDocument
        nType, XMaxRel = formType(self.form)
        with undoStep(doc, translate("UndoStep", "Create a nacelle")):
            # One object: the revolved solid (see Nacelle.execute for why not a Part::Revolution).
            nacelle = doc.addObject("Part::FeaturePython", "Nacelle")
            Nacelle(
                nacelle,
                self.form.sbLength.value(),
                self.form.sbDiameter.value(),
                nType,
                XMaxRel,
                self.form.sbNbPoints.value(),
                self.form.cbSpline.isChecked(),
                True,
                self.form.sbAngle.value(),
            )

            # display (no view without the interface)
            if nacelle.ViewObject is not None:
                ViewProviderskNacelle(nacelle.ViewObject)


if FreeCAD.GuiUp:
    # register the FreeCAD command
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignNacelle", CommandNacelle())
