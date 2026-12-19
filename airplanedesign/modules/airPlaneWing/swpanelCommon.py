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
__title__ = "FreeCAD Airplane Design - swpanel common"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

################################################

# Import de freecad_imports depuis le répertoire racine
import sys
import os

# Ajouter le chemin racine au PYTHONPATH (remonte 4 niveaux)
root_path = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)
if root_path not in sys.path:
    sys.path.insert(0, root_path)

import freecad_imports

# Import des modules FreeCAD avec autocomplétion
try:
    import FreeCAD, FreeCADGui, Part
    from freecad_imports import App, Gui, Vector, Console
except ImportError:
    from freecad_imports import App, Gui, Vector, Console, FreeCAD, FreeCADGui, Part

from airplanedesign.modules.airPlaneRib.airPlaneRib import WingRib, ViewProviderWingRib
from PySide import QtCore
import math

# Chemin vers les icônes dans le répertoire racine du workbench (remonte 4 niveaux)
smWB_icons_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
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

from airplanedesign.paths import PROFILE_DIR

_wingRibProfilDir = PROFILE_DIR
