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

__title__ = "FreeCAD airPlaneRib - rib command"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from airplanedesign.i18n import QT_TRANSLATE_NOOP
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
from airplanedesign.paths import ICONS_DIR as smWB_icons_path
from .airPlaneDesignProfilUI import SelectObjectUI
from .ribObject import WingRib
from .ribViewProvider import ViewProviderWingRib


class CommandWingRib:
    "the WingPanel command definition"

    def GetResources(self):
        iconpath = os.path.join(smWB_icons_path, "rib.svg")
        return {
            "Pixmap": iconpath,
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignWRib", "Create a Rib"),
        }

    def IsActive(self):
        return not FreeCAD.ActiveDocument is None

    def Activated(self):
        editor = SelectObjectUI()
        editor.setupUi()
        r = editor.form.exec_()
        if r:
            if editor.naca() == "":
                b = editor.filePath
                a = FreeCAD.ActiveDocument.addObject("Part::FeaturePython", "wrib")
                WingRib(
                    a,
                    b,
                    False,
                    0,
                    editor.form.chord.value(),
                    0,
                    0,
                    0,
                    1,
                    0,
                    0,
                    0,
                    editor.form.thickness.value(),
                    editor.form.useSpline.isChecked(),
                    _splitSpline=editor.form.splitSpline.isChecked(),
                )
                ViewProviderWingRib(a.ViewObject)
            else:
                b = editor.form.NACANumber
                a = FreeCAD.ActiveDocument.addObject("Part::FeaturePython", "wrib")
                WingRib(
                    a,
                    editor.naca(),
                    True,
                    int(editor.form.nacaNbrPoint.value()),
                    editor.form.chord.value(),
                    0,
                    0,
                    0,
                    1,
                    0,
                    0,
                    0,
                    editor.form.thickness.value(),
                    editor.form.useSpline.isChecked(),
                    editor.form.finite_TE.isChecked(),
                    editor.form.splitSpline.isChecked(),
                )
                ViewProviderWingRib(a.ViewObject)
            FreeCAD.ActiveDocument.recompute()
        else:
            FreeCAD.Console.PrintMessage("Rib creation canceled")


if FreeCAD.GuiUp:
    # Register the FreeCAD command
    from airplanedesign.live import register

    register("airPlaneDesignWRib", CommandWingRib())
