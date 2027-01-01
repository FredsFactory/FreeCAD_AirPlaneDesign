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
__title__ = "FreeCAD Airplane Design - wpgroup common"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

################################################

# -----------------------------deprecated-----------------------------
# -----------------------------deprecated-----------------------------
# -----------------------------deprecated-----------------------------

from freecad.AirPlaneDesign import freecad_imports

# Import des modules FreeCAD avec autocomplétion
try:
    import FreeCAD, FreeCADGui
    from freecad.AirPlaneDesign.freecad_imports import App, Gui, Vector, Console
except ImportError:
    from freecad.AirPlaneDesign.freecad_imports import App, Gui, FreeCAD

import os

from freecad.AirPlaneDesign.modules.airPlaneRib.airPlaneRib import WingRib, ViewProviderWingRib

#################################################
#  This module provides tools to build a
#  wing panel
#################################################
if open.__module__ in ["__builtin__", "io", "_io"]:
    pythonopen = open

from freecad.AirPlaneDesign.paths import PROFILE_DIR

_wingRibProfilDir = PROFILE_DIR
