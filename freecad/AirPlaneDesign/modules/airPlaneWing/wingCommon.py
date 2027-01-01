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
__title__ = "FreeCAD Airplane Design - wing common"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

################################################


# Import de freecad_imports depuis le répertoire racine
import os

from freecad.AirPlaneDesign import freecad_imports

# Import des modules FreeCAD avec autocomplétion
try:
    import FreeCAD, FreeCADGui, Part
    from freecad.AirPlaneDesign.freecad_imports import App, Gui, Vector, Console, Units
except ImportError:
    from freecad.AirPlaneDesign.freecad_imports import App, Gui, FreeCAD, FreeCADGui, Part

from FreeCAD import Units
from PySide import QtCore
from PySide import QtGui
from freecad.AirPlaneDesign.paths import PROFILE_DIR, ui_path

# from airPlaneRib import WingRib, ViewProviderWingRib
# from FreeCAD import Vector
# import Part, Draft
# from importlib import reload
# import math
# from .airPlaneWPanel import WingPanel

# Chemin vers les icônes dans le répertoire racine du workbench (remonte 4 niveaux: airPlaneWing → modules → App → AirPlaneDesign)
from freecad.AirPlaneDesign.paths import PACKAGE_DIR

smWB_icons_path = os.path.join(
    PACKAGE_DIR,
    "resources",
    "icons",
)


# Qt translation handling
def translate(context, text, disambig=None):
    return QtCore.QCoreApplication.translate(context, text, disambig)


#################################################
#  This module provides tools to build a
#  wing panel
#################################################
if open.__module__ in ["__builtin__", "io", "_io"]:
    pythonopen = open

_wingRibProfilDir = PROFILE_DIR
