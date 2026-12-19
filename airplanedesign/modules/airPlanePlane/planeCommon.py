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
__title__ = "FreeCAD Airplane Design - plane common"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

################################################


import FreeCAD, FreeCADGui, os

from PySide import QtCore
from PySide import QtGui
from airplanedesign.paths import ui_path

if FreeCAD.GuiUp:
    FreeCADGui.addLanguagePath(":/translations")


# Qt translation handling
def translate(context, text, disambig=None):
    return QtCore.QCoreApplication.translate(context, text, disambig)


# Chemin vers les icônes dans le répertoire racine du workbench (remonte 4 niveaux: airPlanePlane → modules → App → AirPlaneDesign)
smWB_icons_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "resources",
    "icons",
)
