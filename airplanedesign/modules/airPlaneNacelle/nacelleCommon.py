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
__title__ = "FreeCAD Airplane Design - nacelle common"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

################################################



import os, math
import FreeCAD, FreeCADGui, Part
from PySide import QtCore, QtGui, QtUiTools

from . import libAeroShapes


# debug messages handling
debug = True


def debugMsg(msg, always=False):
    if debug or always:
        FreeCAD.Console.PrintMessage(msg)


# resources path, files
# Chemin vers les ressources dans le répertoire racine du workbench (remonte 4 niveaux: airPlaneNacelle → modules → App → AirPlaneDesign)
apWB_resources_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "resources",
)
apWB_icons_path = os.path.join(apWB_resources_path, "icons")
apWB_icon_png = os.path.join(apWB_icons_path, "nacelle.png")
apWB_icon_xpm = os.path.join(apWB_icons_path, "nacelle.xpm")
apWB_ui_file = os.path.join(apWB_resources_path, "nacelleTaskPanel.ui")
if FreeCAD.GuiUp:
    FreeCADGui.addLanguagePath(":/translations")
